import json
import frappe
from frappe import _
from frappe.utils import cint, flt, get_first_day, today


ALLOWED_ROLES = {
	"Administrator",
	"Super Admin",
	"Accounts Manager",
	"Accounts User",
	"Hospital Accountant",
}


def _assert_allowed():
	if frappe.session.user == "Administrator":
		return
	roles = set(frappe.get_roles(frappe.session.user))
	if not (roles & ALLOWED_ROLES):
		frappe.throw(_("You are not permitted to view Pharmacy Purchase Report."), frappe.PermissionError)


def _fetch_purchase_lines(filters):
	ist_today = today()
	from_date = filters.get("from_date") or str(get_first_day(ist_today))
	to_date = filters.get("to_date") or ist_today
	include_returns = cint(filters.get("include_returns", 1))

	pr_conds = [
		"pr.docstatus = 1",
		"pr.posting_date BETWEEN %(from_date)s AND %(to_date)s",
	]
	pi_conds = [
		"pi.docstatus = 1",
		"pi.posting_date BETWEEN %(from_date)s AND %(to_date)s",
		"IFNULL(pii.purchase_receipt, '') = ''",
		"IFNULL(pii.pr_detail, '') = ''",
	]
	params = {
		"from_date": from_date,
		"to_date": to_date,
	}

	if not include_returns:
		pr_conds.append("IFNULL(pr.is_return, 0) = 0")
		pi_conds.append("IFNULL(pi.is_return, 0) = 0")

	if filters.get("supplier"):
		pr_conds.append("pr.supplier = %(supplier)s")
		pi_conds.append("pi.supplier = %(supplier)s")
		params["supplier"] = filters.get("supplier")

	if filters.get("warehouse"):
		pr_conds.append("pri.warehouse = %(warehouse)s")
		pi_conds.append("pii.warehouse = %(warehouse)s")
		params["warehouse"] = filters.get("warehouse")

	if filters.get("item_group"):
		pr_conds.append("COALESCE(NULLIF(pri.item_group, ''), i.item_group) = %(item_group)s")
		pi_conds.append("COALESCE(NULLIF(pii.item_group, ''), i.item_group) = %(item_group)s")
		params["item_group"] = filters.get("item_group")

	if filters.get("item_code"):
		pr_conds.append("pri.item_code = %(item_code)s")
		pi_conds.append("pii.item_code = %(item_code)s")
		params["item_code"] = filters.get("item_code")

	if filters.get("voucher_no"):
		pr_conds.append("pr.name = %(voucher_no)s")
		pi_conds.append("pi.name = %(voucher_no)s")
		params["voucher_no"] = filters.get("voucher_no").strip()

	pr_where = " AND ".join(pr_conds)
	pi_where = " AND ".join(pi_conds)

	# PR lines + linked PI bill number reference (no double counting: linked PI rows are excluded below)
	pr_sql = f"""
		SELECT
			'Purchase Receipt' AS voucher_type,
			pr.name AS voucher_no,
			pr.posting_date,
			pr.supplier,
			COALESCE(NULLIF(pr.supplier_name, ''), pr.supplier) AS supplier_name,
			COALESCE(
				NULLIF(pr.custom_bill_no, ''),
				(
					SELECT pi_ref.bill_no
					FROM `tabPurchase Invoice Item` pii_ref
					INNER JOIN `tabPurchase Invoice` pi_ref ON pi_ref.name = pii_ref.parent
					WHERE pii_ref.purchase_receipt = pr.name
					  AND pi_ref.docstatus = 1
					  AND IFNULL(pi_ref.bill_no, '') != ''
					LIMIT 1
				),
				''
			) AS bill_no,
			IFNULL(pr.is_return, 0) AS is_return,
			IFNULL(pr.net_total, 0) AS doc_net_total,
			IFNULL(pr.total_taxes_and_charges, 0) AS doc_total_gst,
			pri.name AS line_name,
			pri.item_code,
			COALESCE(NULLIF(pri.item_name, ''), i.item_name, pri.item_code) AS item_name,
			COALESCE(NULLIF(pri.item_group, ''), i.item_group) AS item_group,
			COALESCE(NULLIF(pri.stock_uom, ''), i.stock_uom, pri.uom) AS stock_uom,
			pri.warehouse,
			COALESCE(NULLIF(pri.batch_no, ''), '') AS batch_no,
			IFNULL(pri.qty, 0) AS qty,
			IFNULL(NULLIF(pri.stock_qty, 0), IFNULL(pri.qty, 0) * IFNULL(NULLIF(pri.conversion_factor, 0), 1)) AS stock_qty,
			IFNULL(pri.price_list_rate, 0) AS price_list_rate,
			IFNULL(pri.rate, 0) AS rate,
			IFNULL(pri.discount_amount, 0) AS line_discount_per_unit,
			IFNULL(pri.discount_percentage, 0) AS discount_percentage,
			IFNULL(pri.distributed_discount_amount, 0) AS distributed_discount_amount,
			COALESCE(NULLIF(pri.base_net_amount, 0), pri.net_amount, 0) AS net_amount,
			IFNULL(pri.amount, 0) AS amount,
			IFNULL(pri.is_free_item, 0) AS is_free_item,
			IFNULL(pri.custom_amount_before_discount, 0) AS custom_amount_before_discount
		FROM `tabPurchase Receipt Item` pri
		INNER JOIN `tabPurchase Receipt` pr ON pr.name = pri.parent
		LEFT JOIN `tabItem` i ON i.name = pri.item_code
		WHERE {pr_where}
	"""

	# Standalone PI lines (and standalone PI supplier returns) not already tied to a Purchase Receipt
	pi_sql = f"""
		SELECT
			'Purchase Invoice' AS voucher_type,
			pi.name AS voucher_no,
			pi.posting_date,
			pi.supplier,
			COALESCE(NULLIF(pi.supplier_name, ''), pi.supplier) AS supplier_name,
			IFNULL(pi.bill_no, '') AS bill_no,
			IFNULL(pi.is_return, 0) AS is_return,
			IFNULL(pi.net_total, 0) AS doc_net_total,
			IFNULL(pi.total_taxes_and_charges, 0) AS doc_total_gst,
			pii.name AS line_name,
			pii.item_code,
			COALESCE(NULLIF(pii.item_name, ''), i.item_name, pii.item_code) AS item_name,
			COALESCE(NULLIF(pii.item_group, ''), i.item_group) AS item_group,
			COALESCE(NULLIF(pii.stock_uom, ''), i.stock_uom, pii.uom) AS stock_uom,
			pii.warehouse,
			COALESCE(NULLIF(pii.batch_no, ''), '') AS batch_no,
			IFNULL(pii.qty, 0) AS qty,
			IFNULL(NULLIF(pii.stock_qty, 0), IFNULL(pii.qty, 0) * IFNULL(NULLIF(pii.conversion_factor, 0), 1)) AS stock_qty,
			IFNULL(pii.price_list_rate, 0) AS price_list_rate,
			IFNULL(pii.rate, 0) AS rate,
			IFNULL(pii.discount_amount, 0) AS line_discount_per_unit,
			IFNULL(pii.discount_percentage, 0) AS discount_percentage,
			IFNULL(pii.distributed_discount_amount, 0) AS distributed_discount_amount,
			COALESCE(NULLIF(pii.base_net_amount, 0), pii.net_amount, 0) AS net_amount,
			IFNULL(pii.amount, 0) AS amount,
			IFNULL(pii.is_free_item, 0) AS is_free_item,
			IFNULL(pii.custom_amount_before_discount, 0) AS custom_amount_before_discount
		FROM `tabPurchase Invoice Item` pii
		INNER JOIN `tabPurchase Invoice` pi ON pi.name = pii.parent
		LEFT JOIN `tabItem` i ON i.name = pii.item_code
		WHERE {pi_where}
	"""

	pr_rows = frappe.db.sql(pr_sql, params, as_dict=True)
	pi_rows = frappe.db.sql(pi_sql, params, as_dict=True)
	return pr_rows + pi_rows, from_date, to_date


