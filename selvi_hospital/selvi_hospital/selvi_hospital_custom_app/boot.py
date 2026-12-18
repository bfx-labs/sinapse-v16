import frappe

ALLOWED_ROLES = {
    "System Manager",
    "Accounts Manager",
    "Accounts User",
    "Stock Manager",
}

RESTRICTED_KEYS = {
    "stock",
    "accounts",
    "account",
    "accounting",
    "invoicing",
    "financial",
    "financial reports",
}


def extend_bootinfo(bootinfo):
    user = frappe.session.user
    if not user or user in ("Administrator", "Guest"):
        return

    user_roles = set(frappe.get_roles(user))
    if user_roles.intersection(ALLOWED_ROLES):
        return

    # 1. Strip restricted Workspace Sidebars (fixes hard-refresh jumping to Stock/Invoicing)
    sidebar_items = bootinfo.get("workspace_sidebar_item")
    if isinstance(sidebar_items, dict):
        for key in list(sidebar_items.keys()):
            if str(key).strip().lower() in RESTRICTED_KEYS:
                sidebar_items.pop(key, None)

    # 2. Strip restricted Module-wise Workspaces
    mod_ws = bootinfo.get("module_wise_workspaces")
    if isinstance(mod_ws, dict):
        for key in list(mod_ws.keys()):
            if str(key).strip().lower() in RESTRICTED_KEYS:
                mod_ws.pop(key, None)

    # 3. Strip restricted Desktop Icons
    desktop_icons = bootinfo.get("desktop_icons")
    if isinstance(desktop_icons, list):
        filtered_icons = []
        for icon in desktop_icons:
            label = str(icon.get("label") or "").strip().lower()
            name = str(icon.get("name") or "").strip().lower()
            if label not in RESTRICTED_KEYS and name not in RESTRICTED_KEYS:
                filtered_icons.append(icon)
        bootinfo["desktop_icons"] = filtered_icons

    # 4. Strip restricted Workspace pages
    workspaces = bootinfo.get("workspaces")
    if isinstance(workspaces, dict) and isinstance(workspaces.get("pages"), list):
        filtered_pages = []
        for page in workspaces["pages"]:
            title = str(page.get("title") or "").strip().lower()
            name = str(page.get("name") or "").strip().lower()
            if title not in RESTRICTED_KEYS and name not in RESTRICTED_KEYS:
                filtered_pages.append(page)
        workspaces["pages"] = filtered_pages
