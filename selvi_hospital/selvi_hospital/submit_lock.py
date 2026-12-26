import frappe
from frappe import _


def prevent_edit_after_submit(doc, method=None):
    """Block editing or overwriting any submitted submittable DocType."""
    if doc.docstatus == 1 and frappe.get_meta(doc.doctype).is_submittable:
        frappe.throw(
            _("{0} {1} is already Submitted and cannot be edited or overwritten.").format(
                frappe.bold(doc.doctype), frappe.bold(doc.name)
            ),
            title=_("Locked After Submit"),
        )


def prevent_edit_after_discharge(doc, method=None):
    """Block editing or overwriting an Inpatient Record once it is Discharged."""
    if doc.is_new():
        return
    old_status = frappe.db.get_value("Inpatient Record", doc.name, "status")
    if old_status == "Discharged":
        frappe.throw(
            _("Inpatient Record {0} is already Discharged and is read-only.").format(
                frappe.bold(doc.name)
            ),
            title=_("Locked After Discharge"),
        )
