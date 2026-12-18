frappe.ui.form.on("Discharge Summary", {
    onload(frm) {
        if (frm.is_new() && (frm.doc.inpatient_record || frm.doc.patient)) {
            frm.trigger("pull_ip_discharge_data");
        }
    },
    inpatient_record(frm) {
        frm.trigger("pull_ip_discharge_data");
    },
    patient(frm) {
        if (!frm.doc.inpatient_record) {
            frm.trigger("pull_ip_discharge_data");
        }
    },
    pull_ip_discharge_data(frm) {
        if (!frm.doc.inpatient_record && !frm.doc.patient) return;
        frappe.call({
            method: "selvi_hospital.ip_customizations.get_ip_discharge_data",
            args: {
                inpatient_record: frm.doc.inpatient_record,
                patient: frm.doc.patient,
            },
            callback(r) {
                const d = r.message;
                if (!d) return;
                if (d.patient_age && !frm.doc.patient_age) frm.set_value("patient_age", d.patient_age);
                if (d.gender && !frm.doc.gender) frm.set_value("gender", d.gender);
                if (d.custom_procedure_done && !frm.doc.custom_procedure_done) {
                    frm.set_value("custom_procedure_done", d.custom_procedure_done);
                }
                if (d.custom_review_summary) {
                    frm.set_value("custom_review_summary", d.custom_review_summary);
                }
                if ((d.chief_complaint || []).length && !(frm.doc.chief_complaint || []).length) {
                    frm.clear_table("chief_complaint");
                    d.chief_complaint.forEach(row => frm.add_child("chief_complaint", row));
                    frm.refresh_field("chief_complaint");
                }
                if ((d.diagnosis || []).length && !(frm.doc.diagnosis || []).length) {
                    frm.clear_table("diagnosis");
                    d.diagnosis.forEach(row => frm.add_child("diagnosis", row));
                    frm.refresh_field("diagnosis");
                }
                if ((d.drug_prescription || []).length && !(frm.doc.drug_prescription || []).length) {
                    frm.clear_table("drug_prescription");
                    d.drug_prescription.forEach(row => frm.add_child("drug_prescription", row));
                    frm.refresh_field("drug_prescription");
                }
                if ((d.custom_follow_up_schedule || []).length && !(frm.doc.custom_follow_up_schedule || []).length) {
                    frm.clear_table("custom_follow_up_schedule");
                    d.custom_follow_up_schedule.forEach(row => frm.add_child("custom_follow_up_schedule", row));
                    frm.refresh_field("custom_follow_up_schedule");
                }
            },
        });
    },
});
