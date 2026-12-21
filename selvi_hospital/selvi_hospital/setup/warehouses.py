import frappe


def ensure_emergency_drug_warehouse():
    """Idempotently create the 'Emergency Drug' warehouse for Selvi Hospital."""
    company = "Selvi Hospital"
    if not frappe.db.exists("Company", company):
        return

    abbr = frappe.db.get_value("Company", company, "abbr")
    wh_name = f"Emergency Drug - {abbr}"

    if frappe.db.exists("Warehouse", wh_name):
        print(f"[setup] Warehouse already exists: {wh_name}")
        return

    parent_wh = frappe.db.get_value(
        "Warehouse",
        {"company": company, "is_group": 1, "parent_warehouse": ["in", ["", None]]},
        "name",
    ) or f"All Warehouses - {abbr}"

    doc = frappe.get_doc({
        "doctype": "Warehouse",
        "warehouse_name": "Emergency Drug",
        "company": company,
        "parent_warehouse": parent_wh,
        "is_group": 0,
    })
    doc.insert(ignore_permissions=True)
    print(f"[setup] Created warehouse: {doc.name}")
    frappe.db.commit()