def _enrich_lines(raw_rows):
	lines = []
	for r in raw_rows:
		is_return = cint(r.get("is_return"))
		qty = flt(r.get("qty"))
		stock_qty = flt(r.get("stock_qty"))
		net_amount = flt(r.get("net_amount"))
		rate = flt(r.get("rate"))
		price_list_rate = flt(r.get("price_list_rate"))
		is_free = cint(r.get("is_free_item")) == 1 or (net_amount == 0 and rate == 0)

		if is_free:
			paid_qty = 0.0
			free_qty = stock_qty
			gross_amount = 0.0
			discount_amount = 0.0
			net_amount = 0.0
			pro_rata_gst = 0.0
		else:
			paid_qty = stock_qty
			free_qty = 0.0
			dist_disc = flt(r.get("distributed_discount_amount"))
			if price_list_rate > 0:
				gross_amount = price_list_rate * qty
			elif flt(r.get("custom_amount_before_discount")) != 0:
				raw_gross = abs(flt(r.get("custom_amount_before_discount")))
				gross_amount = -raw_gross if is_return else raw_gross
			else:
				gross_amount = net_amount + (flt(r.get("line_discount_per_unit")) * qty) + dist_disc

			discount_amount = gross_amount - net_amount
			# Guard against tiny floating-point noise or price-list < billed rate markup
			if not is_return and discount_amount < 0:
				gross_amount = net_amount
				discount_amount = 0.0
			if is_return and discount_amount > 0:
				gross_amount = net_amount
				discount_amount = 0.0

			doc_net_total = flt(r.get("doc_net_total"))
			doc_total_gst = flt(r.get("doc_total_gst"))
			if doc_net_total != 0 and doc_total_gst != 0:
				pro_rata_gst = doc_total_gst * (net_amount / doc_net_total)
			else:
				pro_rata_gst = 0.0

		total_qty = paid_qty + free_qty
		return_qty = abs(stock_qty) if is_return else 0.0
		return_amount = abs(net_amount) if is_return else 0.0

		lines.append(
			{
				"voucher_type": r.get("voucher_type"),
				"voucher_no": r.get("voucher_no"),
				"posting_date": r.get("posting_date"),
				"month_key": str(r.get("posting_date"))[:7],
				"month_label": frappe.utils.formatdate(r.get("posting_date"), "MMM YYYY"),
				"supplier": r.get("supplier"),
				"supplier_name": r.get("supplier_name"),
				"bill_no": r.get("bill_no") or "",
				"is_return": is_return,
				"item_code": r.get("item_code"),
				"item_name": r.get("item_name"),
				"item_group": r.get("item_group"),
				"stock_uom": r.get("stock_uom") or "Nos",
				"warehouse": r.get("warehouse"),
				"batch_no": r.get("batch_no") or "",
				"paid_qty": paid_qty,
				"free_qty": free_qty,
				"total_qty": total_qty,
				"return_qty": return_qty,
				"return_amount": return_amount,
				"gross_amount": gross_amount,
				"discount_amount": discount_amount,
				"net_amount": net_amount,
				"pro_rata_gst": pro_rata_gst,
				"incl_gst_total": net_amount + pro_rata_gst,
			}
		)
	return lines


