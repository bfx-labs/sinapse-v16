frappe.ui.form.on("Inpatient Record", {
    refresh(frm) {
        if (!frm.is_new() && frm.doc.status === "Discharged") {
            frm.disable_form();
            frm.disable_save();
        }
    }
});
