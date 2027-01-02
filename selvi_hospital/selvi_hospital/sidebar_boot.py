import frappe


ALLOWED_REPORTS_FOR_STAFF = {
    "daily lab source report",
    "discharge report",
    "inpatient medication orders",
    "inpatient report",
    "item price stock",
    "lab test report",
    "monthly lab source report",
    "near expiry medicines",
    "patient  registration",
    "patient registration",
    "patient follow-up",
    "patient visit entry",
    "pharmacy patient discount report",
    "pharmacy sales report",
}

EXPLICITLY_HIDDEN_REPORTS = {
    "emergency triage queue",
    "patient appointment analytics",
    "planned vs actual therapy session",
    "bill-wise gst slab report",
    "consolidated sales summary",
    "doctor wise service breakup report",
    "expiry and stock adjustment report",
    "gst sales summary",
    "incorrect serial and batch bundle",
    "medication item wise sales",
    "monthly gst report",
    "monthly sales report",
    "negative batch report",
    "pharmacy purchase report",
    "radiology test report",
    "sales seperation report",
    "serial and batch summary",
    "serial no and batch traceability",
    "service item details report",
    "supplier due summary",
    "yearly gst report",
    "vat audit report",
}

RESTRICTED_STAFF_ROLES = {"Nursing Staff", "Nursing Staff Test", "pharmacist", "Doctor"}
PRIVILEGED_REPORT_ROLES = {"System Manager", "Report Manager", "Administrator"}


def _is_restricted_staff(user=None):
    user = user or frappe.session.user
    if not user or user in ("Administrator", "Guest"):
        return False
    roles = set(frappe.get_roles(user))
    if roles & PRIVILEGED_REPORT_ROLES:
        return False
    return bool(roles & RESTRICTED_STAFF_ROLES)


def has_report_permission(doc, ptype="read", user=None):
    if _is_restricted_staff(user):
        return False
    return None


def get_report_query_conditions(user=None):
    if _is_restricted_staff(user):
        return "1=0"
    return None


def _is_blocked_entry(name_or_label, allowed_sidebars):
    val = str(name_or_label or "").strip().lower()
    if not val:
        return True
    if "dashboard" in val or val == "reports":
        return True
    return val not in allowed_sidebars


def _is_blocked_report(report_name):
    norm = " ".join(str(report_name or "").strip().lower().split())
    if not norm or "dashboard" in norm:
        return True
    if norm in EXPLICITLY_HIDDEN_REPORTS:
        return True
    return norm not in ALLOWED_REPORTS_FOR_STAFF


def _reorder_home_then_healthcare(items):
    if not isinstance(items, list):
        return items
    home_rows = []
    hc_rows = []
    other_rows = []
    for row in items:
        if not isinstance(row, dict):
            continue
        blob = " ".join([
            str(row.get("label") or ""),
            str(row.get("link_to") or ""),
            str(row.get("route") or ""),
            str(row.get("name") or ""),
        ]).strip().lower()
        if blob == "home" or blob.startswith("home "):
            home_rows.append(row)
        elif "healthcare" in blob:
            hc_rows.append(row)
        else:
            other_rows.append(row)
    return home_rows + hc_rows + other_rows