def _new_bucket():
	return {
		"vouchers": set(),
		"return_vouchers": set(),
		"paid_qty": 0.0,
		"free_qty": 0.0,
		"total_qty": 0.0,
		"return_qty": 0.0,
		"return_amount": 0.0,
		"gross_amount": 0.0,
		"discount_amount": 0.0,
		"net_amount": 0.0,
		"pro_rata_gst": 0.0,
		"incl_gst_total": 0.0,
	}


def _accumulate(bucket, ln):
	if ln["is_return"]:
		bucket["return_vouchers"].add(ln["voucher_no"])
	else:
		bucket["vouchers"].add(ln["voucher_no"])
	bucket["paid_qty"] += ln["paid_qty"]
	bucket["free_qty"] += ln["free_qty"]
	bucket["total_qty"] += ln["total_qty"]
	bucket["return_qty"] += ln["return_qty"]
	bucket["return_amount"] += ln["return_amount"]
	bucket["gross_amount"] += ln["gross_amount"]
	bucket["discount_amount"] += ln["discount_amount"]
	bucket["net_amount"] += ln["net_amount"]
	bucket["pro_rata_gst"] += ln["pro_rata_gst"]
	bucket["incl_gst_total"] += ln["incl_gst_total"]


def _finalize_metrics(b):
	gross = flt(b["gross_amount"], 2)
	disc = flt(b["discount_amount"], 2)
	net = flt(b["net_amount"], 2)
	gst = flt(b["pro_rata_gst"], 2)
	incl = flt(b["incl_gst_total"], 2)
	total_qty = flt(b["total_qty"], 2)
	eff_cost = flt(net / total_qty, 4) if total_qty != 0 else 0.0
	disc_pct = flt(disc / gross * 100.0, 2) if gross != 0 else 0.0
	return {
		"bills_count": len(b["vouchers"]),
		"return_bills": len(b["return_vouchers"]),
		"paid_qty": flt(b["paid_qty"], 2),
		"free_qty": flt(b["free_qty"], 2),
		"total_qty": total_qty,
		"return_qty": flt(b["return_qty"], 2),
		"return_amount": flt(b["return_amount"], 2),
		"gross_amount": gross,
		"discount_amount": disc,
		"discount_pct": disc_pct,
		"net_purchase": net,
		"effective_cost": eff_cost,
		"input_gst_ref": gst,
		"incl_gst_ref": incl,
	}


