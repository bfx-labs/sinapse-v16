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
                // Medications are not auto-copied; add manually if required
                if ((d.custom_follow_up_schedule || []).length && !(frm.doc.custom_follow_up_schedule || []).length) {
                    frm.clear_table("custom_follow_up_schedule");
                    d.custom_follow_up_schedule.forEach(row => frm.add_child("custom_follow_up_schedule", row));
                    frm.refresh_field("custom_follow_up_schedule");
                }
            },
        });
    },
});

// Auto-select Dosage Form in Drug Prescription across Inpatient Record, Patient Encounter, and Discharge Summary
frappe.ui.form.on("Drug Prescription", {
    drug_code(frm, cdt, cdn) {
        selvi_auto_set_dosage_form(cdt, cdn);
    },
    medication(frm, cdt, cdn) {
        selvi_auto_set_dosage_form(cdt, cdn);
    },
});

async function selvi_auto_set_dosage_form(cdt, cdn) {
    const row = locals[cdt] && locals[cdt][cdn];
    if (!row) return;

    if (!row.drug_code && !row.medication) {
        frappe.model.set_value(cdt, cdn, "dosage_form", "");
        return;
    }

    let dosage_form = "";

    // 1. Check Medication master first if selected
    if (row.medication) {
        const med = await frappe.db.get_value("Medication", row.medication, "dosage_form");
        dosage_form = (med && med.message && med.message.dosage_form) || "";
    }

    // 2. Fallback to Item.custom_dosage_form
    if (!dosage_form && row.drug_code) {
        const item = await frappe.db.get_value("Item", row.drug_code, ["custom_dosage_form", "item_name"]);
        dosage_form = (item && item.message && item.message.custom_dosage_form) || "";

        // 3. Fallback: infer from item name keywords
        if (!dosage_form && item && item.message && item.message.item_name) {
            const nm = item.message.item_name.toLowerCase();
            const map = [
                ["tab", "Tablet"],
                ["cap", "Capsule"],
                ["syr", "Syrups"],
                ["syringe", "Syringe"],
                ["inj", "Injection"],
                ["drop", "Drops"],
                ["oint", "Oinment"],
                ["cream", "Cream"],
                ["bandage", "Bandage"],
                ["plaster", "Plaster"],
                ["ethilon", "Consumable"],
                ["vicryl", "Consumable"],
                ["suture", "Consumable"],
            ];
            for (const [key, val] of map) {
                if (nm.includes(key)) {
                    const exists = await frappe.db.exists("Dosage Form", val);
                    if (exists) {
                        dosage_form = val;
                        break;
                    }
                }
            }
        }
    }

    if (dosage_form) {
        frappe.model.set_value(cdt, cdn, "dosage_form", dosage_form);
    }
}

// Auto-populate Drug Code from Medication in Discharge Summary Medications table
frappe.ui.form.on("Drug Prescription", {
    medication(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row.medication) {
            frappe.model.set_value(cdt, cdn, "drug_code", "");
            return;
        }
        frappe.call({
            method: "frappe.client.get",
            args: { doctype: "Medication", name: row.medication },
            callback(r) {
                const med = r.message || {};
                let item_code = "";

                if (Array.isArray(med.linked_items) && med.linked_items.length && med.linked_items[0].item) {
                    item_code = med.linked_items[0].item;
                } else if (med.item) {
                    item_code = med.item;
                }

                if (item_code) {
                    frappe.model.set_value(cdt, cdn, "drug_code", item_code);
                }
            },
        });
    },
});
