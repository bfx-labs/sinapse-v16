frappe.ui.form.on("Patient Encounter", {
    refresh(frm) {
        if (frm.doc.docstatus === 0 && !frm.is_new()) {
            frm.add_custom_button(__("Create Vital Signs"), function () {
                if (!frm.doc.patient) {
                    frappe.msgprint(__("Please select a Patient first."));
                    return;
                }

                frappe.new_doc("Vital Signs", {
                    patient: frm.doc.patient,
                    encounter: frm.doc.name
                });
            }, __("Actions"));
        }
    }
});






// Display existing Vital Signs fields inside Patient Encounter
frappe.ui.form.on("Patient Encounter", {
    refresh(frm) {
        const field = frm.fields_dict.custom_vital_signs_view;
        if (!field) return;

        const wrapper = field.$wrapper.empty();

        // Add button directly inside the Vital Signs tab
        const btnBar = $('<div class="mb-3"></div>').appendTo(wrapper);
        $('<button class="btn btn-sm btn-primary">+ Add Vital Signs</button>')
            .appendTo(btnBar)
            .on("click", function () {
                if (!frm.doc.patient) {
                    frappe.msgprint(__("Please select a Patient first."));
                    return;
                }
                frappe.new_doc("Vital Signs", {
                    patient: frm.doc.patient,
                    encounter: frm.doc.name,
                    appointment: frm.doc.appointment || undefined
                });
            });

        if (!frm.doc.appointment) {
            $('<div class="text-muted">No Patient Appointment linked.</div>').appendTo(wrapper);
            return;
        }

        const load = async () => {
            let records = [];

            if (frm.doc.name && !frm.is_new()) {
                let result = await frappe.call({
                    method: "frappe.client.get_list",
                    args: {
                        doctype: "Vital Signs",
                        filters: { encounter: frm.doc.name },
                        fields: ["name"],
                        limit_page_length: 1
                    }
                });
                records = result.message || [];
            }

            if (!records.length) {
                const result = await frappe.call({
                    method: "frappe.client.get_list",
                    args: {
                        doctype: "Vital Signs",
                        filters: { appointment: frm.doc.appointment },
                        fields: ["name"],
                        order_by: "creation desc",
                        limit_page_length: 1
                    }
                });
                records = result.message || [];
            }

            if (!records.length) {
                $('<div class="text-muted">No Vital Signs record found.</div>').appendTo(wrapper);
                return;
            }

            const response = await frappe.call({
                method: "frappe.client.get",
                args: {
                    doctype: "Vital Signs",
                    name: records[0].name
                }
            });

            const doc = response.message;

            if (!doc) {
                $('<div class="text-muted">Vital Signs document could not be loaded.</div>').appendTo(wrapper);
                return;
            }

            const fields = [
                ["custom_glucose", "Blood Sugar"],
                ["temperature", "Body Temperature"],
                ["custom_sp_o2", "SpO2 %"],
                ["custom_with_o2", "With O2"],
                ["pulse", "Pulse"],
                ["respiratory_rate", "Respiratory Rate"],
                ["weight", "Weight (In Kilogram)"],
                ["height", "Height (CMS)"],
                ["vital_signs_note", "Notes"],
                ["reflexes", "Reflexes"],
                ["abdomen", "Abdomen"],
                ["tongue", "Tongue"],
                ["bmi", "BMI"],
                ["nutrition_note", "Nutrition Notes"]
            ];

            const container = $('<div class="vital-signs-display"></div>');
            container.css({
                display: "grid",
                gridTemplateColumns: "1fr 1fr",
                gap: "18px 30px",
                padding: "15px"
            });

            const addField = (label, value) => {
                const item = $("<div></div>");
                item.append(
                    $("<div class='text-muted mb-1'></div>").text(label)
                );
                item.append(
                    $("<div style='font-weight:500'></div>").text(
                        value === null || value === undefined ? "" : value
                    )
                );
                container.append(item);
            };

            fields.forEach(([fieldname, label]) => {
                const value = doc[fieldname];

                if (value !== null && value !== undefined && value !== "") {
                    addField(label, value);
                }
            });

            // Display BP child table
            if (doc.custom_table_bp && doc.custom_table_bp.length) {
                const section = $('<div style="grid-column:1/-1"></div>');
                section.append(
                    $("<div class='text-muted mb-2'></div>").text("Table BP")
                );

                const table = $('<table class="table table-bordered"></table>');
                const columns = [
                    ["blood_temperature", "BP Systolic"],
                    ["bp_diastolic", "BP Diastolic"],
                    ["time", "Time"]
                ];

                const header = $("<tr></tr>");
                columns.forEach(([, label]) => {
                    header.append($("<th></th>").text(label));
                });

                table.append($("<thead></thead>").append(header));

                const tbody = $("<tbody></tbody>");

                doc.custom_table_bp.forEach(row => {
                    const tr = $("<tr></tr>");
                    columns.forEach(([key]) => {
                        tr.append($("<td></td>").text(row[key] ?? ""));
                    });
                    tbody.append(tr);
                });

                table.append(tbody);
                section.append(table);
                container.append(section);
            }

            // Display Blood Sugar child table
            if (doc.custom_blood_sugar_table && doc.custom_blood_sugar_table.length) {
                const section = $('<div style="grid-column:1/-1"></div>');
                section.append(
                    $("<div class='text-muted mb-2'></div>").text("Blood Sugar")
                );

                const table = $('<table class="table table-bordered"></table>');
                const columns = [
                    ["category", "Category"],
                    ["value", "Value"],
                    ["time", "Time"]
                ];

                const header = $("<tr></tr>");
                columns.forEach(([, label]) => {
                    header.append($("<th></th>").text(label));
                });

                table.append($("<thead></thead>").append(header));

                const tbody = $("<tbody></tbody>");

                doc.custom_blood_sugar_table.forEach(row => {
                    const tr = $("<tr></tr>");
                    columns.forEach(([key]) => {
                        tr.append($("<td></td>").text(row[key] ?? ""));
                    });
                    tbody.append(tr);
                });

                table.append(tbody);
                section.append(table);
                container.append(section);
            }

            wrapper.empty().append(container);
        };

        load().catch(error => {
            console.error("Vital Signs loading error:", error);
            wrapper.text("Unable to load Vital Signs.");
        });
    }
});

