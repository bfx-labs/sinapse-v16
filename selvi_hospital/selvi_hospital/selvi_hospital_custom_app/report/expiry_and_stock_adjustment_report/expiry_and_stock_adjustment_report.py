import json
import frappe
from frappe import _
from frappe.utils import flt, get_first_day, today


ALLOWED_ROLES = {
	"Administrator",
	"Super Admin",
	"Accounts Manager",
	"Accounts User",
	"Hospital Accountant",
}

BUCKETS = [
	"Expired",
	"Damaged",
	"Patient Returned",
	"Supplier Returned",
	"Adjusted / Other",
]


def _assert_allowed():
	if frappe.session.user == "Administrator":
		return
	roles = set(frappe.get_roles(frappe.session.user))
	if not (roles & ALLOWED_ROLES):
		frappe.throw(
			_("You are not permitted to view Expiry and Stock Adjustment Report."),
			frappe.PermissionError,
		)


def _classify_stock_entry(reason, note, other_note, remarks, purpose):
	r = (reason or "").strip().lower()
	blob = " ".join([r, (note or "").lower(), (other_note or "").lower(), (remarks or "").lower()])

	if r == "expired" or "expired" in blob or "expiry" in blob or "write-off" in blob:
		return "Expired"
	if r == "damaged" or "damage" in blob or "broken" in blob or "spoil" in blob:
		return "Damaged"
	if r == "customer return" or "medicine return" in blob or "patient return" in blob:
		if purpose == "Material Receipt":
			return "Patient Returned"
	return "Adjusted / Other"


