import json
import frappe
from frappe import _
from frappe.utils import cint, flt, get_first_day, today


DEFAULT_WAREHOUSE = "Pharmacy - SH"


def _get_base_conditions(filters):
	ist_today = today()
	from_date = filters.get("from_date") or str(get_first_day(ist_today))
	to_date = filters.get("to_date") or ist_today
	warehouse = filters.get("warehouse")
	patient = filters.get("patient")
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

	if patient:
		conditions.append("si.patient = %(patient)s")
		params["patient"] = patient

	if item_code:
		conditions.append("sii.item_code = %(item_code)s")
		params["item_code"] = item_code

	return " AND ".join(conditions), params


def _mrp_expr():
	return "COALESCE(NULLIF(sii.custom_mrp, 0), sii.price_list_rate, sii.rate)"


def _get_columns(group_by):
	if group_by == "Bill-wise":
		return [
			{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 105},
			{"label": _("Invoice"), "fieldname": "invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 175},
			{"label": _("Patient"), "fieldname": "patient", "fieldtype": "Link", "options": "Patient", "width": 130},
			{"label": _("Patient / Customer Name"), "fieldname": "patient_name", "fieldtype": "Data", "width": 190},
			{"label": _("Type"), "fieldname": "bill_type", "fieldtype": "Data", "width": 75},
			{"label": _("Items"), "fieldname": "items_count", "fieldtype": "Int", "width": 65},
			{"label": _("Qty"), "fieldname": "total_qty", "fieldtype": "Float", "width": 85},
			{"label": _("MRP Value"), "fieldname": "mrp_value", "fieldtype": "Currency", "width": 125},
			{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 120},
			{"label": _("Discount %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 95},
			{"label": _("Net Sales"), "fieldname": "net_sales", "fieldtype": "Currency", "width": 125},
			{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 105},
		]

	if group_by == "Product-wise":
		return [
			{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 165},
			{"label": _("Medicine / Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 225},
			{"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 130},
			{"label": _("Bills"), "fieldname": "bills_count", "fieldtype": "Int", "width": 70},
			{"label": _("Qty"), "fieldname": "total_qty", "fieldtype": "Float", "width": 90},
			{"label": _("Avg Unit MRP"), "fieldname": "avg_unit_mrp", "fieldtype": "Currency", "width": 115},
			{"label": _("MRP Value"), "fieldname": "mrp_value", "fieldtype": "Currency", "width": 125},
			{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 120},
			{"label": _("Discount %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 95},
			{"label": _("Avg Net Rate"), "fieldname": "avg_net_rate", "fieldtype": "Currency", "width": 115},
			{"label": _("Net Sales"), "fieldname": "net_sales", "fieldtype": "Currency", "width": 125},
		]

	if group_by == "Daily":
		return [
			{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 120},
			{"label": _("Total Bills"), "fieldname": "total_bills", "fieldtype": "Int", "width": 95},
			{"label": _("Discounted Bills"), "fieldname": "discounted_bills", "fieldtype": "Int", "width": 125},
			{"label": _("Total Qty"), "fieldname": "total_qty", "fieldtype": "Float", "width": 100},
			{"label": _("MRP Value"), "fieldname": "mrp_value", "fieldtype": "Currency", "width": 140},
			{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 130},
			{"label": _("Discount %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 105},
			{"label": _("Net Sales"), "fieldname": "net_sales", "fieldtype": "Currency", "width": 140},
		]

	# Monthly
	return [
		{"label": _("Month"), "fieldname": "month_label", "fieldtype": "Data", "width": 135},
		{"label": _("Total Bills"), "fieldname": "total_bills", "fieldtype": "Int", "width": 95},
		{"label": _("Discounted Bills"), "fieldname": "discounted_bills", "fieldtype": "Int", "width": 125},
		{"label": _("Total Qty"), "fieldname": "total_qty", "fieldtype": "Float", "width": 100},
		{"label": _("MRP Value"), "fieldname": "mrp_value", "fieldtype": "Currency", "width": 140},
		{"label": _("Discount"), "fieldname": "discount_amount", "fieldtype": "Currency", "width": 130},
		{"label": _("Discount %"), "fieldname": "discount_pct", "fieldtype": "Percent", "width": 105},
		{"label": _("Net Sales"), "fieldname": "net_sales", "fieldtype": "Currency", "width": 140},
	]


def _get_summary(where_clause, params, only_discounted=0):
	mrp_sql = _mrp_expr()
	res = frappe.db.sql(
		f"""
		SELECT
			COUNT(DISTINCT si.name) AS total_bills,
			COUNT(DISTINCT CASE WHEN ({mrp_sql} - sii.net_rate) > 0.005 THEN si.name END) AS discounted_bills,
			ROUND(IFNULL(SUM(sii.qty), 0), 2) AS total_qty,
			ROUND(IFNULL(SUM({mrp_sql} * sii.qty), 0), 2) AS total_mrp,
			ROUND(IFNULL(SUM(sii.net_amount), 0), 2) AS total_net_sales,
			ROUND(IFNULL(SUM(({mrp_sql} - sii.net_rate) * sii.qty), 0), 2) AS total_discount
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
	total_bills = cint(row.get("total_bills"))
	discounted_bills = cint(row.get("discounted_bills"))
	avg_disc_pct = flt(total_discount / total_mrp * 100.0, 2) if total_mrp else 0.0
	disc_bill_pct = flt(discounted_bills / total_bills * 100.0, 1) if total_bills else 0.0

	return {
		"total_mrp": total_mrp,
		"total_discount": total_discount,
		"total_net_sales": total_net_sales,
		"total_qty": flt(row.get("total_qty")),
		"total_bills": total_bills,
		"discounted_bills": discounted_bills,
		"avg_disc_pct": avg_disc_pct,
		"disc_bill_pct": disc_bill_pct,
		"only_discounted": cint(only_discounted),
	}


def _get_data(group_by, where_clause, params, only_discounted):
	mrp_sql = _mrp_expr()
	having_sql = "HAVING ABS(discount_amount) > 0.005" if only_discounted else ""

	if group_by == "Bill-wise":
		return frappe.db.sql(
			f"""
			SELECT
				si.posting_date,
				si.name AS invoice,
				IFNULL(si.patient, '') AS patient,
				COALESCE(NULLIF(si.patient_name, ''), NULLIF(si.customer_name, ''), si.customer) AS patient_name,
				CASE WHEN si.is_return = 1 THEN 'Return' ELSE 'Sale' END AS bill_type,
				COUNT(sii.name) AS items_count,
				ROUND(SUM(sii.qty), 2) AS total_qty,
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
				si.status
			FROM `tabSales Invoice Item` sii
			INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
			INNER JOIN `tabItem` i ON i.name = sii.item_code
			WHERE {where_clause}
			GROUP BY si.name, si.posting_date, si.patient, si.patient_name, si.customer_name, si.customer, si.is_return, si.status
			{having_sql}
			ORDER BY si.posting_date DESC, si.name DESC
			""",
			params,
			as_dict=True,
		)

	if group_by == "Product-wise":
		return frappe.db.sql(
			f"""
			SELECT
				sii.item_code,
				MAX(COALESCE(NULLIF(sii.item_name, ''), i.item_name, sii.item_code)) AS item_name,
				MAX(COALESCE(NULLIF(sii.item_group, ''), i.item_group)) AS item_group,
				COUNT(DISTINCT si.name) AS bills_count,
				ROUND(SUM(sii.qty), 2) AS total_qty,
				ROUND(CASE WHEN SUM(sii.qty) != 0 THEN SUM({mrp_sql} * sii.qty) / SUM(sii.qty) ELSE 0 END, 2) AS avg_unit_mrp,
				ROUND(SUM({mrp_sql} * sii.qty), 2) AS mrp_value,
				ROUND(SUM(({mrp_sql} - sii.net_rate) * sii.qty), 2) AS discount_amount,
				ROUND(
					CASE
						WHEN SUM({mrp_sql} * sii.qty) != 0
						THEN SUM(({mrp_sql} - sii.net_rate) * sii.qty) / SUM({mrp_sql} * sii.qty) * 100
						ELSE 0
					END, 2
				) AS discount_pct,
				ROUND(CASE WHEN SUM(sii.qty) != 0 THEN SUM(sii.net_amount) / SUM(sii.qty) ELSE 0 END, 2) AS avg_net_rate,
				ROUND(SUM(sii.net_amount), 2) AS net_sales
			FROM `tabSales Invoice Item` sii
			INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
			INNER JOIN `tabItem` i ON i.name = sii.item_code
			WHERE {where_clause}
			GROUP BY sii.item_code
			{having_sql}
			ORDER BY discount_amount DESC, net_sales DESC
			""",
			params,
			as_dict=True,
		)

	if group_by == "Daily":
		return frappe.db.sql(
			f"""
			SELECT
				si.posting_date,
				COUNT(DISTINCT si.name) AS total_bills,
				COUNT(DISTINCT CASE WHEN ({mrp_sql} - sii.net_rate) > 0.005 THEN si.name END) AS discounted_bills,
				ROUND(SUM(sii.qty), 2) AS total_qty,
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
			{having_sql}
			ORDER BY si.posting_date DESC
			""",
			params,
			as_dict=True,
		)

	# Monthly
	return frappe.db.sql(
		f"""
		SELECT
			DATE_FORMAT(si.posting_date, '%%Y-%%m') AS month_key,
			DATE_FORMAT(si.posting_date, '%%b %%Y') AS month_label,
			COUNT(DISTINCT si.name) AS total_bills,
			COUNT(DISTINCT CASE WHEN ({mrp_sql} - sii.net_rate) > 0.005 THEN si.name END) AS discounted_bills,
			ROUND(SUM(sii.qty), 2) AS total_qty,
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
		{having_sql}
		ORDER BY month_key DESC
		""",
		params,
		as_dict=True,
	)


def _get_chart(group_by, data):
	if not data:
		return None

	if group_by == "Bill-wise":
		chart_rows = sorted(data, key=lambda r: flt(r.get("discount_amount")), reverse=True)[:10]
		labels = [r.get("invoice") for r in chart_rows]
	elif group_by == "Product-wise":
		chart_rows = sorted(data, key=lambda r: flt(r.get("discount_amount")), reverse=True)[:10]
		labels = [(r.get("item_name") or r.get("item_code") or "")[:24] for r in chart_rows]
	elif group_by == "Daily":
		chart_rows = sorted(data, key=lambda r: str(r.get("posting_date")))[-31:]
		labels = [str(r.get("posting_date")) for r in chart_rows]
	else:
		chart_rows = sorted(data, key=lambda r: str(r.get("month_key")))[-12:]
		labels = [r.get("month_label") for r in chart_rows]

	return {
		"data": {
			"labels": labels,
			"datasets": [
				{"name": _("MRP Value"), "values": [flt(r.get("mrp_value")) for r in chart_rows]},
				{"name": _("Discount"), "values": [flt(r.get("discount_amount")) for r in chart_rows]},
				{"name": _("Net Sales"), "values": [flt(r.get("net_sales")) for r in chart_rows]},
			],
		},
		"type": "bar",
		"colors": ["#64748b", "#d97706", "#059669"],
		"height": 260,
	}


def execute(filters=None):
	filters = filters or {}
	group_by = filters.get("group_by") or "Bill-wise"
	only_discounted = cint(filters.get("only_discounted"))

	where_clause, params = _get_base_conditions(filters)
	columns = _get_columns(group_by)
	data = _get_data(group_by, where_clause, params, only_discounted)
	summary = _get_summary(where_clause, params, only_discounted)
	chart = _get_chart(group_by, data)

	# Embed KPI payload for custom styled summary cards in JS
	payload = json.dumps({
		**summary,
		"group_by": group_by,
		"warehouse": filters.get("warehouse") or "All Warehouses",
		"from_date": params["from_date"],
		"to_date": params["to_date"],
	})
	message = f'<script type="application/json" id="selvi-pdr-kpi-data">{payload}</script>'

	report_summary = [
		{"value": summary["total_mrp"], "label": _("Total MRP Value"), "datatype": "Currency", "indicator": "Blue"},
		{"value": summary["total_discount"], "label": _("Total Discount ({0}%)").format(summary["avg_disc_pct"]), "datatype": "Currency", "indicator": "Orange"},
		{"value": summary["total_net_sales"], "label": _("Net Pharmacy Sales"), "datatype": "Currency", "indicator": "Green"},
		{"value": summary["discounted_bills"], "label": _("Discounted Bills (of {0})").format(summary["total_bills"]), "datatype": "Int", "indicator": "Purple"},
	]

	return columns, data, message, chart, report_summary