// Display previous Patient Encounters (read-only)
frappe.ui.form.on("Patient Encounter", {
    refresh(frm) {
        load_previous_encounters(frm);
    },
    patient(frm) {
        load_previous_encounters(frm);
    }
});

async function load_previous_encounters(frm) {
    const field = frm.fields_dict.custom_previous_encounters_html;
    if (!field) return;

    const wrapper = field.$wrapper;
    const section = wrapper.closest(".form-section");
    wrapper.hide();
    section.hide();
    const patient = frm.doc.patient;
    const requestId = (frm.__previous_encounter_request || 0) + 1;
    frm.__previous_encounter_request = requestId;

    wrapper.empty();

    if (!patient) {
        return;
    }



    try {
        const response = await frappe.call({
            method: "selvi_hospital.patient.get_previous_patient_encounters",
            args: {
                patient: patient,
                current_encounter: frm.is_new() ? null : frm.doc.name
            }
        });

        if (requestId !== frm.__previous_encounter_request) return;
        if (patient !== frm.doc.patient) return;

        const records = response.message || [];
        wrapper.empty();

        if (!records.length) {
            wrapper.hide();
            return;
        }

        section.show();
        wrapper.show();

        const container = $('<div class="previous-encounters"></div>');

        records.forEach((record, index) => {
            const details = $("<details></details>").addClass("mb-3");

            if (index === 0) details.attr("open", true);

            const summary = $("<summary></summary>").css({
                cursor: "pointer",
                fontWeight: "600",
                padding: "10px",
                background: "var(--control-bg)",
                borderRadius: "5px"
            });

            const encounterLink = $("<a></a>")
                .attr("href", `/app/patient-encounter/${encodeURIComponent(record.name)}`)
                .text(`${record.encounter_date || "Date unavailable"} | ${record.name} | ${record.status || "Draft"}`)
                .css({
                    color: "var(--text-color)",
                    textDecoration: "none",
                    display: "block"
                })
                .on("click", function(e) {
                    e.stopPropagation();
                });

            summary.append(encounterLink);

            details.append(summary);

            const body = $('<div class="p-3"></div>');



            const addText = (label, value) => {
                if (!value) return;

                const row = $('<div class="mb-2"></div>');
                row.append($("<div class='text-muted'></div>").text(label));
                row.append($("<div></div>").text(value));
                body.append(row);
            };

            const addTable = (title, rows, fields) => {
                if (!rows || !rows.length) return;

                body.append($("<h6 class='mt-3'></h6>").text(title));

                const table = $('<table class="table table-bordered table-sm"></table>');
                const header = $("<tr></tr>");

                fields.forEach(([key, label]) => {
                    header.append($("<th></th>").text(label));
                });

                table.append($("<thead></thead>").append(header));

                const tbody = $("<tbody></tbody>");

                rows.forEach(row => {
                    const tr = $("<tr></tr>");

                    fields.forEach(([key]) => {
                        tr.append($("<td></td>").text(row[key] ?? ""));
                    });

                    tbody.append(tr);
                });

                table.append(tbody);
                body.append(table);
            };

            addText("Practitioner", record.practitioner_name);
            addText("Department", record.medical_department);
            addText("Encounter Note", record.custom_encounter_note);
            addText("Advice", record.custom_advice);
            addText("Investigation Findings", record.custom_investigation_findings);

            addTable("Symptoms", record.symptoms, [
                ["complaint", "Complaint"]
            ]);

            addTable("Diagnosis", record.diagnosis, [
                ["diagnosis", "Diagnosis"]
            ]);

            addTable("Medications", record.drug_prescription, [
                ["drug_name", "Medicine"],
                ["dosage", "Dosage"],
                ["period", "Duration"],
                ["comment", "Remarks"]
            ]);

            addTable("Lab Tests", record.lab_test_prescription, [
                ["lab_test_name", "Lab Test"],
                ["lab_test_comment", "Remarks"]
            ]);

            addTable("Procedures", record.procedure_prescription, [
                ["procedure_name", "Procedure"],
                ["department", "Department"],
                ["comments", "Remarks"]
            ]);

            details.append(body);
            container.append(details);
        });

        wrapper.append(container);

    } catch (error) {
        console.error("Previous encounters loading error:", error);

        if (requestId === frm.__previous_encounter_request) {
            wrapper.text("Unable to load previous encounters.");
        }
    }
}