def filter_staff_sidebars(bootinfo):
    user = frappe.session.user
    if not user or user == "Administrator":
        return

    roles = set(frappe.get_roles(user))
    if roles & {"System Manager", "Super Admin"}:
        return

    if not (roles & {"Nursing Staff", "pharmacist", "Doctor", "Nursing Staff Test"}):
        return

    allowed_sidebars = {
        "healthcare",
        "outpatient",
        "inpatient",
        "pharmacy",
        "daily operations",
        "lab",
        "diagnostics",
        "nurse",
        "reception",
        "practitioner",
        "doctor",
        "emergency",
        "insurance",
        "rehabilitation",
        "selvi hospital custom app",
        "my workspaces",
        "accounts",
        "accounting",
        "erpnext settings",
    }

    # Dynamically allow any Healthcare / custom app workspace already permitted by Frappe roles
    ws_pages = (bootinfo.get("workspaces") or {}).get("pages") or []
    for page in ws_pages:
        if not isinstance(page, dict):
            continue
        mod = str(page.get("module") or "").strip().lower()
        if mod in ("healthcare", "selvi hospital custom app"):
            for key in ("name", "title", "label"):
                val = str(page.get(key) or "").strip().lower()
                if val:
                    allowed_sidebars.add(val)

    # 1. Workspace sidebars & dashboard links inside allowed sidebars
    sb_map = bootinfo.get("workspace_sidebar_item")
    if isinstance(sb_map, dict):
        for sb_name in list(sb_map.keys()):
            if _is_blocked_entry(sb_name, allowed_sidebars):
                sb_map.pop(sb_name, None)
                continue

            sb_data = sb_map[sb_name]
            if isinstance(sb_data, dict):
                if not sb_data.get("app"):
                    sb_data["app"] = "healthcare"
                items = sb_data.get("items")
                if isinstance(items, list):
                    clean_items = []
                    for row in items:
                        if not isinstance(row, dict):
                            continue
                        label = str(row.get("label") or "").lower()
                        link_to = str(row.get("link_to") or "").lower()
                        link_type = str(row.get("link_type") or "").lower()
                        route = str(row.get("route") or "").lower()
                        if (
                            "dashboard" in label
                            or "dashboard" in link_to
                            or "dashboard" in route
                            or link_type == "dashboard"
                        ):
                            continue
                        clean_items.append(row)
                    if str(sb_name).strip().lower() in ("outpatient", "inpatient"):
                        clean_items = _reorder_home_then_healthcare(clean_items)
                    sb_data["items"] = clean_items

    # 2. Module-wise workspaces
    mod_ws = bootinfo.get("module_wise_workspaces")
    if isinstance(mod_ws, dict):
        for key in list(mod_ws.keys()):
            if _is_blocked_entry(key, allowed_sidebars):
                mod_ws.pop(key, None)

    # 3. Desktop icons
    desktop_icons = bootinfo.get("desktop_icons")
    if isinstance(desktop_icons, list):
        filtered_icons = []
        for icon in desktop_icons:
            if not isinstance(icon, dict):
                continue
            label = icon.get("label")
            name = icon.get("name")
            icon_type = str(icon.get("type") or "").lower()
            if icon_type == "dashboard":
                continue
            if not _is_blocked_entry(label, allowed_sidebars) or not _is_blocked_entry(name, allowed_sidebars):
                filtered_icons.append(icon)
        bootinfo["desktop_icons"] = filtered_icons

    # 4. Workspace pages
    workspaces = bootinfo.get("workspaces")
    if isinstance(workspaces, dict) and isinstance(workspaces.get("pages"), list):
        filtered_pages = []
        for page in workspaces["pages"]:
            if not isinstance(page, dict):
                continue
            title = page.get("title")
            name = page.get("name")
            if not _is_blocked_entry(title, allowed_sidebars) or not _is_blocked_entry(name, allowed_sidebars):
                filtered_pages.append(page)
        workspaces["pages"] = filtered_pages

    # 5. Hide all dashboards from bootinfo
    if isinstance(bootinfo.get("dashboards"), list):
        bootinfo["dashboards"] = []

    # 6. Keep only allowlisted reports & hide all others
    allowed_reports = bootinfo.get("allowed_reports")
    if isinstance(allowed_reports, dict):
        for rpt_name in list(allowed_reports.keys()):
            if _is_blocked_report(rpt_name):
                allowed_reports.pop(rpt_name, None)

    # 7. Remap ERPNext modules to "healthcare"
    module_app = bootinfo.get("module_app")
    if isinstance(module_app, dict):
        for mod in ("stock", "accounts", "buying", "selling", "assets"):
            if mod in module_app:
                module_app[mod] = "healthcare"
