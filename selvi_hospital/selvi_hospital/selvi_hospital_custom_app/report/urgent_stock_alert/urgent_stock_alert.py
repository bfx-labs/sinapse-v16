import math
import frappe
from frappe.utils import flt, add_days, today


def execute(filters=None):
    filters = filters or {}
    threshold = int(filters.get("days_threshold") or 15)
    from_date = add_days(today(), -30)
    to_date = today()

    items = frappe.db.sql("""
        SELECT
            i.name AS item_code,
            i.item_name,
            IFNULL(i.item_group, 'Uncategorized') AS item_group,
            IFNULL((
                SELECT SUM(b.actual_qty)
                FROM `tabBin` b
                WHERE b.item_code = i.name
                  AND b.warehouse = 'Stores - SH'
            ), 0) AS stock_left,
            IFNULL((
                SELECT SUM(IFNULL(sii.stock_qty, sii.qty))
                FROM `tabSales Invoice Item` sii
                INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
                WHERE sii.item_code = i.name
                  AND si.docstatus = 1
                  AND si.is_return = 0
                  AND si.posting_date BETWEEN %(from_date)s AND %(to_date)s
            ), 0) AS sold_30d,
            IFNULL((
                SELECT MAX(ir.warehouse_reorder_level)
                FROM `tabItem Reorder` ir
                WHERE ir.parent = i.name
            ), 0) AS reorder_level
        FROM `tabItem` i
        WHERE i.is_stock_item = 1
          AND i.disabled = 0
          AND i.name != 'Previous Due'
    """, {"from_date": from_date, "to_date": to_date}, as_dict=True)

    urgent_rows = []
    for r in items:
        sold_30d = flt(r.sold_30d)
        stock_left = flt(r.stock_left)
        reorder_level = flt(r.reorder_level)
        vel = sold_30d / 30.0

        # Skip inactive catalog items with zero recent sales and no reorder rule
        if sold_30d <= 0 and reorder_level <= 0:
            continue

        days_left = round(stock_left / vel, 1) if vel > 0 else 0.0
        below_reorder_level = reorder_level > 0 and stock_left <= reorder_level

        if stock_left <= 0 or days_left <= threshold or below_reorder_level:
            r["daily_avg"] = round(vel, 2)
            r["days_left"] = days_left
            target_stock = max(vel * 15.0, reorder_level)
            r["reorder_qty"] = max(1, int(math.ceil(target_stock - stock_left)))

            if stock_left <= 0:
                r["stock_status"] = "Out of Stock"
            elif days_left < 7:
                r["stock_status"] = "Critical (< 7d)"
            else:
                r["stock_status"] = "Low Stock"
            urgent_rows.append(r)

    # Sort active fast-moving shortages first (highest 30d sales, lowest days left)
    urgent_rows.sort(key=lambda x: (flt(x["days_left"]), -flt(x["sold_30d"])))

    cols = [
        {"label": "Item Code", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 155},
        {"label": "Medicine / Item Name", "fieldname": "item_name", "fieldtype": "Data", "width": 230},
        {"label": "Item Group", "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 130},
        {"label": "Stock Left", "fieldname": "stock_left", "fieldtype": "Float", "width": 105},
        {"label": "Sold (30d)", "fieldname": "sold_30d", "fieldtype": "Float", "width": 105},
        {"label": "Avg / Day", "fieldname": "daily_avg", "fieldtype": "Float", "width": 95},
        {"label": "Days Left", "fieldname": "days_left", "fieldtype": "Float", "width": 95},
        {"label": "Reorder Qty", "fieldname": "reorder_qty", "fieldtype": "Int", "width": 105},
        {"label": "Status", "fieldname": "stock_status", "fieldtype": "Data", "width": 130},
    ]

    top_chart_rows = urgent_rows[:10]
    chart = {
        "data": {
            "labels": [r["item_name"] or r["item_code"] for r in top_chart_rows],
            "datasets": [
                {"name": "Days Left", "values": [flt(r["days_left"]) for r in top_chart_rows]},
                {"name": "Stock Left", "values": [flt(r["stock_left"]) for r in top_chart_rows]},
            ],
        },
        "type": "bar",
        "colors": ["#E24C4C", "#FFA00A"],
    }
    return cols, urgent_rows, None, chart