// Create OP Follow-up directly from Patient Encounter
frappe.ui.form.on("Patient Encounter", {
    refresh(frm) {
        if (!frm.is_new() && frm.doc.patient) {
            frm.add_custom_button(__("Create OP Follow-up"), function () {
                frappe.new_doc("OP Follow-up", {
                    patient: frm.doc.patient,
                    patient_encounter: frm.doc.name
                });
            }, __("Create"));
        }
    }
});

// Keep Doses / Day = 0 on visit-only follow-up rows (when no Item is selected)
frappe.ui.form.on("Review", {
    custom_follow_up_schedule_add(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (row && !row.custom_item) {
            frappe.model.set_value(cdt, cdn, "custom_doses_per_day", 0);
        }
    },
    custom_item(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row) return;
        if (!row.custom_item) {
            frappe.model.set_value(cdt, cdn, "custom_doses_per_day", 0);
        } else if (!row.custom_doses_per_day || cint(row.custom_doses_per_day) < 1) {
            frappe.model.set_value(cdt, cdn, "custom_doses_per_day", 1);
        }
    }
});


// Ensure Drug Prescription never blocks save when Medication has no linked Item
frappe.ui.form.on("Patient Encounter", {
    refresh(frm) {
        if (frm.fields_dict.drug_prescription) {
            frm.fields_dict.drug_prescription.grid.update_docfield_property("drug_code", "reqd", 0);
        }
    },
    validate(frm) {
        if (Array.isArray(frm.doc.drug_prescription)) {
            frm.doc.drug_prescription = frm.doc.drug_prescription.filter(
                (r) => (r.medication || r.drug_code || r.drug_name || "").trim() !== ""
            );
            frm.doc.drug_prescription.forEach((r, idx) => {
                r.idx = idx + 1;
                if (!r.drug_name && r.medication) {
                    r.drug_name = r.medication;
                }
            });
            frm.refresh_field("drug_prescription");
        }
        if (frm.fields_dict.drug_prescription) {
            frm.fields_dict.drug_prescription.grid.update_docfield_property("drug_code", "reqd", 0);
        }
    }
});

frappe.ui.form.on("Drug Prescription", {
    medication(frm, cdt, cdn) {
        setTimeout(() => {
            const row = locals[cdt] && locals[cdt][cdn];
            if (!row) return;
            if (!row.drug_name && row.medication) {
                frappe.model.set_value(cdt, cdn, "drug_name", row.medication);
            }
            if (frm.fields_dict.drug_prescription) {
                frm.fields_dict.drug_prescription.grid.update_docfield_property("drug_code", "reqd", 0);
            }
        }, 300);
    }
});

// Auto-navigate to Inpatient Record immediately after Schedule Admission
frappe.ui.form.on("Patient Encounter", {
    refresh(frm) {
        if (!frm.doc.name || frm.is_new()) return;

        if (
            frm.doc.inpatient_record &&
            sessionStorage.getItem("selvi_wait_ip_redirect") === frm.doc.name
        ) {
            sessionStorage.removeItem("selvi_wait_ip_redirect");
            frappe.set_route("Form", "Inpatient Record", frm.doc.inpatient_record);
            return;
        }

        setTimeout(() => {
            const $btn = frm.page.wrapper
                .find("button, a")
                .filter(function () {
                    return $(this).text().trim() === __("Schedule Admission");
                });

            $btn.off("click.selvi_ip_redirect").on("click.selvi_ip_redirect", () => {
                sessionStorage.setItem("selvi_wait_ip_redirect", frm.doc.name);
            });
        }, 400);
    },

    inpatient_record(frm) {
        if (
            frm.doc.inpatient_record &&
            sessionStorage.getItem("selvi_wait_ip_redirect") === frm.doc.name
        ) {
            sessionStorage.removeItem("selvi_wait_ip_redirect");
            frappe.set_route("Form", "Inpatient Record", frm.doc.inpatient_record);
        }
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
