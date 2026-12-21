import frappe


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_available_service_unit_types(doctype, txt, searchfield, start, page_len, filters):
    company = (filters or {}).get("company")

    conditions = ""
    values = {
        "txt": f"%{txt}%",
        "start": start,
        "page_len": page_len,
    }

    if company:
        conditions += " AND su.company = %(company)s"
        values["company"] = company

    return frappe.db.sql(
        """
        SELECT DISTINCT sut.name
        FROM `tabHealthcare Service Unit Type` sut
        INNER JOIN `tabHealthcare Service Unit` su
            ON su.service_unit_type = sut.name
        WHERE sut.name IN ('Room 101', 'Room 102', 'Room 103', 'Room 104')
            AND su.name IN (
                'Room 101 - SH',
                'Room 102 - SH',
                'Room 103 - SH',
                'Room 104 - SH'
            )
            AND sut.inpatient_occupancy = 1
            AND sut.allow_appointments = 0
            AND su.inpatient_occupancy = 1
            AND su.is_group = 0
            AND su.occupancy_status = 'Vacant'
            AND sut.name LIKE %(txt)s
            {conditions}
        ORDER BY sut.name
        LIMIT %(page_len)s OFFSET %(start)s
        """.format(conditions=conditions),
        values,
    )

# --- AUTO IMPORT FROM INPATIENT RECORD ---
@frappe.whitelist()
def get_inpatient_billable_items(inpatient_record):
	if not inpatient_record or not frappe.db.exists("Inpatient Record", inpatient_record):
		return []

	ip = frappe.get_doc("Inpatient Record", inpatient_record)
	items = []
	seen = set()

	def has_stock(code):
		is_stock = frappe.db.get_value("Item", code, "is_stock_item")
		if not is_stock:
			return True
		actual_qty = frappe.db.sql(
			"SELECT IFNULL(SUM(actual_qty), 0) FROM `tabBin` WHERE item_code = %s",
			(code,),
		)[0][0]
		return frappe.utils.flt(actual_qty) > 0

	def get_item_gst(code):
		cgst = frappe.db.get_value("Item", code, "custom_cgst_")
		sgst = frappe.db.get_value("Item", code, "custom_sgst_")
		tax_template = frappe.db.get_value("Item Tax", {"parent": code}, "item_tax_template")
		return cgst, sgst, tax_template

	def add_item(code, name=None, qty=1.0, uom=None, rate=None, is_medication=False):
		if not code or code in seen or not frappe.db.exists("Item", code):
			return
		if is_medication and not has_stock(code):
			return
		q = frappe.utils.flt(qty) or 1.0
		r = (
			frappe.utils.flt(
				frappe.db.get_value("Item Price", {"item_code": code, "selling": 1}, "price_list_rate")
				or frappe.db.get_value("Item", code, "standard_rate")
				or 0
			)
			if rate is None
			else frappe.utils.flt(rate)
		)
		cgst, sgst, tax_template = get_item_gst(code)
		items.append({
			"item_code": code,
			"item_name": name or frappe.db.get_value("Item", code, "item_name") or code,
			"qty": q,
			"uom": uom or frappe.db.get_value("Item", code, "stock_uom") or "Nos",
			"rate": r,
			"cgst": frappe.utils.flt(cgst) if cgst is not None else 0,
			"sgst": frappe.utils.flt(sgst) if sgst is not None else 0,
			"item_tax_template": tax_template,
		})
		seen.add(code)

	for d in (ip.get("drug_prescription") or []):
		qty = d.get_quantity() if hasattr(d, "get_quantity") else 1.0
		add_item(
			d.get("drug_code") or d.get("medication"),
			d.get("drug_name"),
			qty,
			d.get("uom"),
			is_medication=True,
		)

	for lp in (ip.get("lab_test_prescription") or []):
		add_item(lp.get("lab_test_code"), lp.get("lab_test_name"), 1.0)

	for pp in (ip.get("procedure_prescription") or []):
		add_item(pp.get("procedure"), pp.get("procedure_name"), 1.0)

	for th in (ip.get("therapies") or []):
		add_item(th.get("therapy_type"), th.get("therapy_type"), th.get("no_of_sessions") or 1.0)

	for ir_item in (ip.get("items") or []):
		add_item(
			ir_item.get("item_code"),
			ir_item.get("item_name"),
			ir_item.get("quantity") or ir_item.get("qty") or 1.0,
			ir_item.get("uom"),
			ir_item.get("rate"),
		)

	return items


# --- IN-STOCK MEDICATION DROPDOWN QUERY ---
@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_instock_drug_codes(doctype, txt, searchfield, start, page_len, filters):
	return frappe.db.sql(
		"""
		SELECT DISTINCT i.name, i.item_name
		FROM `tabItem` i
		INNER JOIN `tabBin` b ON b.item_code = i.name
		WHERE i.disabled = 0
		  AND i.is_stock_item = 1
		  AND b.actual_qty > 0
		  AND (i.name LIKE %(txt)s OR i.item_name LIKE %(txt)s)
		ORDER BY i.name
		LIMIT %(page_len)s OFFSET %(start)s
		""",
		{"txt": f"%{txt}%", "start": start, "page_len": page_len},
	)
