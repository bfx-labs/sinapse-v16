import frappe
from frappe.utils import cint


def delete_read_notification_log(doc, method=None):
    if cint(doc.get("read")) == 1 and doc.name and frappe.db.exists("Notification Log", doc.name):
        frappe.delete_doc("Notification Log", doc.name, ignore_permissions=True, force=True)

@frappe.whitelist()
def clear_my_notifications(only_read=0):
    filters = {'for_user': frappe.session.user}
    if cint(only_read) == 1:
        filters['read'] = 1
    names = frappe.get_all('Notification Log', filters=filters, pluck='name')
    for name in names:
        frappe.delete_doc('Notification Log', name, ignore_permissions=True, force=True)
    return {'deleted': len(names)}
