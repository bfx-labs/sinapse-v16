import json
import frappe
from frappe.utils import flt, add_days, today


def execute(filters=None):
    filters = filters or {}
    from_date = filters.get("from_date") or add_days(today(), -30)
    to_date = filters.get("to_date") or today()
    warehouse = filters.get("warehouse")

    sii_wh_cond = "AND sii.warehouse = %(warehouse)s" if warehouse else ""
    bin_wh_cond = "AND b.warehouse = %(warehouse)s" if warehouse else ""

    rows = frappe.db.sql(f"""
        SELECT
            sii.item_code,
            MAX(sii.item_name) AS item_name,
            IFNULL(MAX(i.item_group), 'Uncategorized') AS item_group,
            ROUND(SUM(IFNULL(sii.stock_qty, sii.qty)), 2) AS sold_qty,
            ROUND(SUM(IFNULL(sii.base_net_amount, sii.amount)), 2) AS sales_amount,
            COUNT(DISTINCT si.name) AS bill_count,
            IFNULL((
                SELECT SUM(b.actual_qty)
                FROM `tabBin` b
                WHERE b.item_code = sii.item_code
                  {bin_wh_cond}
            ), 0) AS stock_left
        FROM `tabSales Invoice Item` sii
        INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
        INNER JOIN `tabItem` i ON i.name = sii.item_code
        WHERE si.docstatus = 1
          AND si.is_return = 0
          AND si.posting_date BETWEEN %(from_date)s AND %(to_date)s
          AND i.is_stock_item = 1
          AND i.disabled = 0
          AND sii.item_code != 'Previous Due'
          {sii_wh_cond}
        GROUP BY sii.item_code
    """, {"from_date": from_date, "to_date": to_date, "warehouse": warehouse}, as_dict=True)

    # 1. Top 10 by Sold Qty (main table + chart 1)
    top_qty = sorted(rows, key=lambda x: flt(x.sold_qty), reverse=True)[:10]
    for idx, r in enumerate(top_qty, 1):
        r["rank_no"] = idx

    # 2. By Item Group (chart 2)
    grp_map = {}
    for r in rows:
        g = grp_map.setdefault(r.item_group, {"sold": 0.0, "stock": 0.0})
        g["sold"] = round(g["sold"] + flt(r.sold_qty), 2)
        g["stock"] = round(g["stock"] + flt(r.stock_left), 2)
    top_groups = sorted(grp_map.items(), key=lambda kv: kv[1]["sold"], reverse=True)[:10]

    # 3. Top 10 by Sales Revenue (chart 3)
    top_rev = sorted(rows, key=lambda x: flt(x.sales_amount), reverse=True)[:10]

    # 4. Top 10 Most Prescribed by Bills (chart 4)
    top_bills = sorted(rows, key=lambda x: (int(x.bill_count or 0), flt(x.sold_qty)), reverse=True)[:10]

    total_sold = round(sum(flt(r.sold_qty) for r in rows), 2)
    total_rev = round(sum(flt(r.sales_amount) for r in rows), 2)
    total_bills = frappe.db.count("Sales Invoice", {
        "docstatus": 1,
        "is_return": 0,
        "posting_date": ["between", [from_date, to_date]],
    })
    top_grp_name = top_groups[0][0] if top_groups else "-"

    report_summary = [
        {"value": total_sold, "label": "Total Sold Qty (Stock Items)", "datatype": "Float", "indicator": "Blue"},
        {"value": total_rev, "label": "Total Sales Value", "datatype": "Currency", "indicator": "Green"},
        {"value": total_bills, "label": "Pharmacy Invoices", "datatype": "Int", "indicator": "Purple"},
        {"value": top_grp_name, "label": "Top Moving Category", "datatype": "Data", "indicator": "Orange"},
    ]

    chart_payload = json.dumps({
        "qty_vs_stock": {
            "labels": [r.item_name or r.item_code for r in top_qty],
            "sold": [flt(r.sold_qty) for r in top_qty],
            "stock": [flt(r.stock_left) for r in top_qty],
        },
        "by_group": {
            "labels": [g[0] for g in top_groups],
            "sold": [g[1]["sold"] for g in top_groups],
            "stock": [g[1]["stock"] for g in top_groups],
        },
        "by_revenue": {
            "labels": [r.item_name or r.item_code for r in top_rev],
            "values": [flt(r.sales_amount) for r in top_rev],
        },
        "by_bills": {
            "labels": [r.item_name or r.item_code for r in top_bills],
            "values": [int(r.bill_count or 0) for r in top_bills],
        },
    })

    payload_html = f'<script type="application/json" id="fmpi-bottom-dashboard-data">{chart_payload}</script>'

    cols = [
        {"label": "Rank", "fieldname": "rank_no", "fieldtype": "Int", "width": 65},
        {"label": "Medicine / Item Name", "fieldname": "item_name", "fieldtype": "Data", "width": 230},
        {"label": "Item Code", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 155},
        {"label": "Item Group", "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 135},
        {"label": "Sold Qty", "fieldname": "sold_qty", "fieldtype": "Float", "width": 110},
        {"label": "Stock Left", "fieldname": "stock_left", "fieldtype": "Float", "width": 110},
        {"label": "Bills", "fieldname": "bill_count", "fieldtype": "Int", "width": 80},
        {"label": "Sales Amount", "fieldname": "sales_amount", "fieldtype": "Currency", "width": 140},
    ]

    return cols, top_qty, payload_html, None, report_summary


# --- SELVI GROUP CHARTS API ---
@frappe.whitelist()
def get_top5_by_item_group(from_date=None, to_date=None, warehouse=None):
    from_date = from_date or add_days(today(), -30)
    to_date = to_date or today()
    sii_wh_cond = "AND sii.warehouse = %(warehouse)s" if warehouse else ""

    rows = frappe.db.sql(
        f"""
        SELECT
            IFNULL(NULLIF(sii.item_group, ''), IFNULL(it.item_group, 'Uncategorized')) AS item_group,
            sii.item_code,
            MAX(COALESCE(NULLIF(sii.item_name, ''), it.item_name, sii.item_code)) AS item_name,
            IFNULL(NULLIF(sii.batch_no, ''), 'No Batch') AS batch_no,
            SUM(IFNULL(sii.stock_qty, sii.qty)) AS sold_qty
        FROM `tabSales Invoice Item` sii
        INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
        LEFT JOIN `tabItem` it ON it.name = sii.item_code
        WHERE si.docstatus = 1
            AND IFNULL(si.is_return, 0) = 0
            AND IFNULL(it.is_stock_item, 0) = 1
            AND si.posting_date BETWEEN %(from_date)s AND %(to_date)s
            {sii_wh_cond}
        GROUP BY item_group, sii.item_code, batch_no
        ORDER BY item_group, sold_qty DESC
        """,
        {"from_date": from_date, "to_date": to_date, "warehouse": warehouse},
        as_dict=True,
    )

    grouped = {}
    for r in rows:
        grp = str(r.get("item_group") or "Uncategorized")
        if grp not in grouped:
            grouped[grp] = []
        if len(grouped[grp]) < 5:
            item_label = str(r.get("item_name") or r.get("item_code") or "")
            batch = str(r.get("batch_no") or "No Batch")
            label = f"{item_label} ({batch})" if batch != "No Batch" else item_label
            grouped[grp].append({
                "label": label,
                "value": float(r.get("sold_qty") or 0),
            })
    return grouped