def _get_columns(group_by):
	common_tail = [
		{"label": _("Paid Qty (Stock)"), "fieldname": "paid_qty", "fieldtype": "Float", "width": 105},
		{"label": _("Free Qty (Stock)"), "fieldname": "free_qty", "fieldtype": "Float", "width": 105},
		{"label": _("Net Total Qty"), "fieldname": "total_qty", "fieldtype": "Float", "width": 105},
		{"label": _("Return Qty"), "fieldname": "return_qty", "fieldtype": "Float", "width": 90},
		{"label": _("Gross (Ex-GST)"), "fieldname": "gross_amount", "fieldtype": "Currency", "width": 120},
		{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 105},
		{"label": _("Disc %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 75},
		{"label": _("Net Cost (Ex-GST)"), "fieldname": "net_purchase", "fieldtype": "Currency", "width": 130},
		{"label": _("Input GST (Ref)"), "fieldname": "input_gst_ref", "fieldtype": "Currency", "width": 115},
		{"label": _("Incl. GST Total (Ref)"), "fieldname": "incl_gst_ref", "fieldtype": "Currency", "width": 135},
	]

	if group_by == "Monthly":
		return [
			{"label": _("Month"), "fieldname": "month_label", "fieldtype": "Data", "width": 120},
			{"label": _("Vouchers"), "fieldname": "bills_count", "fieldtype": "Int", "width": 80},
			{"label": _("Return Docs"), "fieldname": "return_bills", "fieldtype": "Int", "width": 95},
		] + common_tail

	if group_by == "Supplier-wise":
		return [
			{"label": _("Supplier"), "fieldname": "supplier", "fieldtype": "Link", "options": "Supplier", "width": 175},
			{"label": _("Supplier Name"), "fieldname": "supplier_name", "fieldtype": "Data", "width": 195},
			{"label": _("Vouchers"), "fieldname": "bills_count", "fieldtype": "Int", "width": 80},
			{"label": _("Return Docs"), "fieldname": "return_bills", "fieldtype": "Int", "width": 95},
		] + common_tail

	if group_by == "Voucher-wise":
		return [
			{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
			{"label": _("Voucher Type"), "fieldname": "voucher_type", "fieldtype": "Data", "width": 125},
			{"label": _("Voucher No"), "fieldname": "voucher_no", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 155},
			{"label": _("Bill No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 95},
			{"label": _("Supplier"), "fieldname": "supplier", "fieldtype": "Link", "options": "Supplier", "width": 155},
			{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 150},
			{"label": _("Stock UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 75},
			{"label": _("Return?"), "fieldname": "is_return_label", "fieldtype": "Data", "width": 75},
			{"label": _("Paid Qty (Stock)"), "fieldname": "paid_qty", "fieldtype": "Float", "width": 100},
			{"label": _("Free Qty (Stock)"), "fieldname": "free_qty", "fieldtype": "Float", "width": 100},
			{"label": _("Net Total Qty"), "fieldname": "total_qty", "fieldtype": "Float", "width": 100},
			{"label": _("Gross (Ex-GST)"), "fieldname": "gross_amount", "fieldtype": "Currency", "width": 115},
			{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 100},
			{"label": _("Disc %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 70},
			{"label": _("Net Cost (Ex-GST)"), "fieldname": "net_purchase", "fieldtype": "Currency", "width": 125},
			{"label": _("Eff. Cost / Unit"), "fieldname": "effective_cost", "fieldtype": "Float", "precision": 3, "width": 115},
			{"label": _("Input GST (Ref)"), "fieldname": "input_gst_ref", "fieldtype": "Currency", "width": 110},
			{"label": _("Incl. GST Total (Ref)"), "fieldname": "incl_gst_ref", "fieldtype": "Currency", "width": 130},
		]

	# Product-wise
	return [
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 160},
		{"label": _("Medicine / Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 210},
		{"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 120},
		{"label": _("Stock UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 75},
		{"label": _("Vouchers"), "fieldname": "bills_count", "fieldtype": "Int", "width": 75},
		{"label": _("Paid Qty (Stock)"), "fieldname": "paid_qty", "fieldtype": "Float", "width": 100},
		{"label": _("Free Qty (Stock)"), "fieldname": "free_qty", "fieldtype": "Float", "width": 100},
		{"label": _("Net Total Qty"), "fieldname": "total_qty", "fieldtype": "Float", "width": 100},
		{"label": _("Return Qty"), "fieldname": "return_qty", "fieldtype": "Float", "width": 85},
		{"label": _("Gross (Ex-GST)"), "fieldname": "gross_amount", "fieldtype": "Currency", "width": 115},
		{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 100},
		{"label": _("Disc %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 70},
		{"label": _("Net Cost (Ex-GST)"), "fieldname": "net_purchase", "fieldtype": "Currency", "width": 125},
		{"label": _("Eff. Cost / Unit"), "fieldname": "effective_cost", "fieldtype": "Float", "precision": 3, "width": 115},
		{"label": _("Input GST (Ref)"), "fieldname": "input_gst_ref", "fieldtype": "Currency", "width": 110},
		{"label": _("Incl. GST Total (Ref)"), "fieldname": "incl_gst_ref", "fieldtype": "Currency", "width": 130},
	]


def _aggregate(lines, group_by):
	groups = {}
	for ln in lines:
		if group_by == "Monthly":
			key = ln["month_key"]
			if key not in groups:
				b = _new_bucket()
				b["month_key"] = key
				b["month_label"] = ln["month_label"]
				groups[key] = b
		elif group_by == "Supplier-wise":
			key = ln["supplier"]
			if key not in groups:
				b = _new_bucket()
				b["supplier"] = ln["supplier"]
				b["supplier_name"] = ln["supplier_name"]
				groups[key] = b
		elif group_by == "Voucher-wise":
			key = (ln["voucher_type"], ln["voucher_no"], ln["item_code"], ln["is_return"])
			if key not in groups:
				b = _new_bucket()
				b["posting_date"] = ln["posting_date"]
				b["voucher_type"] = ln["voucher_type"]
				b["voucher_no"] = ln["voucher_no"]
				b["bill_no"] = ln["bill_no"]
				b["supplier"] = ln["supplier"]
				b["item_code"] = ln["item_code"]
				b["stock_uom"] = ln["stock_uom"]
				b["is_return_label"] = "Return" if ln["is_return"] else "Purchase"
				groups[key] = b
		else:
			key = ln["item_code"]
			if key not in groups:
				b = _new_bucket()
				b["item_code"] = ln["item_code"]
				b["item_name"] = ln["item_name"]
				b["item_group"] = ln["item_group"]
				b["stock_uom"] = ln["stock_uom"]
				groups[key] = b

		_accumulate(groups[key], ln)

	rows = []
	for b in groups.values():
		metrics = _finalize_metrics(b)
		row = dict(metrics)
		for k in (
			"month_key",
			"month_label",
			"supplier",
			"supplier_name",
			"posting_date",
			"voucher_type",
			"voucher_no",
			"bill_no",
			"item_code",
			"item_name",
			"item_group",
			"stock_uom",
			"is_return_label",
		):
			if k in b:
				row[k] = b[k]
		rows.append(row)

	if group_by == "Monthly":
		rows.sort(key=lambda x: x.get("month_key") or "", reverse=True)
	elif group_by == "Voucher-wise":
		rows.sort(key=lambda x: (str(x.get("posting_date") or ""), x.get("voucher_no") or "", x.get("item_code") or ""), reverse=True)
	else:
		rows.sort(key=lambda x: flt(x.get("net_purchase")), reverse=True)

	return rows


def _get_chart(group_by, data):
	if not data:
		return None

	if group_by == "Monthly":
		rows = sorted(data, key=lambda r: str(r.get("month_key") or ""))[-12:]
		labels = [r.get("month_label") for r in rows]
	elif group_by == "Supplier-wise":
		rows = sorted(data, key=lambda r: flt(r.get("net_purchase")), reverse=True)[:10]
		labels = [(r.get("supplier_name") or r.get("supplier") or "")[:22] for r in rows]
	elif group_by == "Voucher-wise":
		rows = sorted(data, key=lambda r: flt(r.get("net_purchase")), reverse=True)[:10]
		labels = [f"{r.get('voucher_no')[-6:]} / {(r.get('item_code') or '')[:12]}" for r in rows]
	else:
		rows = sorted(data, key=lambda r: flt(r.get("net_purchase")), reverse=True)[:10]
		labels = [(r.get("item_name") or r.get("item_code") or "")[:22] for r in rows]

	return {
		"data": {
			"labels": labels,
			"datasets": [
				{"name": _("Net Cost (Ex-GST)"), "values": [flt(r.get("net_purchase")) for r in rows]},
				{"name": _("Input GST (Ref)"), "values": [flt(r.get("input_gst_ref")) for r in rows]},
				{"name": _("Discount"), "values": [flt(r.get("discount_amount")) for r in rows]},
			],
		},
		"type": "bar",
		"colors": ["#0f766e", "#64748b", "#d97706"],
		"height": 260,
	}


def execute(filters=None):
	_assert_allowed()
	filters = filters or {}
	group_by = filters.get("group_by") or "Product-wise"

	raw_rows, from_date, to_date = _fetch_purchase_lines(filters)
	lines = _enrich_lines(raw_rows)
	columns = _get_columns(group_by)
	data = _aggregate(lines, group_by)

	total_bucket = _new_bucket()
	for ln in lines:
		_accumulate(total_bucket, ln)
	summary = _finalize_metrics(total_bucket)

	chart = _get_chart(group_by, data)

	payload = json.dumps(
		{
			**summary,
			"group_by": group_by,
			"warehouse": filters.get("warehouse") or "All Warehouses",
			"from_date": from_date,
			"to_date": to_date,
		}
	)
	message = f'<script type="application/json" id="selvi-ppr-kpi-data">{payload}</script>'

	report_summary = [
		{"value": summary["net_purchase"], "label": _("Net Purchase (Ex-GST)"), "datatype": "Currency", "indicator": "Green"},
		{"value": summary["discount_amount"], "label": _("Purchase Discount ({0}%)").format(summary["discount_pct"]), "datatype": "Currency", "indicator": "Orange"},
		{"value": summary["free_qty"], "label": _("Free Qty (Stock UOM)"), "datatype": "Float", "indicator": "Blue"},
		{"value": summary["input_gst_ref"], "label": _("Input GST (Ref)"), "datatype": "Currency", "indicator": "Purple"},
	]

	return columns, data, message, chart, report_summary
