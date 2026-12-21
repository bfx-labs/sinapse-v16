import frappe
from frappe.utils import flt


CHARGE_FIELDS = (
    "theatre_charges",
    "surgeon_charge",
    "assisting_charges",
    "c_arm_charges",
    "room_charges",
    "consultant_doctor_charges",
    "medicines_consumables",
    "sicu_charges",
    "anaesthesia_charge",
    "implant_charges",
)






def calculate_ip_room_charges(inpatient_record, as_of_date=None):
    """Auto-calculate room rent using confirmed custom_days_stayed (single-room) or occupancy rows (live/multi-room)."""
    import math
    from frappe.utils import get_datetime, now_datetime

    if not inpatient_record:
        return 0.0

    admission = frappe.get_doc("Inpatient Record", inpatient_record)
    occupancies = [o for o in (admission.get("inpatient_occupancies") or []) if o.service_unit]
    if not occupancies:
        return 0.0

    def _rate_for_unit(service_unit):
        sut_name = frappe.db.get_value("Healthcare Service Unit", service_unit, "service_unit_type")
        if not sut_name:
            return 0.0
        sut = frappe.db.get_value(
            "Healthcare Service Unit Type",
            sut_name,
            ["rate", "item", "item_code"],
            as_dict=True,
        )
        if not sut:
            return 0.0
        rate = flt(sut.rate)
        if not rate:
            item_code = sut.item or sut.item_code
            if item_code:
                rate = flt(
                    frappe.db.get_value("Item Price", {"item_code": item_code, "selling": 1}, "price_list_rate")
                    or frappe.db.get_value("Item", item_code, "standard_rate")
                )
        return rate

    # Single-room stay with confirmed custom_days_stayed
    override_days = int(admission.get("custom_days_stayed") or 0)
    if override_days > 0 and len(occupancies) == 1:
        return round(override_days * _rate_for_unit(occupancies[0].service_unit), 2)

    default_end = now_datetime()
    if admission.get("discharge_datetime"):
        default_end = get_datetime(admission.discharge_datetime)
    elif as_of_date and str(as_of_date) != frappe.utils.today():
        default_end = get_datetime(f"{as_of_date} 23:59:59")

    total_room_rent = 0.0
    for occ in occupancies:
        if not occ.check_in:
            continue
        start_dt = get_datetime(occ.check_in)
        end_dt = get_datetime(occ.check_out) if occ.check_out else default_end
        if end_dt < start_dt:
            end_dt = start_dt
        days = max(1, int(math.ceil((end_dt - start_dt).total_seconds() / 86400.0)))
        total_room_rent += days * _rate_for_unit(occ.service_unit)

    return round(total_room_rent, 2)


def get_ip_advance_amount(inpatient_record, patient=None):
    """Return total unallocated advance Payment Entries for this admission or patient."""
    if not inpatient_record and not patient:
        return 0.0

    if not patient and inpatient_record:
        patient = frappe.db.get_value("Inpatient Record", inpatient_record, "patient")

    customer = frappe.db.get_value("Patient", patient, "customer") if patient else None

    conditions = ["pe.docstatus = 1", "pe.payment_type = 'Receive'", "pe.unallocated_amount > 0"]
    params = []

    if inpatient_record and customer:
        conditions.append(
            "(pe.custom_inpatient_record = %s OR (pe.party_type = 'Customer' AND pe.party = %s AND IFNULL(pe.custom_inpatient_record, '') = ''))"
        )
        params.extend([inpatient_record, customer])
    elif inpatient_record:
        conditions.append("pe.custom_inpatient_record = %s")
        params.append(inpatient_record)
    elif customer:
        conditions.append("(pe.party_type = 'Customer' AND pe.party = %s AND IFNULL(pe.custom_inpatient_record, '') = '')")
        params.append(customer)
    else:
        return 0.0

    res = frappe.db.sql(
        f"SELECT IFNULL(SUM(pe.unallocated_amount), 0) FROM `tabPayment Entry` pe WHERE {' AND '.join(conditions)}",
        tuple(params),
    )
    return flt(res[0][0] if res else 0, 2)



DEFAULT_IP_CHARGES = [
    ("IP-THEATRE-CHG", "Theatre Charges (Incl. CSSD)", "theatre_charges"),
    ("IP-SICU-CHG", "SICU Charges (Incl. O2)", "sicu_charges"),
    ("IP-SURGEON-CHG", "Surgeon Charge", "surgeon_charge"),
    ("IP-ANAESTHESIA-CHG", "Anaesthesia Charge", "anaesthesia_charge"),
    ("IP-ASSIST-CHG", "Assisting Charges", "assisting_charges"),
    ("IP-IMPLANT-CHG", "Implant (Incl. Rent and Transportation)", "implant_charges"),
    ("IP-CARM-CHG", "C-Arm", "c_arm_charges"),
    ("IP-ROOM-CHG", "Room (Incl. Nursing, housekeeping)", "room_charges"),
    ("IP-CONSULT-CHG", "Consultant Doctor", "consultant_doctor_charges"),
]

