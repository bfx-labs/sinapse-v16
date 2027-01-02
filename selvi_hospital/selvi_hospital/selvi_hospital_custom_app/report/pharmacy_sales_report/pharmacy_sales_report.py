import json
import frappe
from frappe import _
from frappe.utils import cint, flt, get_first_day, today


def _get_base_conditions(filters):
	ist_today = today()
	from_date = filters.get("from_date") or str(get_first_day(ist_today))
	to_date = filters.get("to_date") or ist_today
	warehouse = filters.get("warehouse")
	item_group = filters.get("item_group")
	item_code = filters.get("item_code")

	conditions = [
		"si.docstatus = 1",
		"IFNULL(si.custom_ip_bill_summary, '') = ''",
		"i.is_stock_item = 1",
		"sii.item_code != 'Previous Due'",
		"si.posting_date BETWEEN %(from_date)s AND %(to_date)s",
	]
	params = {
		"from_date": from_date,
		"to_date": to_date,
	}

	if warehouse:
		conditions.append("sii.warehouse = %(warehouse)s")
		params["warehouse"] = warehouse

	if item_group:
		conditions.append("COALESCE(NULLIF(sii.item_group, ''), i.item_group) = %(item_group)s")
		params["item_group"] = item_group

	if item_code:
		conditions.append("sii.item_code = %(item_code)s")
		params["item_code"] = item_code

	return " AND ".join(conditions), params


def _mrp_expr():
	return "COALESCE(NULLIF(sii.custom_mrp, 0), sii.price_list_rate, sii.rate)"


