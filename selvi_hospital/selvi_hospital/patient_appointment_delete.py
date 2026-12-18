import json
import frappe
from frappe import _


def _get_linked_fee_validities(appointment_name):
	"""Find Fee Validity docs linked to a Patient Appointment via child table or link fields."""
	fv_names = set()

	# 1. Check Fee Validity Reference child table (standard Marley Healthcare link)
	if frappe.db.exists("DocType", "Fee Validity Reference"):
		refs = frappe.get_all(
			"Fee Validity Reference",
			filters={"appointment": appointment_name},
			pluck="parent",
		)
		fv_names.update(refs)

	# 2. Check any direct Link fields to Patient Appointment on Fee Validity
	meta = frappe.get_meta("Fee Validity")
	for f in meta.fields:
		if f.fieldtype == "Link" and f.options == "Patient Appointment":
			rows = frappe.get_all(
				"Fee Validity",
				filters={f.fieldname: appointment_name},
				pluck="name",
			)
			fv_names.update(rows)

	return list(fv_names)


ALLOWED_ROLES = {"Administrator", "Super Admin"}


def _check_delete_permission():
	user_roles = set(frappe.get_roles(frappe.session.user))
	if frappe.session.user != "Administrator" and not (user_roles & ALLOWED_ROLES):
		frappe.throw(_("Only Administrator or Super Admin can delete Visit Entries."), frappe.PermissionError)


@frappe.whitelist()
def delete_visit_entry(names):
	"""Delete one or more Patient Appointment (Visit Entry) records along with linked Fee Validity."""
	_check_delete_permission()
	if isinstance(names, str):
		try:
			names = json.loads(names)
		except Exception:
			names = [names]

	if not names:
		frappe.throw(_("No Patient Visit Entry selected."))

	deleted = []
	deleted_fv = []

	for name in names:
		if not frappe.db.exists("Patient Appointment", name):
			continue

		# Cancel & delete linked Fee Validity records first
		for fv_name in _get_linked_fee_validities(name):
			if not frappe.db.exists("Fee Validity", fv_name):
				continue
			fv_doc = frappe.get_doc("Fee Validity", fv_name)
			if fv_doc.docstatus == 1:
				fv_doc.flags.ignore_permissions = True
				fv_doc.cancel()
			frappe.delete_doc("Fee Validity", fv_name, force=1, ignore_permissions=True)
			deleted_fv.append(fv_name)

		# Now delete the Patient Appointment
		doc = frappe.get_doc("Patient Appointment", name)
		if doc.docstatus == 1:
			doc.flags.ignore_permissions = True
			doc.cancel()
		frappe.delete_doc("Patient Appointment", name, force=1, ignore_permissions=True)
		deleted.append(name)

	frappe.db.commit()
	return {"deleted": deleted, "deleted_fee_validity": deleted_fv}