IP_CODE_TO_FIELD = {code: field for code, _, field in DEFAULT_IP_CHARGES}


@frappe.whitelist()
def get_default_ip_charge_items(inpatient_record=None, room_charges=None, medicines_consumables=None):
    """Return default 10 IP charge rows with Room Rent & Medicines auto-populated from Inpatient Record."""
    room_amt = flt(room_charges) if room_charges is not None else calculate_ip_room_charges(inpatient_record)
    med_amt = 0.0

    if medicines_consumables is None and inpatient_record:
        try:
            from selvi_hospital.sales_invoice import get_ip_bill_summary_data
            data = get_ip_bill_summary_data(inpatient_record=inpatient_record) or {}
            if room_charges is None and data.get("room_charges") is not None:
                room_amt = flt(data.get("room_charges"))
            med_amt = 0.0
        except Exception:
            pass

    rows = []
    for code, label, fieldname in DEFAULT_IP_CHARGES:
        uom = frappe.db.get_value("Item", code, "stock_uom") or "Nos"
        rate = 0.0
        if code == "IP-ROOM-CHG":
            rate = room_amt
        elif code == "IP-MED-CONS":
            rate = med_amt
        rows.append({
            "item_code": code,
            "item_name": label,
            "uom": uom,
            "stock_uom": uom,
            "quantity": 1.0,
            "rate": rate,
            "amount": rate,
        })
    return rows


def sync_items_and_legacy_charges(doc):
    """Ensure items rows compute amount and stay synced with legacy summary fields for print formats."""
    items = list(doc.get("items") or [])
    if not items:
        for row in get_default_ip_charge_items(
            inpatient_record=doc.get("inpatient_record"),
            room_charges=doc.get("room_charges") if doc.get("room_charges") is not None else None,
            medicines_consumables=doc.get("medicines_consumables") if doc.get("medicines_consumables") is not None else None,
        ):
            legacy_field = IP_CODE_TO_FIELD.get(row["item_code"])
            if legacy_field and flt(doc.get(legacy_field)) > 0:
                row["rate"] = flt(doc.get(legacy_field))
                row["amount"] = flt(row["quantity"]) * row["rate"]
            doc.append("items", row)
        items = list(doc.get("items") or [])
    if items:
        for fname in CHARGE_FIELDS:
            doc.set(fname, 0.0)
        total = 0.0
        for row in items:
            qty = flt(row.get("quantity")) or 1.0
            row.quantity = qty
            rate = flt(row.get("rate"))
            row.amount = round(qty * rate, 2)
            total += flt(row.amount)
            legacy_field = IP_CODE_TO_FIELD.get(row.get("item_code"))
            if legacy_field:
                doc.set(legacy_field, flt(doc.get(legacy_field)) + flt(row.amount))
        return round(total, 2)
    else:
        # Backfill items from legacy fields if a legacy doc was saved without items
        total = 0.0
        for code, label, fname in DEFAULT_IP_CHARGES:
            amt = flt(doc.get(fname))
            total += amt
            if frappe.db.exists("Item", code):
                uom = frappe.db.get_value("Item", code, "stock_uom") or "Nos"
                doc.append("items", {
                    "item_code": code,
                    "item_name": label,
                    "uom": uom,
                    "stock_uom": uom,
                    "quantity": 1.0,
                    "rate": amt,
                    "amount": amt,
                })
        return round(total, 2)


def calculate_total_charges(doc, method=None):
    """Calculate charges, discount, payable amount, and balance due."""
    doc.total_charges = sync_items_and_legacy_charges(doc)

    discount = max(0, flt(doc.get("discount")))
    doc.grand_total = max(0, flt(doc.total_charges) - discount)
    doc.final_payable_amount = doc.grand_total

    advance_paid = get_ip_advance_amount(doc.get("inpatient_record"), doc.get("patient"))
    doc.custom_advance_paid = advance_paid

    amount_paid = max(0, flt(doc.get("amount_paid")))
    doc.balance_due = max(
        0, flt(doc.final_payable_amount) - advance_paid - amount_paid
    )

@frappe.whitelist()
def get_or_create_ip_bill_summary(inpatient_record):
    """Find an existing non-cancelled IP Bill Summary; never insert a new draft automatically."""
    if not inpatient_record:
        frappe.throw("Inpatient Record is required.")

    admission = frappe.get_doc("Inpatient Record", inpatient_record)
    admission.check_permission("read")

    existing = frappe.get_all(
        "IP Bill Summary",
        filters={"inpatient_record": admission.name, "docstatus": ["!=", 2]},
        fields=["name"],
        order_by="creation desc",
        limit=1,
    )

    return existing[0].name if existing else None