def _fetch_all_rows(filters):
	ist_today = today()
	from_date = filters.get("from_date") or str(get_first_day(ist_today))
	to_date = filters.get("to_date") or ist_today
	warehouse = (filters.get("warehouse") or "").strip()
	item_code = (filters.get("item_code") or "").strip()
	bucket_filter = (filters.get("bucket") or "").strip()

	params = {
		"from_date": from_date,
		"to_date": to_date,
	}
	if warehouse:
		params["warehouse"] = warehouse
	if item_code:
		params["item_code"] = item_code

	rows = []

	# 1. Patient Returned: Medicine Return (primary source, deduped against linked Stock Entries)
	mr_linked_ses = set()
	for x in frappe.db.sql(
		"SELECT stock_entry FROM `tabMedicine Return` WHERE docstatus = 1 AND IFNULL(stock_entry, '') != ''",
		as_dict=True,
	):
		mr_linked_ses.add(x["stock_entry"])

	mr_conds = ["mr.docstatus = 1", "mr.return_date BETWEEN %(from_date)s AND %(to_date)s"]
	if warehouse:
		mr_conds.append(
			"""COALESCE(
				(SELECT NULLIF(sed_w.t_warehouse, '')
				 FROM `tabStock Entry Detail` sed_w
				 WHERE sed_w.parent = mr.stock_entry
				   AND sed_w.item_code = mri.item_code
				 LIMIT 1),
				mri.warehouse
			) = %(warehouse)s"""
		)
	if item_code:
		mr_conds.append("mri.item_code = %(item_code)s")

	mr_rows = frappe.db.sql(
		f"""
		SELECT
			mr.name AS voucher_no,
			mr.return_date AS posting_date,
			mr.stock_entry AS linked_se,
			mr.facility_type,
			mr.remarks,
			mri.item_code,
			COALESCE(NULLIF(mri.item_name, ''), i.item_name, mri.item_code) AS item_name,
			COALESCE(NULLIF(mri.batch_no, ''), '') AS batch_no,
			COALESCE(
				(SELECT NULLIF(sed.t_warehouse, '')
				 FROM `tabStock Entry Detail` sed
				 WHERE sed.parent = mr.stock_entry
				   AND sed.item_code = mri.item_code
				   AND IFNULL(sed.batch_no, '') = IFNULL(mri.batch_no, '')
				 LIMIT 1),
				(SELECT NULLIF(sed2.t_warehouse, '')
				 FROM `tabStock Entry Detail` sed2
				 WHERE sed2.parent = mr.stock_entry
				   AND sed2.item_code = mri.item_code
				 LIMIT 1),
				mri.warehouse
			) AS warehouse,
			COALESCE(NULLIF(mri.stock_uom, ''), i.stock_uom, mri.uom, 'Nos') AS uom,
			COALESCE(
				NULLIF(mri.stock_qty, 0),
				IFNULL(mri.qty, 0) * IFNULL(NULLIF(mri.conversion_factor, 0), 1),
				IFNULL(mri.qty, 0)
			) AS qty,
			IFNULL(mri.valuation_rate, 0) AS mr_val_rate,
			IFNULL(mri.mrp, 0) AS mrp,
			(SELECT sed3.basic_amount
			 FROM `tabStock Entry Detail` sed3
			 WHERE sed3.parent = mr.stock_entry
			   AND sed3.item_code = mri.item_code
			   AND IFNULL(sed3.batch_no, '') = IFNULL(mri.batch_no, '')
			 LIMIT 1) AS se_basic_amount,
			(SELECT sed4.basic_rate
			 FROM `tabStock Entry Detail` sed4
			 WHERE sed4.parent = mr.stock_entry
			   AND sed4.item_code = mri.item_code
			   AND IFNULL(sed4.batch_no, '') = IFNULL(mri.batch_no, '')
			 LIMIT 1) AS se_basic_rate
		FROM `tabMedicine Return Item` mri
		INNER JOIN `tabMedicine Return` mr ON mr.name = mri.parent
		LEFT JOIN `tabItem` i ON i.name = mri.item_code
		WHERE {' AND '.join(mr_conds)}
		""",
		params,
		as_dict=True,
	)

	for r in mr_rows:
		qty = abs(flt(r.get("qty")))
		if r.get("se_basic_amount") is not None:
			cost_value = abs(flt(r.get("se_basic_amount")))
			unit_cost = abs(flt(r.get("se_basic_rate"))) or (cost_value / qty if qty else 0.0)
		else:
			unit_cost = abs(flt(r.get("mr_val_rate")))
			cost_value = qty * unit_cost

		note_parts = ["Medicine Return"]
		if r.get("facility_type"):
			note_parts.append(r.get("facility_type"))
		if r.get("linked_se"):
			note_parts.append(f"SE: {r.get('linked_se')}")
		if r.get("remarks"):
			note_parts.append(r.get("remarks"))

		rows.append(
			{
				"posting_date": r.get("posting_date"),
				"bucket": "Patient Returned",
				"direction": "In (+)",
				"voucher_type": "Medicine Return",
				"voucher_no": r.get("voucher_no"),
				"item_code": r.get("item_code"),
				"item_name": r.get("item_name"),
				"batch_no": r.get("batch_no") or "",
				"warehouse": r.get("warehouse") or "",
				"uom": r.get("uom") or "Nos",
				"qty": flt(qty, 2),
				"unit_cost": flt(unit_cost, 3),
				"cost_value": flt(cost_value, 2),
				"reason_note": " | ".join(note_parts),
			}
		)

	# 1b. Patient Returned: stock-updating Sales Invoice Returns (if any exist)
	si_ret_conds = [
		"si.docstatus = 1",
		"IFNULL(si.is_return, 0) = 1",
		"IFNULL(si.update_stock, 0) = 1",
		"i.is_stock_item = 1",
		"si.posting_date BETWEEN %(from_date)s AND %(to_date)s",
	]
	if warehouse:
		si_ret_conds.append("sii.warehouse = %(warehouse)s")
	if item_code:
		si_ret_conds.append("sii.item_code = %(item_code)s")

	si_ret_rows = frappe.db.sql(
		f"""
		SELECT
			si.name AS voucher_no,
			si.posting_date,
			si.remarks,
			sii.item_code,
			COALESCE(NULLIF(sii.item_name, ''), i.item_name, sii.item_code) AS item_name,
			COALESCE(NULLIF(sii.batch_no, ''), '') AS batch_no,
			sii.warehouse,
			COALESCE(NULLIF(sii.stock_uom, ''), i.stock_uom, sii.uom, 'Nos') AS uom,
			ABS(IFNULL(NULLIF(sii.stock_qty, 0), sii.qty)) AS qty,
			COALESCE(
				NULLIF(sle.valuation_rate, 0),
				NULLIF(i.valuation_rate, 0),
				0
			) AS unit_cost,
			ABS(IFNULL(sle.stock_value_difference, 0)) AS svd
		FROM `tabSales Invoice Item` sii
		INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
		INNER JOIN `tabItem` i ON i.name = sii.item_code
		LEFT JOIN `tabStock Ledger Entry` sle
			ON sle.voucher_type = 'Sales Invoice'
			AND sle.voucher_no = si.name
			AND sle.voucher_detail_no = sii.name
			AND sle.is_cancelled = 0
		WHERE {' AND '.join(si_ret_conds)}
		""",
		params,
		as_dict=True,
	)

	for r in si_ret_rows:
		qty = flt(r.get("qty"))
		unit_cost = flt(r.get("unit_cost"))
		cost_value = flt(r.get("svd")) or (qty * unit_cost)
		rows.append(
			{
				"posting_date": r.get("posting_date"),
				"bucket": "Patient Returned",
				"direction": "In (+)",
				"voucher_type": "Sales Invoice",
				"voucher_no": r.get("voucher_no"),
				"item_code": r.get("item_code"),
				"item_name": r.get("item_name"),
				"batch_no": r.get("batch_no") or "",
				"warehouse": r.get("warehouse") or "",
				"uom": r.get("uom") or "Nos",
				"qty": flt(qty, 2),
				"unit_cost": flt(unit_cost, 3),
				"cost_value": flt(cost_value, 2),
				"reason_note": r.get("remarks") or "Sales Return",
			}
		)

	# 2. Supplier Returned: PR returns (primary) + standalone PI returns (deduped)
	pr_ret_conds = [
		"pr.docstatus = 1",
		"IFNULL(pr.is_return, 0) = 1",
		"pr.posting_date BETWEEN %(from_date)s AND %(to_date)s",
	]
	if warehouse:
		pr_ret_conds.append("pri.warehouse = %(warehouse)s")
	if item_code:
		pr_ret_conds.append("pri.item_code = %(item_code)s")

	pr_ret_rows = frappe.db.sql(
		f"""
		SELECT
			'Purchase Receipt' AS voucher_type,
			pr.name AS voucher_no,
			pr.posting_date,
			pr.supplier,
			pr.return_against,
			pr.remarks,
			pri.item_code,
			COALESCE(NULLIF(pri.item_name, ''), i.item_name, pri.item_code) AS item_name,
			COALESCE(NULLIF(pri.batch_no, ''), '') AS batch_no,
			pri.warehouse,
			COALESCE(NULLIF(pri.stock_uom, ''), i.stock_uom, pri.uom, 'Nos') AS uom,
			ABS(IFNULL(NULLIF(pri.stock_qty, 0), IFNULL(pri.qty, 0) * IFNULL(NULLIF(pri.conversion_factor, 0), 1))) AS qty,
			ABS(COALESCE(NULLIF(pri.base_net_amount, 0), pri.net_amount, 0)) AS cost_value
		FROM `tabPurchase Receipt Item` pri
		INNER JOIN `tabPurchase Receipt` pr ON pr.name = pri.parent
		LEFT JOIN `tabItem` i ON i.name = pri.item_code
		WHERE {' AND '.join(pr_ret_conds)}
		""",
		params,
		as_dict=True,
	)

	pi_ret_conds = [
		"pi.docstatus = 1",
		"IFNULL(pi.is_return, 0) = 1",
		"IFNULL(pii.purchase_receipt, '') = ''",
		"IFNULL(pii.pr_detail, '') = ''",
		"pi.posting_date BETWEEN %(from_date)s AND %(to_date)s",
	]
	if warehouse:
		pi_ret_conds.append("pii.warehouse = %(warehouse)s")
	if item_code:
		pi_ret_conds.append("pii.item_code = %(item_code)s")

	pi_ret_rows = frappe.db.sql(
		f"""
		SELECT
			'Purchase Invoice' AS voucher_type,
			pi.name AS voucher_no,
			pi.posting_date,
			pi.supplier,
			pi.return_against,
			pi.remarks,
			pii.item_code,
			COALESCE(NULLIF(pii.item_name, ''), i.item_name, pii.item_code) AS item_name,
			COALESCE(NULLIF(pii.batch_no, ''), '') AS batch_no,
			pii.warehouse,
			COALESCE(NULLIF(pii.stock_uom, ''), i.stock_uom, pii.uom, 'Nos') AS uom,
			ABS(IFNULL(NULLIF(pii.stock_qty, 0), IFNULL(pii.qty, 0) * IFNULL(NULLIF(pii.conversion_factor, 0), 1))) AS qty,
			ABS(COALESCE(NULLIF(pii.base_net_amount, 0), pii.net_amount, 0)) AS cost_value
		FROM `tabPurchase Invoice Item` pii
		INNER JOIN `tabPurchase Invoice` pi ON pi.name = pii.parent
		LEFT JOIN `tabItem` i ON i.name = pii.item_code
		WHERE {' AND '.join(pi_ret_conds)}
		""",
		params,
		as_dict=True,
	)

	for r in pr_ret_rows + pi_ret_rows:
		qty = flt(r.get("qty"))
		cost_value = flt(r.get("cost_value"))
		unit_cost = cost_value / qty if qty else 0.0
		parts = [f"Supplier: {r.get('supplier')}"]
		if r.get("return_against"):
			parts.append(f"Against: {r.get('return_against')}")
		if r.get("remarks"):
			parts.append(r.get("remarks"))
		rows.append(
			{
				"posting_date": r.get("posting_date"),
				"bucket": "Supplier Returned",
				"direction": "Out (-)",
				"voucher_type": r.get("voucher_type"),
				"voucher_no": r.get("voucher_no"),
				"item_code": r.get("item_code"),
				"item_name": r.get("item_name"),
				"batch_no": r.get("batch_no") or "",
				"warehouse": r.get("warehouse") or "",
				"uom": r.get("uom") or "Nos",
				"qty": flt(qty, 2),
				"unit_cost": flt(unit_cost, 3),
				"cost_value": flt(cost_value, 2),
				"reason_note": " | ".join(parts),
			}
		)

	# 3. Stock Entries (Expired, Damaged, standalone Customer Return, Adjusted / Other)
	# Exclude internal warehouse transfers (Material Transfer) and SEs already represented by Medicine Return
	se_conds = [
		"se.docstatus = 1",
		"se.purpose NOT IN ('Material Transfer', 'Material Transfer for Manufacture')",
		"se.posting_date BETWEEN %(from_date)s AND %(to_date)s",
	]
	if warehouse:
		se_conds.append("COALESCE(NULLIF(sed.s_warehouse, ''), sed.t_warehouse) = %(warehouse)s")
	if item_code:
		se_conds.append("sed.item_code = %(item_code)s")

	se_rows = frappe.db.sql(
		f"""
		SELECT
			se.name AS voucher_no,
			se.posting_date,
			se.purpose,
			se.stock_entry_type,
			se.custom_note_reason,
			se.custom_note,
			se.custom_other_note,
			se.remarks,
			sed.item_code,
			COALESCE(NULLIF(sed.item_name, ''), i.item_name, sed.item_code) AS item_name,
			COALESCE(NULLIF(sed.batch_no, ''), '') AS batch_no,
			COALESCE(NULLIF(sed.s_warehouse, ''), sed.t_warehouse, '') AS warehouse,
			COALESCE(NULLIF(sed.stock_uom, ''), i.stock_uom, sed.uom, 'Nos') AS uom,
			ABS(IFNULL(NULLIF(sed.transfer_qty, 0), sed.qty)) AS qty,
			ABS(IFNULL(sed.basic_rate, 0)) AS basic_rate,
			ABS(IFNULL(sed.basic_amount, 0)) AS basic_amount
		FROM `tabStock Entry Detail` sed
		INNER JOIN `tabStock Entry` se ON se.name = sed.parent
		LEFT JOIN `tabItem` i ON i.name = sed.item_code
		WHERE {' AND '.join(se_conds)}
		""",
		params,
		as_dict=True,
	)

	for r in se_rows:
		if r.get("voucher_no") in mr_linked_ses:
			continue
		bucket = _classify_stock_entry(
			r.get("custom_note_reason"),
			r.get("custom_note"),
			r.get("custom_other_note"),
			r.get("remarks"),
			r.get("purpose"),
		)
		qty = flt(r.get("qty"))
		cost_value = flt(r.get("basic_amount"))
		unit_cost = flt(r.get("basic_rate")) or (cost_value / qty if qty else 0.0)
		direction = "In (+)" if r.get("purpose") == "Material Receipt" else "Out (-)"

		reason_parts = []
		if r.get("custom_note_reason"):
			reason_parts.append(r.get("custom_note_reason"))
		if r.get("custom_note"):
			reason_parts.append(r.get("custom_note"))
		if r.get("custom_other_note"):
			reason_parts.append(r.get("custom_other_note"))
		if r.get("remarks") and r.get("remarks") not in reason_parts:
			reason_parts.append(r.get("remarks"))
		if not reason_parts:
			reason_parts.append(r.get("stock_entry_type") or r.get("purpose") or "Stock Entry")

		rows.append(
			{
				"posting_date": r.get("posting_date"),
				"bucket": bucket,
				"direction": direction,
				"voucher_type": "Stock Entry",
				"voucher_no": r.get("voucher_no"),
				"item_code": r.get("item_code"),
				"item_name": r.get("item_name"),
				"batch_no": r.get("batch_no") or "",
				"warehouse": r.get("warehouse") or "",
				"uom": r.get("uom") or "Nos",
				"qty": flt(qty, 2),
				"unit_cost": flt(unit_cost, 3),
				"cost_value": flt(cost_value, 2),
				"reason_note": " | ".join(reason_parts),
			}
		)

	# 4. Stock Reconciliation (Adjusted / Other)
	sr_conds = [
		"sr.docstatus = 1",
		"sr.posting_date BETWEEN %(from_date)s AND %(to_date)s",
		"IFNULL(sri.quantity_difference, 0) != 0",
	]
	if warehouse:
		sr_conds.append("sri.warehouse = %(warehouse)s")
	if item_code:
		sr_conds.append("sri.item_code = %(item_code)s")

	sr_rows = frappe.db.sql(
		f"""
		SELECT
			sr.name AS voucher_no,
			sr.posting_date,
			sr.purpose,
			sri.item_code,
			COALESCE(NULLIF(sri.item_name, ''), i.item_name, sri.item_code) AS item_name,
			COALESCE(NULLIF(sri.batch_no, ''), '') AS batch_no,
			sri.warehouse,
			COALESCE(i.stock_uom, 'Nos') AS uom,
			IFNULL(sri.quantity_difference, 0) AS qty_diff,
			IFNULL(sri.amount_difference, 0) AS amt_diff,
			IFNULL(sri.valuation_rate, 0) AS val_rate
		FROM `tabStock Reconciliation Item` sri
		INNER JOIN `tabStock Reconciliation` sr ON sr.name = sri.parent
		LEFT JOIN `tabItem` i ON i.name = sri.item_code
		WHERE {' AND '.join(sr_conds)}
		""",
		params,
		as_dict=True,
	)

	for r in sr_rows:
		qty_diff = flt(r.get("qty_diff"))
		qty = abs(qty_diff)
		cost_value = abs(flt(r.get("amt_diff")))
		unit_cost = abs(flt(r.get("val_rate"))) or (cost_value / qty if qty else 0.0)
		direction = "In (+)" if qty_diff > 0 else "Out (-)"
		rows.append(
			{
				"posting_date": r.get("posting_date"),
				"bucket": "Adjusted / Other",
				"direction": direction,
				"voucher_type": "Stock Reconciliation",
				"voucher_no": r.get("voucher_no"),
				"item_code": r.get("item_code"),
				"item_name": r.get("item_name"),
				"batch_no": r.get("batch_no") or "",
				"warehouse": r.get("warehouse") or "",
				"uom": r.get("uom") or "Nos",
				"qty": flt(qty, 2),
				"unit_cost": flt(unit_cost, 3),
				"cost_value": flt(cost_value, 2),
				"reason_note": r.get("purpose") or "Stock Reconciliation",
			}
		)

	# Count separated bucket summary across ALL rows before optional bucket filter for KPI cards
	summary_map = {}
	for bname in BUCKETS:
		summary_map[bname] = {
			"bucket": bname,
			"vouchers": set(),
			"lines": 0,
			"qty": 0.0,
			"cost_value": 0.0,
		}

	for row in rows:
		b = summary_map[row["bucket"]]
		b["vouchers"].add((row["voucher_type"], row["voucher_no"]))
		b["lines"] += 1
		b["qty"] += flt(row["qty"])
		b["cost_value"] += flt(row["cost_value"])

	total_cost_all = 0.0
	for bname in BUCKETS:
		total_cost_all += summary_map[bname]["cost_value"]

	bucket_summary = []
	for bname in BUCKETS:
		b = summary_map[bname]
		cost_v = flt(b["cost_value"], 2)
		pct = flt(cost_v / total_cost_all * 100.0, 2) if total_cost_all else 0.0
		bucket_summary.append(
			{
				"bucket": bname,
				"voucher_count": len(b["vouchers"]),
				"line_count": b["lines"],
				"total_qty": flt(b["qty"], 2),
				"cost_value": cost_v,
				"cost_share_pct": pct,
			}
		)

	if bucket_filter and bucket_filter in BUCKETS:
		filtered_rows = []
		for row in rows:
			if row["bucket"] == bucket_filter:
				filtered_rows.append(row)
		rows = filtered_rows

	rows.sort(
		key=lambda x: (str(x.get("posting_date") or ""), x.get("voucher_no") or "", x.get("item_code") or ""),
		reverse=True,
	)

	return rows, bucket_summary, from_date, to_date


