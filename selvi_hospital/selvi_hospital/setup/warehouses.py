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
    ensure_daily_operations_workspace()

def ensure_daily_operations_workspace():
    import json, os, frappe
    if not frappe.db.exists("Workspace", "Daily Operations"):
        fixture_path = frappe.get_app_path("selvi_hospital", "fixtures", "workspace.json")
        if os.path.exists(fixture_path):
            with open(fixture_path) as f:
                for row in json.load(f):
                    if row.get("name") == "Daily Operations":
                        row.pop("modified", None)
                        row.pop("creation", None)
                        doc = frappe.get_doc(row)
                        doc.flags.ignore_permissions = True
                        doc.insert(ignore_if_duplicate=True)
                        print("[setup] Restored Workspace: Daily Operations")
                        break
    if frappe.db.exists("Workspace", "Daily Operations"):
        frappe.db.set_value("Workspace", "Daily Operations", {
            "public": 1,
            "is_hidden": 0,
            "for_user": "",
            "parent_page": "Healthcare",
            "app": "Healthcare",
            "type": "Workspace",
            "link_type": None,
            "restrict_to_domain": "",
        })
        if frappe.db.exists("Workspace Sidebar", "Healthcare"):
            sb = frappe.get_doc("Workspace Sidebar", "Healthcare")
            exists = any(it.link_to == "Daily Operations" or it.label == "Daily Operations" for it in sb.items)
            if not exists:
                sb.append("items", {
                    "label": "Daily Operations",
                    "type": "Link",
                    "link_type": "Workspace",
                    "link_to": "Daily Operations",
                })
                sb.save(ignore_permissions=True)
                print("[setup] Restored Daily Operations in Healthcare sidebar.")
        frappe.db.commit()
