import frappe
from frappe.utils import flt



def update_overall_discount(doc, method=None):
    if doc.docstatus != 0:
        return

    # Keep Net Total and GST calculations unchanged.
    doc.grand_total = flt(doc.net_total, 2)
    doc.base_grand_total = flt(doc.base_net_total, 2)

    # Round payable amount to nearest whole rupee.
    doc.rounded_total = flt(doc.grand_total, 0)
    doc.base_rounded_total = flt(doc.base_grand_total, 0)

    # Store rounding difference.
    doc.rounding_adjustment = flt(
        doc.rounded_total - doc.grand_total, 2
    )
    doc.base_rounding_adjustment = flt(
        doc.base_rounded_total - doc.base_grand_total, 2
    )

    # Calculate outstanding using rounded total.
    doc.outstanding_amount = max(
        flt(doc.rounded_total)
        - flt(doc.paid_amount)
        - flt(doc.total_advance)
        - flt(doc.write_off_amount),
        0
    )

    doc.base_outstanding_amount = max(
        flt(doc.base_rounded_total)
        - flt(doc.get("base_paid_amount"))
        - flt(doc.get("base_total_advance"))
        - flt(doc.get("base_write_off_amount")),
        0
    )

    doc.patient_payable_amount = max(
        flt(doc.outstanding_amount)
        - flt(doc.total_insurance_coverage_amount),
        0
    )
def set_inpatient_practitioner(doc, method=None):
    if not doc.get("custom_inpatient_record"):
        return

    inpatient = frappe.get_cached_doc(
        "Inpatient Record",
        doc.custom_inpatient_record
    )

    practitioner = inpatient.get("primary_practitioner")

    if practitioner:
        doc.custom_doctor_name_ = frappe.db.get_value(
            "Healthcare Practitioner",
            practitioner,
            "practitioner_name"
        )


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def sales_invoice_item_query(doctype, txt, searchfield, start, page_len, filters):
    filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
    like = '%' + (txt or '') + '%'
    start, page_len = int(start or 0), int(page_len or 20)
    conds = ['IFNULL(i.disabled, 0) = 0', 'IFNULL(i.is_sales_item, 1) = 1']
    params = []
    if filters.get('has_variants') is not None:
        conds.append('IFNULL(i.has_variants, 0) = %s')
        params.append(int(filters.get('has_variants')))
    wh, comp = filters.get('warehouse'), filters.get('company')
    if wh:
        conds.append('(IFNULL(i.is_stock_item, 0) = 0 OR EXISTS (SELECT 1 FROM `tabBin` b WHERE b.item_code = i.name AND b.warehouse = %s))')
        params.append(wh)
    elif comp:
        conds.append('(IFNULL(i.is_stock_item, 0) = 0 OR EXISTS (SELECT 1 FROM `tabBin` b JOIN `tabWarehouse` w ON w.name = b.warehouse WHERE b.item_code = i.name AND w.company = %s))')
        params.append(comp)
    conds.append("(i.name LIKE %s OR IFNULL(i.item_name, '') LIKE %s OR IFNULL(i.item_group, '') LIKE %s)")
    params.extend([like, like, like, start, page_len])
    sql = 'SELECT i.name, i.item_name, i.item_group FROM `tabItem` i WHERE ' + ' AND '.join(conds) + ' ORDER BY i.name ASC LIMIT %s, %s'
    return frappe.db.sql(sql, tuple(params))


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def sales_invoice_batch_query(doctype, txt, searchfield, start, page_len, filters):
    """Return available batches for the selected item and warehouse."""

    filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})

    item_code = filters.get("item_code")
    warehouse = filters.get("warehouse")

    if not item_code or not warehouse:
        return []

    from erpnext.stock.doctype.batch.batch import get_batch_qty

    batches = get_batch_qty(
        item_code=item_code,
        warehouse=warehouse,
        posting_date=filters.get("posting_date"),
        posting_time=filters.get("posting_time"),
        consider_negative_batches=False,
    )

    batch_names = [
        batch.get("batch_no")
        for batch in batches
        if batch.get("batch_no")
    ]

    if not batch_names:
        return []

    batch_docs = frappe.get_all(
        "Batch",
        filters={
            "name": ["in", batch_names],
            "item": item_code,
            "disabled": 0,
        },
        fields=["name", "batch_id", "item_name", "expiry_date"],
    )

    batch_map = {batch.name: batch for batch in batch_docs}
    search_text = (txt or "").lower()
    results = []

    for batch_name in batch_names:
        batch = batch_map.get(batch_name)

        if not batch:
            continue

        if search_text and search_text not in batch_name.lower() and search_text not in (batch.batch_id or "").lower():
            continue

        results.append((
            batch.name,
            batch.batch_id,
            batch.item_name,
            batch.expiry_date,
        ))

    start = int(start or 0)
    page_len = int(page_len or 10)

    return results[start:start + page_len]