def validate_before_submit(doc, method=None):
    """Validate IP Bill Summary before final submission."""
    if not doc.patient:
        frappe.throw("Please select a Patient before submitting.")

    if not doc.inpatient_record:
        frappe.throw("Please select an Inpatient Record before submitting.")

    if not doc.bill_date:
        frappe.throw("Please set the Bill Date before submitting.")

    duplicate = frappe.db.exists(
        "IP Bill Summary",
        {
            "inpatient_record": doc.inpatient_record,
            "docstatus": 1,
            "name": ["!=", doc.name],
        },
    )

    if duplicate:
        frappe.throw(
            f"Admission {doc.inpatient_record} already has a "
            f"submitted IP Bill Summary: {duplicate}"
        )
def sync_source_invoice_payment_allocations(summary, final_invoice):
    """Allocate final invoice receipts sequentially across imported invoices.

    These are informational allocations only. Never modify the source
    invoices' actual accounting or standard payment fields.
    """
    sources = list(summary.get("source_invoices") or [])

    if not sources:
        return

    # Always allocate payments to imported invoices by oldest invoice date.
    source_names = [
        row.source_invoice for row in sources if row.source_invoice
    ]

    invoice_dates = frappe.get_all(
        "Sales Invoice",
        filters={"name": ["in", source_names]},
        fields=["name", "posting_date", "creation"],
        order_by="posting_date asc, creation asc, name asc",
    )

    date_order = {
        row.name: (
            str(row.posting_date or ""),
            str(row.creation or ""),
            row.name,
        )
        for row in invoice_dates
    }

    sources.sort(
        key=lambda row: date_order.get(
            row.source_invoice,
            ("9999-12-31", "9999-12-31", row.source_invoice or ""),
        )
    )

    payments = frappe.db.sql("""
        SELECT
            pe.name AS payment_entry,
            pe.posting_date,
            pe.creation,
            per.idx,
            per.allocated_amount
        FROM `tabPayment Entry Reference` per
        INNER JOIN `tabPayment Entry` pe
            ON pe.name = per.parent
        WHERE per.parenttype = 'Payment Entry'
          AND per.parentfield = 'references'
          AND per.reference_doctype = 'Sales Invoice'
          AND per.reference_name = %s
          AND pe.docstatus = 1
          AND pe.payment_type = 'Receive'
        ORDER BY pe.posting_date, pe.creation, pe.name, per.idx
    """, final_invoice, as_dict=True)

    allocations = {
        row.source_invoice: {
            "paid": 0,
            "references": [],
        }
        for row in sources if row.source_invoice
    }

    remaining_by_source = {
        row.source_invoice: max(0, flt(row.invoice_total))
        for row in sources if row.source_invoice
    }

    source_index = 0

    for payment in payments:
        remaining_payment = max(0, flt(payment.allocated_amount))

        while remaining_payment > 0 and source_index < len(sources):
            source_name = sources[source_index].source_invoice

            if not source_name:
                source_index += 1
                continue

            source_due = remaining_by_source[source_name]

            if source_due <= 0:
                source_index += 1
                continue

            allocated = min(remaining_payment, source_due)

            allocations[source_name]["paid"] += allocated
            allocations[source_name]["references"].append(
                f"{payment.payment_entry}: {allocated:.2f}"
            )

            remaining_payment -= allocated
            remaining_by_source[source_name] -= allocated

            if remaining_by_source[source_name] <= 0.005:
                source_index += 1

    for source in sources:
        invoice_name = source.source_invoice

        if not invoice_name:
            continue

        invoice_total = max(0, flt(source.invoice_total))
        paid_amount = min(
            invoice_total,
            flt(allocations[invoice_name]["paid"])
        )

        if invoice_total > 0 and paid_amount >= invoice_total - 0.005:
            status = "Paid"
        else:
            status = "Unpaid"

        frappe.db.set_value(
            "Sales Invoice",
            invoice_name,
            {
                "custom_consolidated_payment_status": status,
                "custom_consolidated_paid_amount": paid_amount,
                "custom_consolidated_final_invoice": final_invoice,
                "custom_consolidated_payment_references": "\\n".join(
                    allocations[invoice_name]["references"]
                ),
            },
            update_modified=False,
        )


