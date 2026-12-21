function selvi_can_delete_visit_entry() {
	return (
		frappe.session.user === "Administrator" ||
		frappe.user.has_role("Administrator") ||
		frappe.user.has_role("Super Admin")
	);
}

// Form button on Patient Appointment (Patient Visit Entry)
frappe.ui.form.on("Patient Appointment", {
	refresh(frm) {
		if (frm.is_new() || !selvi_can_delete_visit_entry()) return;
		frm.add_custom_button(__("Delete Visit Entry"), () => {
			frappe.confirm(
				__("Delete Patient Visit Entry <b>{0}</b> and any linked Fee Validity?", [frm.doc.name]),
				() => {
					frappe.call({
						method: "selvi_hospital.patient_appointment_delete.delete_visit_entry",
						args: { names: [frm.doc.name] },
						freeze: true,
						freeze_message: __("Deleting Visit Entry & Fee Validity..."),
						callback(r) {
							if (r.message) {
								const fv = (r.message.deleted_fee_validity || []).join(", ");
								frappe.show_alert({
									message: __("Deleted {0}{1}", [
										frm.doc.name,
										fv ? ` (Fee Validity: ${fv})` : "",
									]),
									indicator: "green",
								});
								frappe.set_route("List", "Patient Appointment");
							}
						},
					});
				}
			);
		}).addClass("btn-danger");
	},
});

// List View Action button on Patient Appointment (Patient Visit Entry)
frappe.listview_settings["Patient Appointment"] = frappe.listview_settings["Patient Appointment"] || {};
const _orig_onload = frappe.listview_settings["Patient Appointment"].onload;
frappe.listview_settings["Patient Appointment"].onload = function (listview) {
	if (_orig_onload) _orig_onload(listview);
	if (!selvi_can_delete_visit_entry()) return;

	listview.page.add_action_item(__("Delete Visit Entry"), () => {
		const checked = listview.get_checked_items();
		if (!checked.length) {
			frappe.msgprint(__("Please select at least one Patient Visit Entry."));
			return;
		}
		const names = checked.map((d) => d.name);
		frappe.confirm(
			__("Delete <b>{0}</b> selected Visit Entry record(s) and their linked Fee Validity?", [names.length]),
			() => {
				frappe.call({
					method: "selvi_hospital.patient_appointment_delete.delete_visit_entry",
					args: { names },
					freeze: true,
					freeze_message: __("Deleting Visit Entry & Fee Validity..."),
					callback(r) {
						if (r.message) {
							const d = (r.message.deleted || []).length;
							const f = (r.message.deleted_fee_validity || []).length;
							frappe.show_alert({
								message: __("Deleted {0} Visit Entry(s) and {1} Fee Validity record(s).", [d, f]),
								indicator: "green",
							});
							listview.refresh();
						}
					},
				});
			}
		);
	});
};