def calculate_advance_balance(doc, method=None):
    advance = flt(doc.get("custom_advance_amount"))
    payable = flt(doc.get("rounded_total") or doc.get("grand_total"))
    doc.custom_advance_balance_amount = max(flt(advance - payable, 2), 0)


@frappe.whitelist()

def _get_ip_medicines_consumables(admission):
    """Sum submitted pharmacy/stock invoices or unbilled inpatient items for Medicines & Consumables."""
    from frappe.utils import flt
    total = 0.0
    # 1. Submitted non-consolidated Sales Invoices linked to this Inpatient Record
    inv_rows = frappe.db.sql("""
        SELECT IFNULL(SUM(grand_total), 0)
        FROM `tabSales Invoice`
        WHERE custom_inpatient_record = %s
          AND docstatus = 1
          AND IFNULL(is_return, 0) = 0
          AND IFNULL(custom_ip_bill_summary, '') = ''
    """, (admission.name,))
    total += flt(inv_rows[0][0] if inv_rows else 0)

    # 2. If none invoiced yet, check unbilled items on Inpatient Record itself
    if total <= 0:
        for row in (admission.get("items") or []):
            if not getattr(row, "invoiced", 0):
                total += flt(getattr(row, "amount", 0)) or (flt(getattr(row, "quantity", 0)) * flt(getattr(row, "rate", 0)))
    return round(total, 2)

@frappe.whitelist()
def get_ip_bill_summary_data(inpatient_record, source_invoice=None, consolidated_sales_invoice=None):
    """Return patient, room, advance, and invoice details for IP Bill Summary."""
    from selvi_hospital.ip_bill_summary import get_ip_advance_amount, calculate_ip_room_charges

    admission = frappe.get_doc("Inpatient Record", inpatient_record)
    room_no = ""
    for occ in reversed(admission.get("inpatient_occupancies") or []):
        if not occ.left and occ.service_unit:
            room_no = frappe.db.get_value(
                "Healthcare Service Unit", occ.service_unit, "healthcare_service_unit_name"
            ) or occ.service_unit
            break

    advance_paid = get_ip_advance_amount(admission.name, admission.patient)
    invoices = frappe.get_all(
        "Sales Invoice",
        filters={"custom_inpatient_record": admission.name, "docstatus": 1, "is_return": 0},
        fields=["name", "grand_total", "outstanding_amount"],
    )

    from selvi_hospital.ip_bill_summary import get_default_ip_charge_items
    room_amt = calculate_ip_room_charges(admission.name)
    med_amt = _get_ip_medicines_consumables(admission)
    return {
        "patient": admission.patient,
        "patient_name": admission.patient_name,
        "inpatient_record": admission.name,
        "room_no": room_no,
        "room_charges": room_amt,
        "medicines_consumables": med_amt,
        "custom_advance_paid": advance_paid,
        "amount_paid": 0,
        "balance_due": 0,
        "invoices": invoices,
        "items": get_default_ip_charge_items(
            inpatient_record=admission.name,
            room_charges=room_amt,
            medicines_consumables=med_amt,
        ),
    }


