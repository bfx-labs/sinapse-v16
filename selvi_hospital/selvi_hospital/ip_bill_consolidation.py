import frappe
from frappe import _
from frappe.utils import flt, today
from erpnext.controllers.taxes_and_totals import calculate_taxes_and_totals


TAXABLE_TEMPLATE = "GST - CGST & SGST - SH"
EXEMPT_TEMPLATE = "GST - Not Applicable - SH"
TAXES_TEMPLATE = "GST (5%) - SH"
CGST_ACCOUNT = "Output CGST - SH"
SGST_ACCOUNT = "Output SGST - SH"


def _taxable_template_for_item(source_item):
    # Hospital billing rule: Room 104 is GST-exempt.
    if source_item.item_code == "Room 104":
        return EXEMPT_TEMPLATE

    template = source_item.get("item_tax_template")
    if template:
        return template

    rates = source_item.get("item_tax_rate") or {}
    if isinstance(rates, str):
        rates = frappe.parse_json(rates)

    cgst = flt(rates.get(CGST_ACCOUNT))
    sgst = flt(rates.get(SGST_ACCOUNT))

    if cgst == 2.5 and sgst == 2.5:
        return TAXABLE_TEMPLATE

    if cgst == 0 and sgst == 0:
        return EXEMPT_TEMPLATE

    frappe.throw(
        _("Cannot safely determine GST treatment for item {0} in source invoice {1}.").format(
            source_item.item_code, source_item.parent
        )
    )


