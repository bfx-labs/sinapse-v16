import frappe

NON_SALES_ITEM_GROUPS = {"Hospital Consumables", "Medical Equipment"}
COMPANY = "Selvi Hospital"
DEFAULT_HOSPITAL_WH = "Hospital Store - SH"


def enforce_hospital_item_defaults(doc, method=None):
    """Disable Allow Sales for both groups; set default warehouse for Hospital Consumables stock items."""
    if doc.item_group not in NON_SALES_ITEM_GROUPS:
        return

    doc.is_sales_item = 0

    if doc.item_group == "Hospital Consumables" and doc.is_stock_item and frappe.db.exists("Warehouse", DEFAULT_HOSPITAL_WH):
        has_company_default = any(row.company == COMPANY for row in (doc.item_defaults or []))
        if not has_company_default:
            doc.append("item_defaults", {
                "company": COMPANY,
                "default_warehouse": DEFAULT_HOSPITAL_WH,
            })
        else:
            for row in doc.item_defaults:
                if row.company == COMPANY and not row.default_warehouse:
                    row.default_warehouse = DEFAULT_HOSPITAL_WH