@frappe.whitelist()
def get_ip_room_rent_details(inpatient_record, bill_date=None):
    """Calculate room rent and return a clear stay breakdown (hybrid confirmed days + multi-room safeguard)."""
    import math
    from frappe.utils import get_datetime, now_datetime, format_datetime, flt

    if not inpatient_record:
        return {"room_charges": 0.0, "room_no": "", "breakdown": []}

    admission = frappe.get_doc("Inpatient Record", inpatient_record)
    occupancies = [o for o in (admission.get("inpatient_occupancies") or []) if o.service_unit]
    if not occupancies:
        return {"room_charges": 0.0, "room_no": "", "breakdown": []}

    default_end = now_datetime()
    if admission.get("discharge_datetime"):
        default_end = get_datetime(admission.discharge_datetime)
    elif bill_date and str(bill_date) != frappe.utils.today():
        default_end = get_datetime(f"{bill_date} 23:59:59")

    def _unit_info(service_unit):
        label = frappe.db.get_value(
            "Healthcare Service Unit", service_unit, "healthcare_service_unit_name"
        ) or service_unit
        sut_name = frappe.db.get_value("Healthcare Service Unit", service_unit, "service_unit_type")
        rate = flt(frappe.db.get_value("Healthcare Service Unit Type", sut_name, "rate")) if sut_name else 0.0
        return label, rate

    override_days = int(admission.get("custom_days_stayed") or 0)
    if override_days > 0 and len(occupancies) == 1:
        occ = occupancies[0]
        unit_label, daily_rate = _unit_info(occ.service_unit)
        amount = round(override_days * daily_rate, 2)
        return {
            "room_charges": amount,
            "room_no": unit_label,
            "breakdown": [{
                "room": unit_label,
                "check_in": format_datetime(get_datetime(occ.check_in), "dd-MM-yyyy HH:mm") if occ.check_in else "",
                "check_out": format_datetime(get_datetime(occ.check_out) if occ.check_out else default_end, "dd-MM-yyyy HH:mm"),
                "days": override_days,
                "rate": daily_rate,
                "amount": amount,
            }],
        }

    total_room_rent = 0.0
    active_room = ""
    breakdown = []

    for occ in occupancies:
        if not occ.check_in:
            continue
        unit_label, daily_rate = _unit_info(occ.service_unit)
        if not occ.left:
            active_room = unit_label
        elif not active_room:
            active_room = unit_label

        start_dt = get_datetime(occ.check_in)
        end_dt = get_datetime(occ.check_out) if occ.check_out else default_end
        if end_dt < start_dt:
            end_dt = start_dt

        days = max(1, int(math.ceil((end_dt - start_dt).total_seconds() / 86400.0)))
        amount = round(days * daily_rate, 2)
        total_room_rent += amount

        breakdown.append({
            "room": unit_label,
            "check_in": format_datetime(start_dt, "dd-MM-yyyy HH:mm"),
            "check_out": format_datetime(end_dt, "dd-MM-yyyy HH:mm") if occ.check_out else f"{format_datetime(end_dt, 'dd-MM-yyyy HH:mm')} (Active)",
            "days": days,
            "rate": daily_rate,
            "amount": amount,
        })

    return {
        "room_charges": round(total_room_rent, 2),
        "room_no": active_room,
        "breakdown": breakdown,
    }


def populate_encounter_from_items(doc, method=None):
    if doc.get("custom_perscription"):
        return
    for row in (doc.get("items") or []):
        if row.get("reference_dt") == "Patient Encounter" and row.get("reference_dn"):
            doc.custom_perscription = row.get("reference_dn")
            break

def set_allow_zero_valuation_rate(doc, method=None):
    for row in doc.get('items') or []:
        if frappe.get_meta(row.doctype).has_field('allow_zero_valuation_rate'):
            row.allow_zero_valuation_rate = 1


@frappe.whitelist()
def patient_encounter_medication_query(doctype, txt, searchfield, start, page_len, filters):
    filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
    medication = filters.get("medication")
    search = f"%{(txt or '').strip()}%"

    if medication:
        return frappe.db.sql(
            """
            SELECT DISTINCT
                i.name,
                i.item_name
            FROM `tabItem` i
            INNER JOIN `tabMedication Linked Item` mli
                ON mli.item = i.name AND mli.parenttype = 'Medication'
            WHERE i.disabled = 0
              AND mli.parent = %(medication)s
              AND (i.name LIKE %(search)s OR i.item_name LIKE %(search)s)
            ORDER BY i.item_name ASC
            LIMIT %(start)s, %(page_len)s
            """,
            {
                "medication": medication,
                "search": search,
                "start": int(start or 0),
                "page_len": int(page_len or 20),
            },
        )

    return frappe.db.sql(
        """
        SELECT
            i.name,
            i.item_name
        FROM `tabItem` i
        WHERE i.disabled = 0
          AND i.is_stock_item = 1
          AND (i.name LIKE %(search)s OR i.item_name LIKE %(search)s)
        ORDER BY i.item_name ASC
        LIMIT %(start)s, %(page_len)s
        """,
        {
            "search": search,
            "start": int(start or 0),
            "page_len": int(page_len or 20),
        },
    )