@frappe.whitelist()
def create_consolidated_invoice(summary_name):
    summary = frappe.get_doc("IP Bill Summary", summary_name)
    summary.check_permission("write")

    if summary.docstatus != 1:
        frappe.throw(_("Submit the IP Bill Summary before creating its consolidated invoice."))
    if not summary.inpatient_record:
        frappe.throw(_("Select an Inpatient Record first."))

    if summary.consolidated_sales_invoice:
        existing = frappe.get_doc("Sales Invoice", summary.consolidated_sales_invoice)
        if existing.docstatus != 2:
            return {
                "name": existing.name,
                "docstatus": existing.docstatus,
                "grand_total": existing.grand_total,
            }

    from erpnext.accounts.party import get_party_account

    sources = []
    seen = set()

    for row in (summary.get("source_invoices") or []):
        if not row.source_invoice or row.source_invoice in seen:
            frappe.throw(_("Source invoices must be selected once each."))
        seen.add(row.source_invoice)

        source = frappe.get_doc("Sales Invoice", row.source_invoice)
        if source.docstatus != 1 or source.is_return:
            frappe.throw(_("{0} must be a submitted, non-return invoice.").format(source.name))
        if source.get("custom_inpatient_record") != summary.inpatient_record:
            frappe.throw(_("{0} belongs to another admission.").format(source.name))

        sources.append(source)

    first = sources[0] if sources else None
    for source in sources[1:]:
        for field in ("customer", "company", "currency", "debit_to"):
            if source.get(field) != first.get(field):
                frappe.throw(_("Source invoices have different {0} values.").format(field))

    ip_doc = (
        frappe.get_doc("Inpatient Record", summary.inpatient_record)
        if summary.get("inpatient_record")
        else None
    )
    patient_doc = (
        frappe.get_doc("Patient", summary.patient)
        if summary.get("patient")
        else None
    )

    resolved_customer = (
        (first.customer if first else None)
        or summary.get("customer")
        or (patient_doc.get("customer") if patient_doc else None)
        or (ip_doc.get("customer") if ip_doc else None)
    )
    if not resolved_customer:
        frappe.throw(_("Link a Customer to Patient {0} or IP Bill Summary {1} first.").format(
            summary.get("patient") or "", summary.name
        ))

    resolved_company = (
        (first.company if first else None)
        or summary.get("company")
        or (ip_doc.get("company") if ip_doc else None)
        or frappe.defaults.get_user_default("Company")
        or frappe.db.get_single_value("Global Defaults", "default_company")
    )
    if not resolved_company:
        frappe.throw(_("Select a Company before creating a consolidated Sales Invoice."))

    resolved_currency = (
        (first.currency if first else None)
        or frappe.db.get_value("Company", resolved_company, "default_currency")
        or "INR"
    )
    resolved_debit_to = (
        (first.debit_to if first else None)
        or get_party_account("Customer", resolved_customer, resolved_company)
    )

    invoice = frappe.new_doc("Sales Invoice")
    invoice.customer = resolved_customer
    invoice.company = resolved_company
    invoice.currency = resolved_currency
    invoice.debit_to = resolved_debit_to
    invoice.conversion_rate = (first.conversion_rate if first else None) or 1
    invoice.posting_date = summary.bill_date or today()
    invoice.due_date = invoice.posting_date
    invoice.custom_inpatient_record = summary.inpatient_record
    invoice.custom_ip_bill_summary = summary.name

    invoice_meta = frappe.get_meta("Sales Invoice")

    # Map the active room from Inpatient Occupancy.
    active_occupancy = frappe.get_all(
        "Inpatient Occupancy",
        filters={
            "parent": summary.inpatient_record,
            "parenttype": "Inpatient Record",
            "left": 0,
        },
        fields=["service_unit"],
        order_by="idx desc",
        limit=1,
    )

    if active_occupancy and active_occupancy[0].service_unit:
        room_number = frappe.db.get_value(
            "Healthcare Service Unit",
            active_occupancy[0].service_unit,
            "healthcare_service_unit_name",
        )
        if invoice_meta.has_field("custom_room_number"):
            invoice.custom_room_number = room_number

    # Map patient and practitioner details when the target fields exist.
    invoice_meta = frappe.get_meta('Sales Invoice')
    patient = frappe.get_doc('Patient', summary.patient) if summary.get('patient') else None
    def set_if_field(fieldname, value):
        if invoice_meta.has_field(fieldname) and value is not None:
            invoice.set(fieldname, value)
    p_name = summary.get('patient_name') or (patient.get('patient_name') if patient else None)
    p_sex = (patient.get('sex') if patient else None) or (first.get('custom_patient_sex') if first else None) or (first.get('patient_sex') if first else None)
    age = (patient.get('patient_age') if patient else None) or (first.get('custom_patient_age') if first else None) or (first.get('patient_age') if first else None)
    if not age and patient and patient.get('dob'):
        age = frappe.utils.date_diff(frappe.utils.today(), patient.dob) // 365
    p_mobile = (patient.get('mobile') if patient else None) or (first.get('contact_mobile') if first else None)

    for f_pat in ('patient', 'custom_patient'):
        set_if_field(f_pat, summary.get('patient'))
    for f_uhid in ('uhid', 'custom_uhid', 'custom_mrd_no'):
        set_if_field(f_uhid, summary.get('patient'))
    for f_name in ('patient_name', 'custom_patient_name'):
        set_if_field(f_name, p_name)
    for f_sex in ('patient_sex', 'custom_patient_sex', 'gender', 'custom_gender'):
        set_if_field(f_sex, p_sex)
    for f_age in ('patient_age', 'custom_patient_age', 'age', 'custom_age'):
        set_if_field(f_age, age)
    for f_mob in ('contact_mobile', 'mobile_no', 'custom_mobile', 'custom_patient_mobile'):
        set_if_field(f_mob, p_mobile)
    if ip_doc:
        for f_doa in ('custom_admission_date', 'admission_date', 'custom_doa'):
            set_if_field(f_doa, ip_doc.get('admitted_datetime') or ip_doc.get('scheduled_date'))
        for f_dod in ('custom_discharge_date', 'discharge_date', 'custom_dod'):
            set_if_field(f_dod, ip_doc.get('discharge_datetime'))
    enc_practitioner = None
    if ip_doc and ip_doc.get("admission_encounter") and frappe.db.exists("Patient Encounter", ip_doc.get("admission_encounter")):
        enc_practitioner = frappe.db.get_value("Patient Encounter", ip_doc.get("admission_encounter"), "practitioner")

    resolved_practitioner = (
        summary.get("referring_practitioner")
        or (first.get("ref_practitioner") if first else None)
        or (first.get("referring_practitioner") if first else None)
        or (ip_doc.get("referring_practitioner") if ip_doc else None)
        or (ip_doc.get("primary_practitioner") if ip_doc else None)
        or (ip_doc.get("secondary_practitioner") if ip_doc else None)
        or enc_practitioner
        or frappe.db.get_value("Healthcare Practitioner", {"status": "Active"}, "name")
    )

    resolved_doctor_name = (
        summary.get("doctor_name")
        or (first.get("doctor_name") if first else None)
    )
    if not resolved_doctor_name and resolved_practitioner and frappe.db.exists("Healthcare Practitioner", resolved_practitioner):
        resolved_doctor_name = frappe.db.get_value("Healthcare Practitioner", resolved_practitioner, "practitioner_name")

    for p_field in ("ref_practitioner", "referring_practitioner", "custom_referring_practitioner"):
        if invoice_meta.has_field(p_field) and resolved_practitioner:
            invoice.set(p_field, resolved_practitioner)

    for d_field in ("doctor_name", "custom_doctor_name_"):
        if invoice_meta.has_field(d_field) and resolved_doctor_name:
            invoice.set(d_field, resolved_doctor_name)
    invoice.update_stock = 0
    invoice.taxes_and_charges = None
    invoice.set("taxes", [])

    invoice.remarks = _(
        "Draft consolidation for IP Bill Summary {0}. Source invoices: {1}. "
        "Original invoices and payments have not been changed. "
        "Do not submit until the original-invoice cancellation and payment transition is completed."
    ).format(summary.name, ", ".join(source.name for source in sources) or "None (Direct Summary)")

    # Create GST-exempt invoice rows from IP Bill Summary items table (or fallback to legacy fields).
    expected_net = 0

    summary_items = [
        ("theatre_charges", "IP-THEATRE-CHG"),
        ("surgeon_charge", "IP-SURGEON-CHG"),
        ("assisting_charges", "IP-ASSIST-CHG"),
        ("c_arm_charges", "IP-CARM-CHG"),
        ("room_charges", "IP-ROOM-CHG"),
        ("consultant_doctor_charges", "IP-CONSULT-CHG"),
        ("sicu_charges", "IP-SICU-CHG"),
        ("anaesthesia_charge", "IP-ANAESTHESIA-CHG"),
        ("implant_charges", "IP-IMPLANT-CHG"),
    ]

    added_item_keys = set()

    # 1. Auto-import itemized lines (medications, disposables, labs, charges) from linked source invoices
    for src in (sources or []):
        for s_item in (src.get("items") or []):
            if not s_item.item_code:
                continue
            qty = flt(s_item.qty) or 1.0
            rate = flt(s_item.rate)
            amount = round(qty * rate, 2)
            invoice.append("items", {
                "item_code": s_item.item_code,
                "item_name": s_item.item_name or s_item.item_code,
                "qty": qty,
                "uom": s_item.uom or "Nos",
                "rate": rate,
                "batch_no": s_item.get("batch_no"),
                "item_tax_template": None,
                "item_tax_rate": "{}",
            })
            added_item_keys.add(s_item.item_code)
            expected_net += amount

    # 2. (Option A) Drug Prescriptions excluded (pharmacy bills paid separately).

    # 3. Add IP Bill Summary charges (skip lump-sum IP-MED-CONS if itemized lines were imported)
    has_itemized_meds = bool(added_item_keys)
    if summary.get("items"):
        for row in summary.get("items"):
            if not row.item_code:
                continue
            if row.item_code == "IP-MED-CONS":
                continue
            qty = flt(row.quantity) or 1.0
            rate = flt(row.rate)
            amount = round(qty * rate, 2)
            invoice.append("items", {
                "item_code": row.item_code,
                "item_name": row.item_name or row.item_code,
                "qty": qty,
                "uom": row.uom or "Nos",
                "rate": rate,
                "item_tax_template": None,
                "item_tax_rate": "{}",
            })
            expected_net += amount
    else:
        summary_items = [
            ("theatre_charges", "IP-THEATRE-CHG"),
            ("surgeon_charge", "IP-SURGEON-CHG"),
            ("assisting_charges", "IP-ASSIST-CHG"),
            ("c_arm_charges", "IP-CARM-CHG"),
            ("room_charges", "IP-ROOM-CHG"),
            ("consultant_doctor_charges", "IP-CONSULT-CHG"),
                ("sicu_charges", "IP-SICU-CHG"),
            ("anaesthesia_charge", "IP-ANAESTHESIA-CHG"),
            ("implant_charges", "IP-IMPLANT-CHG"),
        ]
        for summary_field, item_code in summary_items:
            amount = flt(summary.get(summary_field))
            invoice.append("items", {
                "item_code": item_code,
                "qty": 1,
                "rate": amount,
                "item_tax_template": None,
                "item_tax_rate": "{}",
            })
            expected_net += amount

    # Reconcile source invoice totals plus additional summary charges.
    expected_consolidated_total = expected_net

    if not added_item_keys and abs(expected_consolidated_total - flt(summary.total_charges)) > 0.01:
        frappe.throw(
            _("Consolidated total mismatch. Expected {0}, IP Bill Summary shows {1}.")
            .format(expected_consolidated_total, summary.total_charges)
        )

    # Use the exact discount entered in IP Bill Summary.
    # Do not apply the normal 5% OP discount to consolidated IP invoices.
    summary_discount = flt(summary.get("discount"))

    for item in invoice.items:
        item.discount_percentage = 0
        item.discount_amount = 0

    invoice.apply_discount_on = "Grand Total"
    invoice.discount_amount = summary_discount
    invoice.additional_discount_percentage = 0

    if invoice_meta.has_field("custom_overall_discount"):
        invoice.custom_overall_discount = summary_discount

    # Consolidated IP invoices must never contain GST rows.
    invoice.taxes_and_charges = None
    invoice.set("taxes", [])
    calculate_taxes_and_totals(invoice).calculate()

    if invoice.taxes:
        frappe.throw(
            _("GST rows were unexpectedly added. Consolidated invoice was not saved.")
        )

    # Validate the ten Summary charge rows.
    summary_item_codes = {item_code for _, item_code in summary_items}
    calculated_summary_amount = sum(
        flt(item.amount)
        for item in invoice.items
        if item.item_code in summary_item_codes
    )

    if abs(calculated_summary_amount - expected_net) > 0.01:
        frappe.throw(
            _("Summary subtotal mismatch. Expected {0}, calculated {1}. "
              "No invoice was saved.").format(expected_net, calculated_summary_amount)
        )

    posting_date = summary.bill_date or today()
    invoice.posting_date = posting_date
    invoice.due_date = posting_date
    invoice.payment_terms_template = None
    invoice.set("payment_schedule", [])
    invoice.ignore_default_payment_terms_template = 1
    invoice.insert()

    # Automatically fetch eligible customer advances.
    invoice.allocate_advances_automatically = 1
    invoice.set_advances()
    invoice.save()

    summary.db_set("consolidated_sales_invoice", invoice.name, update_modified=True)

    return {
        "name": invoice.name,
        "docstatus": invoice.docstatus,
        "net_total": invoice.net_total,
        "grand_total": invoice.grand_total,
        "rounded_total": invoice.rounded_total,
        "source_invoice_count": len(sources),
        "message": _("Draft created. Original invoices, payments, and stock movements are unchanged."),
    }