def _get_columns(view_mode):
	if view_mode == "Bucket Summary":
		return [
			{"label": _("Bucket"), "fieldname": "bucket", "fieldtype": "Data", "width": 180},
			{"label": _("Vouchers"), "fieldname": "voucher_count", "fieldtype": "Int", "width": 100},
			{"label": _("Line Items"), "fieldname": "line_count", "fieldtype": "Int", "width": 100},
			{"label": _("Total Qty"), "fieldname": "total_qty", "fieldtype": "Float", "width": 120},
			{"label": _("Cost Value"), "fieldname": "cost_value", "fieldtype": "Currency", "width": 150},
			{"label": _("Cost Share %"), "fieldname": "cost_share_pct", "fieldtype": "Percent", "width": 120},
		]

	return [
		{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{"label": _("Bucket"), "fieldname": "bucket", "fieldtype": "Data", "width": 140},
		{"label": _("Direction"), "fieldname": "direction", "fieldtype": "Data", "width": 75},
		{"label": _("Voucher Type"), "fieldname": "voucher_type", "fieldtype": "Data", "width": 130},
		{"label": _("Voucher No"), "fieldname": "voucher_no", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 155},
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 145},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 185},
		{"label": _("Batch No"), "fieldname": "batch_no", "fieldtype": "Link", "options": "Batch", "width": 115},
		{"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 135},
		{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 85},
		{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 60},
		{"label": _("Unit Cost"), "fieldname": "unit_cost", "fieldtype": "Float", "precision": 3, "width": 100},
		{"label": _("Cost Value"), "fieldname": "cost_value", "fieldtype": "Currency", "width": 115},
		{"label": _("Reason / Notes"), "fieldname": "reason_note", "fieldtype": "Data", "width": 235},
	]