@frappe.whitelist()
def get_in_stock_medications(doctype, txt, searchfield, start, page_len, filters):
    search = f"%{(txt or '').strip()}%"
    return frappe.db.sql(
        """
        SELECT
            m.name,
            i.item_name
        FROM `tabMedication` m
        INNER JOIN `tabMedication Linked Item` mli
            ON mli.parent = m.name AND mli.parenttype = 'Medication'
        INNER JOIN `tabItem` i
            ON i.name = mli.item
        INNER JOIN `tabBin` b
            ON b.item_code = mli.item
        WHERE m.disabled = 0
          AND (
              m.name LIKE %(search)s
              OR i.item_name LIKE %(search)s
              OR mli.item LIKE %(search)s
          )
        GROUP BY m.name, i.item_name
        HAVING SUM(IFNULL(b.actual_qty, 0)) > 0
        ORDER BY i.item_name ASC
        LIMIT %(start)s, %(page_len)s
        """,
        {
            "search": search,
            "start": int(start or 0),
            "page_len": int(page_len or 20),
        },
    )


@frappe.whitelist()
def get_in_stock_emergency_drugs(doctype, txt, searchfield, start, page_len, filters):
    search = f"%{(txt or '').strip()}%"
    return frappe.db.sql(
        """
        SELECT
            i.name,
            i.item_name
        FROM `tabItem` i
        INNER JOIN `tabBin` b
            ON b.item_code = i.name
        WHERE i.disabled = 0
          AND b.warehouse = 'Emergency Drug - SH'
          AND (
              i.name LIKE %(search)s
              OR i.item_name LIKE %(search)s
          )
        GROUP BY i.name, i.item_name
        HAVING SUM(IFNULL(b.actual_qty, 0)) > 0
        ORDER BY i.item_name ASC
        LIMIT %(start)s, %(page_len)s
        """,
        {
            "search": search,
            "start": start,
            "page_len": page_len,
        },
    )


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_store_medications(doctype, txt, searchfield, start, page_len, filters):
	warehouse = (filters or {}).get("warehouse") or "Pharmacy - SH"
	return frappe.db.sql(
		"""
		SELECT DISTINCT m.name, m.generic_name
		FROM `tabMedication` m
		INNER JOIN `tabMedication Linked Item` mli ON mli.parent = m.name
		INNER JOIN `tabBin` b ON b.item_code = mli.item_code
		WHERE b.warehouse = %(warehouse)s
			AND b.actual_qty > 0
			AND (m.name LIKE %(txt)s OR m.generic_name LIKE %(txt)s)
		ORDER BY m.name
		LIMIT %(start)s, %(page_len)s
		""",
		{"warehouse": warehouse, "txt": f"%{txt}%", "start": start, "page_len": page_len},
	)




@frappe.whitelist()
def get_emergency_drugs_to_invoice(encounter=None, inpatient_record=None, appointment=None):
	"""Return items from custom_emergency_drugs with warehouse set to Emergency Drug - SH."""
	items = []
	sources = []

	# Resolve encounter from Patient Visit Entry / Appointment if not passed directly
	if not encounter and appointment:
		enc_list = frappe.get_all(
			"Patient Encounter",
			filters={"appointment": appointment, "docstatus": ["!=", 2]},
			pluck="name",
			order_by="creation desc",
		)
		for enc in enc_list:
			sources.append(("Patient Encounter", enc))

	if encounter and frappe.db.exists("Patient Encounter", encounter):
		sources.append(("Patient Encounter", encounter))
	if inpatient_record and frappe.db.exists("Inpatient Record", inpatient_record):
		sources.append(("Inpatient Record", inpatient_record))

	seen = set()
	for dt, name in sources:
		if (dt, name) in seen:
			continue
		seen.add((dt, name))
		doc = frappe.get_doc(dt, name)
		for row in (doc.get("custom_emergency_drugs") or []):
			item_code = row.get("drug_code") or row.get("medication")
			if not item_code:
				continue
			if not frappe.db.exists("Item", {"name": item_code, "disabled": 0}):
				continue
			item_doc = frappe.get_cached_doc("Item", item_code)
			desc = ""
			if row.get("dosage") and row.get("period"):
				desc = f"{row.dosage} for {row.period}"
			items.append({
				"item_code": item_code,
				"item_name": item_doc.item_name,
				"description": desc or item_doc.description or item_doc.item_name,
				"uom": item_doc.stock_uom,
				"stock_uom": item_doc.stock_uom,
				"qty": row.get("quantity") or 1,
				"warehouse": "Emergency Drug - SH",
				"reference_dt": dt,
				"reference_dn": name,
			})
	return items