def _get_columns(group_by):
	if group_by == "Product-wise":
		return [
			{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 165},
			{"label": _("Medicine / Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 225},
			{"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 125},
			{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 65},
			{"label": _("Bills"), "fieldname": "bills_count", "fieldtype": "Int", "width": 65},
			{"label": _("Sold Qty"), "fieldname": "sold_qty", "fieldtype": "Float", "width": 90},
			{"label": _("Return Qty"), "fieldname": "return_qty", "fieldtype": "Float", "width": 90},
			{"label": _("Net Qty"), "fieldname": "net_qty", "fieldtype": "Float", "width": 90},
			{"label": _("MRP Value"), "fieldname": "mrp_value", "fieldtype": "Currency", "width": 125},
			{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 115},
			{"label": _("Disc %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 80},
			{"label": _("Net Sales"), "fieldname": "net_sales", "fieldtype": "Currency", "width": 125},
			{"label": _("Avg Rate"), "fieldname": "avg_selling_rate", "fieldtype": "Currency", "width": 100},
		]

	if group_by == "Date-wise":
		return [
			{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 115},
			{"label": _("Bills"), "fieldname": "bills_count", "fieldtype": "Int", "width": 75},
			{"label": _("Return Bills"), "fieldname": "return_bills", "fieldtype": "Int", "width": 95},
			{"label": _("Sold Qty"), "fieldname": "sold_qty", "fieldtype": "Float", "width": 95},
			{"label": _("Return Qty"), "fieldname": "return_qty", "fieldtype": "Float", "width": 95},
			{"label": _("Net Qty"), "fieldname": "net_qty", "fieldtype": "Float", "width": 95},
			{"label": _("MRP Value"), "fieldname": "mrp_value", "fieldtype": "Currency", "width": 135},
			{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 125},
			{"label": _("Disc %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 85},
			{"label": _("Net Sales"), "fieldname": "net_sales", "fieldtype": "Currency", "width": 135},
		]

	if group_by == "Monthly":
		return [
			{"label": _("Month"), "fieldname": "month_label", "fieldtype": "Data", "width": 130},
			{"label": _("Bills"), "fieldname": "bills_count", "fieldtype": "Int", "width": 75},
			{"label": _("Return Bills"), "fieldname": "return_bills", "fieldtype": "Int", "width": 95},
			{"label": _("Sold Qty"), "fieldname": "sold_qty", "fieldtype": "Float", "width": 95},
			{"label": _("Return Qty"), "fieldname": "return_qty", "fieldtype": "Float", "width": 95},
			{"label": _("Net Qty"), "fieldname": "net_qty", "fieldtype": "Float", "width": 95},
			{"label": _("MRP Value"), "fieldname": "mrp_value", "fieldtype": "Currency", "width": 135},
			{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 125},
			{"label": _("Disc %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 85},
			{"label": _("Net Sales"), "fieldname": "net_sales", "fieldtype": "Currency", "width": 135},
		]

	# Batch-wise
	return [
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 160},
		{"label": _("Medicine / Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 215},
		{"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 120},
		{"label": _("Batch No"), "fieldname": "batch_no", "fieldtype": "Link", "options": "Batch", "width": 135},
		{"label": _("Expiry Date"), "fieldname": "expiry_date", "fieldtype": "Date", "width": 105},
		{"label": _("Bills"), "fieldname": "bills_count", "fieldtype": "Int", "width": 65},
		{"label": _("Net Qty"), "fieldname": "net_qty", "fieldtype": "Float", "width": 90},
		{"label": _("MRP Value"), "fieldname": "mrp_value", "fieldtype": "Currency", "width": 125},
		{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 115},
		{"label": _("Disc %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 80},
		{"label": _("Net Sales"), "fieldname": "net_sales", "fieldtype": "Currency", "width": 125},
	]


def _get_medicine_return_summary(params):
	hdr = frappe.db.sql(
		"""
		SELECT
			COUNT(*) AS mr_count,
			ROUND(IFNULL(SUM(total_refund), 0), 2) AS mr_refund
		FROM `tabMedicine Return`
		WHERE docstatus = 1
		  AND return_date BETWEEN %(from_date)s AND %(to_date)s
		""",
		{"from_date": params["from_date"], "to_date": params["to_date"]},
		as_dict=True,
	)
	qty_row = frappe.db.sql(
		"""
		SELECT ROUND(IFNULL(SUM(mri.qty), 0), 2) AS mr_qty
		FROM `tabMedicine Return Item` mri
		INNER JOIN `tabMedicine Return` mr ON mr.name = mri.parent
		WHERE mr.docstatus = 1
		  AND mr.return_date BETWEEN %(from_date)s AND %(to_date)s
		""",
		{"from_date": params["from_date"], "to_date": params["to_date"]},
		as_dict=True,
	)
	h = hdr[0] if hdr else {}
	q = qty_row[0] if qty_row else {}
	return {
		"mr_count": cint(h.get("mr_count")),
		"mr_qty": flt(q.get("mr_qty")),
		"mr_refund": flt(h.get("mr_refund")),
	}


def _get_summary(where_clause, params, include_mr=0):
	mrp_sql = _mrp_expr()
	res = frappe.db.sql(
		f"""
		SELECT
			COUNT(DISTINCT CASE WHEN si.is_return = 0 THEN si.name END) AS sales_bills,
			COUNT(DISTINCT CASE WHEN si.is_return = 1 THEN si.name END) AS return_bills,
			ROUND(IFNULL(SUM(CASE WHEN si.is_return = 0 THEN sii.qty ELSE 0 END), 0), 2) AS sold_qty,
			ROUND(IFNULL(SUM(CASE WHEN si.is_return = 1 THEN ABS(sii.qty) ELSE 0 END), 0), 2) AS return_qty,
			ROUND(IFNULL(SUM(sii.qty), 0), 2) AS net_qty,
			ROUND(IFNULL(SUM({mrp_sql} * sii.qty), 0), 2) AS total_mrp,
			ROUND(IFNULL(SUM(({mrp_sql} - sii.net_rate) * sii.qty), 0), 2) AS total_discount,
			ROUND(IFNULL(SUM(sii.net_amount), 0), 2) AS total_net_sales
		FROM `tabSales Invoice Item` sii
		INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
		INNER JOIN `tabItem` i ON i.name = sii.item_code
		WHERE {where_clause}
		""",
		params,
		as_dict=True,
	)
	row = res[0] if res else {}
	total_mrp = flt(row.get("total_mrp"))
	total_discount = flt(row.get("total_discount"))
	total_net_sales = flt(row.get("total_net_sales"))
	avg_disc_pct = flt(total_discount / total_mrp * 100.0, 2) if total_mrp else 0.0

	mr = _get_medicine_return_summary(params) if include_mr else {"mr_count": 0, "mr_qty": 0.0, "mr_refund": 0.0}

	return {
		"sales_bills": cint(row.get("sales_bills")),
		"return_bills": cint(row.get("return_bills")),
		"sold_qty": flt(row.get("sold_qty")),
		"return_qty": flt(row.get("return_qty")),
		"net_qty": flt(row.get("net_qty")),
		"total_mrp": total_mrp,
		"total_discount": total_discount,
		"avg_disc_pct": avg_disc_pct,
		"total_net_sales": total_net_sales,
		"include_mr": cint(include_mr),
		"mr_count": mr["mr_count"],
		"mr_qty": mr["mr_qty"],
		"mr_refund": mr["mr_refund"],
		"net_after_mr": flt(total_net_sales - mr["mr_refund"], 2),
	}


def _get_data(group_by, where_clause, params):
	mrp_sql = _mrp_expr()

	if group_by == "Product-wise":
		return frappe.db.sql(
			f"""
			SELECT
				sii.item_code,
				MAX(COALESCE(NULLIF(sii.item_name, ''), i.item_name, sii.item_code)) AS item_name,
				MAX(COALESCE(NULLIF(sii.item_group, ''), i.item_group)) AS item_group,
				MAX(sii.uom) AS uom,
				COUNT(DISTINCT CASE WHEN si.is_return = 0 THEN si.name END) AS bills_count,
				ROUND(SUM(CASE WHEN si.is_return = 0 THEN sii.qty ELSE 0 END), 2) AS sold_qty,
				ROUND(SUM(CASE WHEN si.is_return = 1 THEN ABS(sii.qty) ELSE 0 END), 2) AS return_qty,
				ROUND(SUM(sii.qty), 2) AS net_qty,
				ROUND(SUM({mrp_sql} * sii.qty), 2) AS mrp_value,
				ROUND(SUM(({mrp_sql} - sii.net_rate) * sii.qty), 2) AS discount_amount,
				ROUND(
					CASE
						WHEN SUM({mrp_sql} * sii.qty) != 0
						THEN SUM(({mrp_sql} - sii.net_rate) * sii.qty) / SUM({mrp_sql} * sii.qty) * 100
						ELSE 0
					END, 2
				) AS discount_pct,
				ROUND(SUM(sii.net_amount), 2) AS net_sales,
				ROUND(CASE WHEN SUM(sii.qty) != 0 THEN SUM(sii.net_amount) / SUM(sii.qty) ELSE 0 END, 2) AS avg_selling_rate
			FROM `tabSales Invoice Item` sii
			INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
			INNER JOIN `tabItem` i ON i.name = sii.item_code
			WHERE {where_clause}
			GROUP BY sii.item_code
			ORDER BY net_sales DESC, net_qty DESC
			""",
			params,
			as_dict=True,
		)

	if group_by == "Date-wise":
		return frappe.db.sql(
			f"""
			SELECT
				si.posting_date,
				COUNT(DISTINCT CASE WHEN si.is_return = 0 THEN si.name END) AS bills_count,
				COUNT(DISTINCT CASE WHEN si.is_return = 1 THEN si.name END) AS return_bills,
				ROUND(SUM(CASE WHEN si.is_return = 0 THEN sii.qty ELSE 0 END), 2) AS sold_qty,
				ROUND(SUM(CASE WHEN si.is_return = 1 THEN ABS(sii.qty) ELSE 0 END), 2) AS return_qty,
				ROUND(SUM(sii.qty), 2) AS net_qty,
				ROUND(SUM({mrp_sql} * sii.qty), 2) AS mrp_value,
				ROUND(SUM(({mrp_sql} - sii.net_rate) * sii.qty), 2) AS discount_amount,
				ROUND(
					CASE
						WHEN SUM({mrp_sql} * sii.qty) != 0
						THEN SUM(({mrp_sql} - sii.net_rate) * sii.qty) / SUM({mrp_sql} * sii.qty) * 100
						ELSE 0
					END, 2
				) AS discount_pct,
				ROUND(SUM(sii.net_amount), 2) AS net_sales
			FROM `tabSales Invoice Item` sii
			INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
			INNER JOIN `tabItem` i ON i.name = sii.item_code
			WHERE {where_clause}
			GROUP BY si.posting_date
			ORDER BY si.posting_date DESC
			""",
			params,
			as_dict=True,
		)

	if group_by == "Monthly":
		return frappe.db.sql(
			f"""
			SELECT
				DATE_FORMAT(si.posting_date, '%%Y-%%m') AS month_key,
				DATE_FORMAT(si.posting_date, '%%b %%Y') AS month_label,
				COUNT(DISTINCT CASE WHEN si.is_return = 0 THEN si.name END) AS bills_count,
				COUNT(DISTINCT CASE WHEN si.is_return = 1 THEN si.name END) AS return_bills,
				ROUND(SUM(CASE WHEN si.is_return = 0 THEN sii.qty ELSE 0 END), 2) AS sold_qty,
				ROUND(SUM(CASE WHEN si.is_return = 1 THEN ABS(sii.qty) ELSE 0 END), 2) AS return_qty,
				ROUND(SUM(sii.qty), 2) AS net_qty,
				ROUND(SUM({mrp_sql} * sii.qty), 2) AS mrp_value,
				ROUND(SUM(({mrp_sql} - sii.net_rate) * sii.qty), 2) AS discount_amount,
				ROUND(
					CASE
						WHEN SUM({mrp_sql} * sii.qty) != 0
						THEN SUM(({mrp_sql} - sii.net_rate) * sii.qty) / SUM({mrp_sql} * sii.qty) * 100
						ELSE 0
					END, 2
				) AS discount_pct,
				ROUND(SUM(sii.net_amount), 2) AS net_sales
			FROM `tabSales Invoice Item` sii
			INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
			INNER JOIN `tabItem` i ON i.name = sii.item_code
			WHERE {where_clause}
			GROUP BY month_key, month_label
			ORDER BY month_key DESC
			""",
			params,
			as_dict=True,
		)

	# Batch-wise: split multi-batch Serial and Batch Bundle rows proportionally so totals never double-count
	return frappe.db.sql(
		f"""
		SELECT
			sii.item_code,
			MAX(COALESCE(NULLIF(sii.item_name, ''), i.item_name, sii.item_code)) AS item_name,
			MAX(COALESCE(NULLIF(sii.item_group, ''), i.item_group)) AS item_group,
			COALESCE(NULLIF(sbe.batch_no, ''), NULLIF(sii.batch_no, ''), '') AS batch_no,
			MAX(COALESCE(b.expiry_date, sii.custom_expiry_date)) AS expiry_date,
			COUNT(DISTINCT CASE WHEN si.is_return = 0 THEN si.name END) AS bills_count,
			ROUND(SUM(
				sii.qty * CASE
					WHEN sbe.name IS NOT NULL AND IFNULL(sii.stock_qty, 0) != 0
					THEN (CASE WHEN sii.qty < 0 THEN -ABS(sbe.qty) ELSE ABS(sbe.qty) END) / sii.stock_qty
					ELSE 1
				END
			), 2) AS net_qty,
			ROUND(SUM(
				({mrp_sql} * sii.qty) * CASE
					WHEN sbe.name IS NOT NULL AND IFNULL(sii.stock_qty, 0) != 0
					THEN (CASE WHEN sii.qty < 0 THEN -ABS(sbe.qty) ELSE ABS(sbe.qty) END) / sii.stock_qty
					ELSE 1
				END
			), 2) AS mrp_value,
			ROUND(SUM(
				(({mrp_sql} - sii.net_rate) * sii.qty) * CASE
					WHEN sbe.name IS NOT NULL AND IFNULL(sii.stock_qty, 0) != 0
					THEN (CASE WHEN sii.qty < 0 THEN -ABS(sbe.qty) ELSE ABS(sbe.qty) END) / sii.stock_qty
					ELSE 1
				END
			), 2) AS discount_amount,
			ROUND(
				CASE
					WHEN SUM(
						({mrp_sql} * sii.qty) * CASE
							WHEN sbe.name IS NOT NULL AND IFNULL(sii.stock_qty, 0) != 0
							THEN (CASE WHEN sii.qty < 0 THEN -ABS(sbe.qty) ELSE ABS(sbe.qty) END) / sii.stock_qty
							ELSE 1
						END
					) != 0
					THEN SUM(
						(({mrp_sql} - sii.net_rate) * sii.qty) * CASE
							WHEN sbe.name IS NOT NULL AND IFNULL(sii.stock_qty, 0) != 0
							THEN (CASE WHEN sii.qty < 0 THEN -ABS(sbe.qty) ELSE ABS(sbe.qty) END) / sii.stock_qty
							ELSE 1
						END
					) / SUM(
						({mrp_sql} * sii.qty) * CASE
							WHEN sbe.name IS NOT NULL AND IFNULL(sii.stock_qty, 0) != 0
							THEN (CASE WHEN sii.qty < 0 THEN -ABS(sbe.qty) ELSE ABS(sbe.qty) END) / sii.stock_qty
							ELSE 1
						END
					) * 100
					ELSE 0
				END, 2
			) AS discount_pct,
			ROUND(SUM(
				sii.net_amount * CASE
					WHEN sbe.name IS NOT NULL AND IFNULL(sii.stock_qty, 0) != 0
					THEN (CASE WHEN sii.qty < 0 THEN -ABS(sbe.qty) ELSE ABS(sbe.qty) END) / sii.stock_qty
					ELSE 1
				END
			), 2) AS net_sales
		FROM `tabSales Invoice Item` sii
		INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
		INNER JOIN `tabItem` i ON i.name = sii.item_code
		LEFT JOIN `tabSerial and Batch Bundle` sbb
			ON sbb.name = sii.serial_and_batch_bundle
			AND sbb.docstatus = 1
			AND IFNULL(sbb.is_cancelled, 0) = 0
		LEFT JOIN `tabSerial and Batch Entry` sbe
			ON sbe.parent = sbb.name
			AND IFNULL(sii.batch_no, '') = ''
		LEFT JOIN `tabBatch` b
			ON b.name = COALESCE(NULLIF(sbe.batch_no, ''), NULLIF(sii.batch_no, ''))
		WHERE {where_clause}
		GROUP BY sii.item_code, COALESCE(NULLIF(sbe.batch_no, ''), NULLIF(sii.batch_no, ''), '')
		ORDER BY net_sales DESC, net_qty DESC
		""",
		params,
		as_dict=True,
	)


def _get_chart(group_by, data):
	if not data:
		return None

	if group_by == "Product-wise":
		rows = sorted(data, key=lambda r: flt(r.get("net_sales")), reverse=True)[:10]
		labels = [(r.get("item_name") or r.get("item_code") or "")[:24] for r in rows]
	elif group_by == "Date-wise":
		rows = sorted(data, key=lambda r: str(r.get("posting_date")))[-31:]
		labels = [str(r.get("posting_date")) for r in rows]
	elif group_by == "Monthly":
		rows = sorted(data, key=lambda r: str(r.get("month_key")))[-12:]
		labels = [r.get("month_label") for r in rows]
	else:
		rows = sorted(data, key=lambda r: flt(r.get("net_sales")), reverse=True)[:10]
		labels = [f"{(r.get('item_code') or '')[:14]} ({r.get('batch_no') or '-'})" for r in rows]

	return {
		"data": {
			"labels": labels,
			"datasets": [
				{"name": _("MRP Value"), "values": [flt(r.get("mrp_value")) for r in rows]},
				{"name": _("Discount"), "values": [flt(r.get("discount_amount")) for r in rows]},
				{"name": _("Net Sales"), "values": [flt(r.get("net_sales")) for r in rows]},
			],
		},
		"type": "bar",
		"colors": ["#64748b", "#d97706", "#059669"],
		"height": 260,
	}


def execute(filters=None):
	filters = filters or {}
	group_by = filters.get("group_by") or "Product-wise"
	include_mr = cint(filters.get("include_medicine_returns"))

	where_clause, params = _get_base_conditions(filters)
	columns = _get_columns(group_by)
	data = _get_data(group_by, where_clause, params)
	summary = _get_summary(where_clause, params, include_mr)
	chart = _get_chart(group_by, data)

	payload = json.dumps({
		**summary,
		"group_by": group_by,
		"warehouse": filters.get("warehouse") or "All Warehouses",
		"from_date": params["from_date"],
		"to_date": params["to_date"],
	})
	message = f'<script type="application/json" id="selvi-psr-kpi-data">{payload}</script>'

	report_summary = [
		{"value": summary["total_mrp"], "label": _("Gross MRP Sales"), "datatype": "Currency", "indicator": "Blue"},
		{"value": summary["total_discount"], "label": _("Total Discount ({0}%)").format(summary["avg_disc_pct"]), "datatype": "Currency", "indicator": "Orange"},
		{"value": summary["total_net_sales"], "label": _("Net Pharmacy Sales"), "datatype": "Currency", "indicator": "Green"},
		{"value": summary["net_qty"], "label": _("Net Qty Sold ({0} bills)").format(summary["sales_bills"]), "datatype": "Float", "indicator": "Purple"},
	]

	return columns, data, message, chart, report_summary