def sync_payment_details(summary_name):
    """Synchronize summary and imported invoice payment information."""
    summary = frappe.get_doc("IP Bill Summary", summary_name)

    if summary.docstatus == 0:
        frappe.db.set_value(
            "IP Bill Summary",
            summary.name,
            "custom_payment_status",
            "Draft",
            update_modified=False,
        )
        return

    if summary.docstatus == 2:
        return

    invoice_name = summary.get("consolidated_sales_invoice")

    if not invoice_name or frappe.db.get_value(
        "Sales Invoice", invoice_name, "docstatus"
    ) != 1:
        amount_due = max(0, flt(summary.get("final_payable_amount")))

        frappe.db.set_value(
            "IP Bill Summary",
            summary.name,
            {
                "amount_paid": 0,
                "balance_due": amount_due,
                "custom_payment_status": "Unpaid",
            },
            update_modified=False,
        )

        for source in summary.get("source_invoices") or []:
            if source.source_invoice:
                frappe.db.set_value(
                    "Sales Invoice",
                    source.source_invoice,
                    {
                        "custom_consolidated_payment_status": "Unpaid",
                        "custom_consolidated_paid_amount": 0,
                        "custom_consolidated_final_invoice": None,
                        "custom_consolidated_payment_references": None,
                    },
                    update_modified=False,
                )
        return

    invoice = frappe.get_doc("Sales Invoice", invoice_name)

    grand_total = max(0, flt(invoice.grand_total))
    outstanding = max(0, flt(invoice.outstanding_amount))
    amount_paid = max(0, grand_total - outstanding)

    if outstanding <= 0.005:
        payment_status = "Paid"
    elif amount_paid > 0:
        payment_status = "Partly Paid"
    else:
        payment_status = "Unpaid"

    frappe.db.set_value(
        "IP Bill Summary",
        summary.name,
        {
            "amount_paid": amount_paid,
            "balance_due": outstanding,
            "custom_payment_status": payment_status,
        },
        update_modified=False,
    )

    sync_source_invoice_payment_allocations(summary, invoice_name)


def sync_summaries_for_invoice(invoice_name):
    """Update all IP Bill Summaries linked to a Sales Invoice."""
    if not invoice_name:
        return

    summaries = frappe.get_all(
        "IP Bill Summary",
        filters={"consolidated_sales_invoice": invoice_name},
        pluck="name",
    )

    for summary_name in summaries:
        sync_payment_details(summary_name)


def sync_from_payment_entry(doc, method=None):
    """Refresh summaries affected by Payment Entry submission/cancellation."""
    for reference in doc.get("references") or []:
        if reference.reference_doctype == "Sales Invoice":
            sync_summaries_for_invoice(reference.reference_name)

    # Also recalculate draft IP Bill Summaries when an unallocated advance Payment Entry changes
    ipr_list = set()
    if doc.get("custom_inpatient_record"):
        ipr_list.add(doc.custom_inpatient_record)
    elif doc.get("party_type") == "Customer" and doc.get("party"):
        patients = frappe.get_all("Patient", filters={"customer": doc.party}, pluck="name")
        if patients:
            for ipr in frappe.get_all("Inpatient Record", filters={"patient": ["in", patients]}, pluck="name"):
                ipr_list.add(ipr)

    if ipr_list:
        draft_summaries = frappe.get_all(
            "IP Bill Summary",
            filters={"inpatient_record": ["in", list(ipr_list)], "docstatus": 0},
            pluck="name",
        )
        for s_name in draft_summaries:
            s_doc = frappe.get_doc("IP Bill Summary", s_name)
            calculate_total_charges(s_doc)
            frappe.db.set_value(
                "IP Bill Summary",
                s_name,
                {
                    "custom_advance_paid": s_doc.custom_advance_paid,
                    "balance_due": s_doc.balance_due,
                },
                update_modified=False,
            )


def sync_from_sales_invoice(doc, method=None):
    """Refresh summaries when a Sales Invoice changes."""
    sync_summaries_for_invoice(doc.name)


def sync_sales_invoice_link(doc, method=None):
    """Maintain the reverse link from Sales Invoice to IP Bill Summary."""
    invoice_name = doc.get("consolidated_sales_invoice")

    previous = doc.get_doc_before_save()
    old_invoice = (
        previous.get("consolidated_sales_invoice")
        if previous else None
    )

    if old_invoice and old_invoice != invoice_name:
        if frappe.db.get_value(
            "Sales Invoice", old_invoice, "custom_ip_bill_summary"
        ) == doc.name:
            frappe.db.set_value(
                "Sales Invoice",
                old_invoice,
                "custom_ip_bill_summary",
                None,
                update_modified=False,
            )

    if invoice_name:
        frappe.db.set_value(
            "Sales Invoice",
            invoice_name,
            "custom_ip_bill_summary",
            doc.name,
            update_modified=False,
        )



def link_consolidated_invoice(doc, method=None):
    summary_name = doc.get("custom_ip_bill_summary")
    if not summary_name:
        return

    summary = frappe.get_doc("IP Bill Summary", summary_name)

    if summary.consolidated_sales_invoice and summary.consolidated_sales_invoice != doc.name:
        frappe.throw("A consolidated Sales Invoice is already linked to this Summary.")

    summary.db_set("consolidated_sales_invoice", doc.name, update_modified=True)