def _get_chart(bucket_summary):
	return {
		"data": {
			"labels": [b["bucket"] for b in bucket_summary],
			"datasets": [
				{"name": _("Cost Value (₹)"), "values": [flt(b["cost_value"]) for b in bucket_summary]},
				{"name": _("Qty (Units)"), "values": [flt(b["total_qty"]) for b in bucket_summary]},
			],
		},
		"type": "bar",
		"colors": ["#dc2626", "#2563eb"],
		"height": 260,
	}


def execute(filters=None):
	_assert_allowed()
	filters = filters or {}
	view_mode = filters.get("view_mode") or "Item / Voucher Detail"

	detail_rows, bucket_summary, from_date, to_date = _fetch_all_rows(filters)
	columns = _get_columns(view_mode)
	if view_mode == "Bucket Summary":
		bucket_filter = (filters.get("bucket") or "").strip()
		if bucket_filter and bucket_filter in BUCKETS:
			data = []
			for b in bucket_summary:
				if b["bucket"] == bucket_filter:
					data.append(b)
		else:
			data = bucket_summary
	else:
		data = detail_rows

	chart = _get_chart(bucket_summary)

	payload = json.dumps(
		{
			"buckets": bucket_summary,
			"from_date": from_date,
			"to_date": to_date,
			"warehouse": filters.get("warehouse") or "All Warehouses",
		}
	)
	message = f'<script type="application/json" id="selvi-esar-kpi-data">{payload}</script>'

	indicators = {
		"Expired": "Red",
		"Damaged": "Orange",
		"Patient Returned": "Blue",
		"Supplier Returned": "Purple",
		"Adjusted / Other": "Grey",
	}
	report_summary = []
	for b in bucket_summary:
		report_summary.append(
			{
				"value": b["cost_value"],
				"label": _("{0} ({1} qty)").format(b["bucket"], b["total_qty"]),
				"datatype": "Currency",
				"indicator": indicators.get(b["bucket"], "Grey"),
			}
		)

	return columns, data, message, chart, report_summary
