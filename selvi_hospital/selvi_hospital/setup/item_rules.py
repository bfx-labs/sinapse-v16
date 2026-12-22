import frappe

NON_SALES_ITEM_GROUPS = {"Hospital Store", "Consumables", "Medical Equipment"}
COMPANY = "Selvi Hospital"
DEFAULT_CONSUMABLE_WH = "Hospital Store - SH"


def enforce_hospital_item_defaults(doc, method=None):
    """Ensure hospital store items are never marked as sales items and set default warehouse for consumables."""
    if doc.item_group not in NON_SALES_ITEM_GROUPS:
        return

    # Always disable Allow Sales for internal hospital items
    doc.is_sales_item = 0

    # Set default warehouse to Hospital Store - SH for Consumables if not already set
    if doc.item_group == "Consumables" and frappe.db.exists("Warehouse", DEFAULT_CONSUMABLE_WH):
        has_company_default = any(row.company == COMPANY for row in (doc.item_defaults or []))
        if not has_company_default:
            doc.append("item_defaults", {
                "company": COMPANY,
                "default_warehouse": DEFAULT_CONSUMABLE_WH,
            })
        else:
            for row in doc.item_defaults:
                if row.company == COMPANY and not row.default_warehouse:
                    row.default_warehouse = DEFAULT_CONSUMABLE_WH
