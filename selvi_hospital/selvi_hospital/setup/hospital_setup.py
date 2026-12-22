import frappe

COMPANY = "Selvi Hospital"
ABBR = "SH"


def setup_hospital_infrastructure():
    create_hospital_store_warehouse()
    create_asset_location()
    create_medical_equipment_asset_category()
    create_hospital_item_groups()
    create_operating_expense_accounts()
    ensure_opening_balance_in_reports_sidebar()
    frappe.db.commit()


def create_hospital_store_warehouse():
    wh_name = f"Hospital Store - {ABBR}"
    parent_wh = f"All Warehouses - {ABBR}"
    if frappe.db.exists("Warehouse", wh_name):
        print(f"[setup] Warehouse already exists: {wh_name}")
        return
    if not frappe.db.exists("Warehouse", parent_wh):
        print(f"[setup] Parent warehouse not found: {parent_wh}")
        return

    frappe.get_doc({
        "doctype": "Warehouse",
        "warehouse_name": "Hospital Store",
        "parent_warehouse": parent_wh,
        "company": COMPANY,
        "is_group": 0,
    }).insert(ignore_permissions=True)
    print(f"[setup] Created warehouse: {wh_name}")


def create_asset_location():
    if frappe.db.exists("Location", "Hospital Store"):
        print("[setup] Asset Location already exists: Hospital Store")
        return

    frappe.get_doc({
        "doctype": "Location",
        "location_name": "Hospital Store",
    }).insert(ignore_permissions=True)
    print("[setup] Created Asset Location: Hospital Store")


def create_medical_equipment_asset_category():
    cat_name = "Medical Equipment"
    if frappe.db.exists("Asset Category", cat_name):
        print(f"[setup] Asset Category already exists: {cat_name}")
        return

    fixed_asset_acct = frappe.db.get_value(
        "Account", {"company": COMPANY, "account_type": "Fixed Asset", "is_group": 0}, "name"
    )
    accum_dep_acct = frappe.db.get_value(
        "Account", {"company": COMPANY, "account_type": "Accumulated Depreciation", "is_group": 0}, "name"
    )
    dep_exp_acct = frappe.db.get_value(
        "Account", {"company": COMPANY, "account_type": "Depreciation", "is_group": 0}, "name"
    )

    if not (fixed_asset_acct and accum_dep_acct and dep_exp_acct):
        print("[setup] Missing one or more Asset/Depreciation accounts; skipping Asset Category.")
        return

    frappe.get_doc({
        "doctype": "Asset Category",
        "asset_category_name": cat_name,
        "accounts": [{
            "company_name": COMPANY,
            "fixed_asset_account": fixed_asset_acct,
            "accumulated_depreciation_account": accum_dep_acct,
            "depreciation_expense_account": dep_exp_acct,
        }],
    }).insert(ignore_permissions=True)
    print(f"[setup] Created Asset Category: {cat_name}")


def create_hospital_item_groups():
    groups = [
        {"item_group_name": "Hospital Store", "parent_item_group": "All Item Groups", "is_group": 1},
        {"item_group_name": "Hospital Consumables", "parent_item_group": "Hospital Store", "is_group": 0},
        {"item_group_name": "Medical Equipment", "parent_item_group": "Hospital Store", "is_group": 0},
    ]
    for g in groups:
        name = g["item_group_name"]
        if frappe.db.exists("Item Group", name):
            print(f"[setup] Item Group already exists: {name}")
            continue
        if not frappe.db.exists("Item Group", g["parent_item_group"]):
            print(f"[setup] Parent Item Group not found: {g['parent_item_group']}")
            continue

        frappe.get_doc({
            "doctype": "Item Group",
            "item_group_name": name,
            "parent_item_group": g["parent_item_group"],
            "is_group": g["is_group"],
        }).insert(ignore_permissions=True)
        print(f"[setup] Created Item Group: {name}")

def create_operating_expense_accounts():
    parent_acct = f"Indirect Expenses - {ABBR}"
    if not frappe.db.exists("Account", parent_acct):
        print(f"[setup] Parent account not found: {parent_acct}")
        return

    expense_heads = [
        "Electricity & Utilities",
        "Housekeeping & Maintenance",
        "Staff Salaries",
        "Equipment AMC & Repairs",
        "Hospital Rent",
    ]

    for head in expense_heads:
        acct_name = f"{head} - {ABBR}"
        if frappe.db.exists("Account", acct_name):
            print(f"[setup] Account already exists: {acct_name}")
            continue
        frappe.get_doc({
            "doctype": "Account",
            "account_name": head,
            "parent_account": parent_acct,
            "company": COMPANY,
            "root_type": "Expense",
            "report_type": "Profit and Loss",
            "account_type": "Expense Account",
            "is_group": 0,
        }).insert(ignore_permissions=True)
        print(f"[setup] Created Expense Account: {acct_name}")


def ensure_opening_balance_in_reports_sidebar():
    if not frappe.db.exists("DocType", "Opening Balance"):
        print("[setup] Opening Balance DocType not found; skipping sidebar link.")
        return
    if not frappe.db.exists("Workspace Sidebar", "Reports"):
        print("[setup] Reports Workspace Sidebar not found; skipping sidebar link.")
        return

    doc = frappe.get_doc("Workspace Sidebar", "Reports")
    if any(row.link_to == "Opening Balance" for row in doc.items):
        print("[setup] Opening Balance already in Reports sidebar.")
        return

    doc.append("items", {
        "label": "Opening Balance",
        "type": "Link",
        "link_type": "DocType",
        "link_to": "Opening Balance",
    })
    doc.save(ignore_permissions=True)
    print("[setup] Added Opening Balance to Reports sidebar.")
