(function () {
    const DT = "Patient Appointment";
    const FIXED_FIELDS = [{"fieldname": "patient_name", "label": "Patient Name"}, {"fieldname": "patient_age", "label": "Patient Age"}, {"fieldname": "patient_sex", "label": "Gender"}, {"fieldname": "custom_address", "label": "Address"}, {"fieldname": "appointment_date", "label": "Date"}, {"fieldname": "department", "label": "Department"}, {"fieldname": "practitioner_name", "label": "Practitioner Name"}, {"fieldname": "status", "label": "Status"}, {"fieldname": "custom_consultation_day", "label": "Consultation Day"}];
    const FIXED_FIELDS_STR = JSON.stringify(FIXED_FIELDS);

    function enforceVisitEntryColumns() {
        try {
            if (!frappe.user_settings) frappe.user_settings = {};
            if (!frappe.user_settings[DT]) frappe.user_settings[DT] = {};
            if (!frappe.user_settings[DT].List) frappe.user_settings[DT].List = {};

            if (frappe.user_settings[DT].List.fields !== FIXED_FIELDS_STR) {
                frappe.user_settings[DT].List.fields = FIXED_FIELDS_STR;
                if (frappe.model && frappe.model.user_settings && frappe.model.user_settings.save) {
                    frappe.model.user_settings.save(DT, "List", frappe.user_settings[DT].List);
                }
            }
        } catch (e) {
            console.warn("Unable to enforce Patient Appointment list columns:", e);
        }
    }

    const proto = frappe.views && frappe.views.ListView && frappe.views.ListView.prototype;
    if (proto && !proto.__visitEntryColumnsPatched) {
        proto.__visitEntryColumnsPatched = true;
        const origSetupColumns = proto.setup_columns;
        if (typeof origSetupColumns === "function") {
            proto.setup_columns = function () {
                if (this.doctype === DT) {
                
        const origToggleResultArea = proto.toggle_result_area;
        if (typeof origToggleResultArea === "function" && !proto.__toggleResultAreaGuarded) {
            proto.__toggleResultAreaGuarded = true;
            proto.toggle_result_area = function () {
                if (!this.$result || !this.$paging_area || !this.$no_result) return;
                return origToggleResultArea.apply(this, arguments);
            };
        }

    enforceVisitEntryColumns();
                    if (this.list_view_settings) {
                        this.list_view_settings.fields = FIXED_FIELDS_STR;
                    }
                }
                return origSetupColumns.apply(this, arguments);
            };
        }
    }

    enforceVisitEntryColumns();
})();
