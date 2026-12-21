import frappe


def publish_global_list_update(doc, method=None):
    if getattr(frappe.flags, "in_import", False) or getattr(frappe.flags, "in_migrate", False):
        return
    if not doc or not getattr(doc, "doctype", None):
        return
    if doc.doctype in (
        "Activity Log",
        "Access Log",
        "Error Log",
        "Route History",
        "Version",
        "Comment",
        "Communication",
        "Scheduled Job Log",
    ):
        return
    try:
        frappe.publish_realtime(
            "list_update",
            {"doctype": doc.doctype, "name": doc.name},
            after_commit=True,
        )
    except Exception:
        pass
