frappe.ui.form.on("Inpatient Record", {
    refresh(frm) {
        if (frm.is_new() || !frm.doc.name) return;

        setTimeout(() => {
            frm.remove_custom_button(__("Generate Billables"));
            frm.remove_custom_button(__("Generate Billables"), __("Billing"));
        }, 200);

        if (frm.doc.status === "Admitted" && !frm.__discharge_days_hooked) {
            frm.__discharge_days_hooked = true;
            setTimeout(() => {
                const btn = frm.page.wrapper
                    .find("button")
                    .filter(function () {
                        return this.textContent.trim() === __("Discharge");
                    });

                const occupancies = (frm.doc.inpatient_occupancies || []).filter(r => r.service_unit);

                if (btn.length && occupancies.length <= 1) {
                    const orig_click = btn[0].onclick;
                    btn.off("click").on("click", function (e) {
                        if (frm.__days_confirmed) {
                            frm.__days_confirmed = false;
                            if (typeof orig_click === "function") return orig_click.call(this, e);
                            return;
                        }
                        e.preventDefault();
                        e.stopImmediatePropagation();

                        const first_occ = occupancies[0];
                        let default_days = frm.doc.custom_days_stayed || 1;
                        if (!frm.doc.custom_days_stayed && first_occ?.check_in) {
                            const diff_hrs = moment().diff(moment(first_occ.check_in), "hours", true);
                            default_days = Math.max(1, Math.ceil(diff_hrs / 24));
                        }

                        frappe.prompt(
                            [
                                {
                                    fieldname: "days_stayed",
                                    fieldtype: "Int",
                                    label: __("No. of Days Stayed (for Room Rent)"),
                                    default: default_days,
                                    reqd: 1
                                }
                            ],
                            async (values) => {
                                const days = Math.max(1, cint(values.days_stayed));
                                await frappe.db.set_value("Inpatient Record", frm.doc.name, "custom_days_stayed", days);
                                frm.doc.custom_days_stayed = days;
                                frm.refresh_field("custom_days_stayed");
                                frm.__days_confirmed = true;
                                btn.trigger("click");
                            },
                            __("Confirm Stay Duration Before Discharge"),
                            __("Continue to Discharge")
                        );
                    });
                }
            }, 300);
        }

        lock_saved_drug_chart_rows(frm);

        frm.add_custom_button(__("Log Chart Entry"), () => {
            open_ip_drug_chart_dialog(frm);
        }, __("Drug Chart"));

        frm.add_custom_button(__("Print Investigation & Drug Chart"), () => {
            open_ip_drug_chart_print(frm);
        }, __("Drug Chart"));

        frm.add_custom_button(__("Record Advance Payment"), async () => {
            const r = await frappe.db.get_value("Patient", frm.doc.patient, "customer");
            const customer = r?.message?.customer;
            if (!customer) {
                frappe.msgprint(__("No Customer linked to Patient {0}.", [frm.doc.patient]));
                return;
            }
            frappe.new_doc("Payment Entry", {
                payment_type: "Receive",
                party_type: "Customer",
                party: customer,
                custom_inpatient_record: frm.doc.name
            });
        }, __("Billing"));

        frm.add_custom_button(__("Create IP Bill Summary"), () => {
            frappe.call({
                method: "selvi_hospital.ip_bill_summary.get_or_create_ip_bill_summary",
                args: {
                    inpatient_record: frm.doc.name
                },
                freeze: true,
                freeze_message: __("Checking IP Bill Summary..."),
                callback(r) {
                    if (r.message) {
                        frappe.set_route("Form", "IP Bill Summary", r.message);
                        return;
                    }
                    frappe.new_doc("IP Bill Summary", {
                        patient: frm.doc.patient,
                        patient_name: frm.doc.patient_name,
                        inpatient_record: frm.doc.name,
                        room_no: (frm.doc.inpatient_occupancies || []).slice().reverse().find(r => !r.left)?.service_unit || "",
                        bill_date: frappe.datetime.get_today()
                    });
                }
            });
        }, __("Billing"));
    }
});

function open_ip_drug_chart_dialog(frm) {
    const rx_rows = frm.doc.drug_prescription || [];
    const prescribed_labels = rx_rows
        .map(d => d.medication || d.drug_name || d.drug_code)
        .filter(Boolean);

    const dialog = new frappe.ui.Dialog({
        title: __("Log IP Investigation & Drug Chart Entry"),
        fields: [
            {
                fieldname: "entry_datetime",
                fieldtype: "Datetime",
                label: __("Date & Time"),
                default: frappe.datetime.now_datetime(),
                reqd: 1
            },
            {
                fieldname: "entry_type",
                fieldtype: "Select",
                label: __("Entry Type"),
                options: "Investigation & Drug\nInvestigation Only\nDrug / Insulin Given",
                default: "Investigation & Drug"
            },
            { fieldtype: "Column Break" },
            {
                fieldname: "investigation_test",
                fieldtype: "Data",
                label: __("Test / Parameter (e.g., RBS, PPBS, FBS, Weight)")
            },
            {
                fieldname: "reading_value",
                fieldtype: "Data",
                label: __("Reading (e.g., 173 mg/dl, 461 mg/dl)")
            },
            {
                fieldname: "weight_val",
                fieldtype: "Data",
                label: __("Weight (updates Chart Weight if entered)")
            },
            { fieldtype: "Section Break", label: __("Medication / Insulin Given (Prescribed or New)") },
            {
                fieldname: "prescribed_pick",
                fieldtype: "Select",
                label: __("Prescribed Drug Shortcut"),
                options: [""].concat(prescribed_labels)
            },
            {
                fieldname: "medication",
                fieldtype: "Link",
                label: __("Medication (New / Non-Prescribed)"),
                options: "Medication"
            },
            {
                fieldname: "dosage_form",
                fieldtype: "Link",
                label: __("Dosage Form (for Prescription)"),
                options: "Dosage Form"
            },
            { fieldtype: "Column Break" },
            {
                fieldname: "drug_code",
                fieldtype: "Link",
                label: __("Drug Item (New / Non-Prescribed)"),
                options: "Item"
            },
            {
                fieldname: "dosage",
                fieldtype: "Link",
                label: __("Dosage (for Prescription)"),
                options: "Prescription Dosage"
            },
            {
                fieldname: "add_to_prescription",
                fieldtype: "Check",
                label: __("Also add to Inpatient Drug Prescription"),
                default: 0
            },
            { fieldtype: "Section Break" },
            {
                fieldname: "dose_given",
                fieldtype: "Data",
                label: __("Drug / Insulin & Dose Given (e.g., Insulin R - 10u, Gliben - M 500)")
            },
            { fieldtype: "Section Break", label: __("Vitals") },
            {
                fieldname: "bp",
                fieldtype: "Data",
                label: __("BP (e.g., 140/80)")
            },
            { fieldtype: "Column Break" },
            {
                fieldname: "pulse_rate",
                fieldtype: "Data",
                label: __("PR (e.g., 75/mt)")
            },
            { fieldtype: "Column Break" },
            {
                fieldname: "spo2",
                fieldtype: "Data",
                label: __("SpO2 (e.g., 98%)")
            },
            { fieldtype: "Section Break" },
            {
                fieldname: "remarks",
                fieldtype: "Small Text",
                label: __("Remarks")
            }
        ],
        primary_action_label: __("Add to Chart"),
        async primary_action(values) {
            const drug_text = values.dose_given || values.medication || values.drug_code || values.prescribed_pick || "";
            if (!values.investigation_test && !values.reading_value && !drug_text && !values.bp && !values.pulse_rate && !values.spo2 && !values.weight_val) {
                frappe.msgprint(__("Enter at least one reading, medication/dose, weight, or vital sign."));
                return;
            }

            if (values.weight_val) {
                frm.set_value("custom_chart_weight", values.weight_val);
            }

            let matched_rx = null;
            if (values.prescribed_pick) {
                matched_rx = rx_rows.find(d => (d.medication || d.drug_name || d.drug_code) === values.prescribed_pick) || null;
            }

            const final_med = values.medication || (matched_rx ? matched_rx.medication : "") || "";
            const final_item = values.drug_code || (matched_rx ? matched_rx.drug_code : "") || "";

            if (values.add_to_prescription && (final_med || final_item || values.dose_given)) {
                const dur_list = await frappe.db.get_list("Prescription Duration", { fields: ["name"], limit: 1 });
                const default_period = dur_list?.[0]?.name || null;

                let final_dosage = values.dosage || (matched_rx ? matched_rx.dosage : "") || "";
                if (!final_dosage) {
                    const dos_list = await frappe.db.get_list("Prescription Dosage", { fields: ["name"], limit: 1 });
                    final_dosage = dos_list?.[0]?.name || "";
                }

                let final_form = values.dosage_form || (matched_rx ? matched_rx.dosage_form : "") || "";
                if (!final_form && final_med) {
                    const med_r = await frappe.db.get_value("Medication", final_med, "dosage_form");
                    final_form = med_r?.message?.dosage_form || "";
                }
                if (!final_form) {
                    const form_list = await frappe.db.get_list("Dosage Form", { fields: ["name"], limit: 1 });
                    final_form = form_list?.[0]?.name || "";
                }

                const rx_data = {
                    medication: final_med || undefined,
                    drug_code: final_item || undefined,
                    drug_name: values.dose_given || final_med || final_item || "",
                    dosage: final_dosage || undefined,
                    dosage_form: final_form || undefined,
                    period: default_period || undefined,
                    comment: values.remarks || __("Added from IP Drug Chart")
                };
                Object.keys(rx_data).forEach((k) => {
                    if (rx_data[k] === undefined) delete rx_data[k];
                });

                frm.add_child("drug_prescription", rx_data);
                frm.refresh_field("drug_prescription");
            }

            const add_row = (vital_signs_name) => {
                frm.add_child("custom_ip_drug_chart", {
                    entry_datetime: values.entry_datetime,
                    entry_type: values.entry_type,
                    investigation_test: values.investigation_test || (values.weight_val ? "Weight" : ""),
                    reading_value: values.reading_value || values.weight_val || "",
                    dose_given: drug_text,
                    medication: final_med || "",
                    drug_code: final_item || "",
                    vital_signs: vital_signs_name || "",
                    recorded_by: frappe.session.user,
                    remarks: values.remarks || ""
                });
                frm.refresh_field("custom_ip_drug_chart");
                dialog.hide();
                frm.save();
            };

            if (values.bp || values.pulse_rate || values.spo2 || values.weight_val) {
                const dt_parts = (values.entry_datetime || frappe.datetime.now_datetime()).split(" ");
                const vs_doc = {
                    doctype: "Vital Signs",
                    patient: frm.doc.patient,
                    inpatient_record: frm.doc.name,
                    signs_date: dt_parts[0] || frappe.datetime.get_today(),
                    signs_time: dt_parts[1] || frappe.datetime.now_time(),
                    bp: values.bp || "",
                    pulse: values.pulse_rate || "",
                    custom_sp_o2: values.spo2 || ""
                };
                if (values.weight_val && !isNaN(parseFloat(values.weight_val))) {
                    vs_doc.weight = parseFloat(values.weight_val);
                }
                frappe.call({
                    method: "frappe.client.insert",
                    args: { doc: vs_doc },
                    callback(r) {
                        add_row(r.message?.name || "");
                    },
                    error() {
                        add_row("");
                    }
                });
            } else {
                add_row("");
            }
        }
    });

    dialog.fields_dict.prescribed_pick.$input.on("change", function () {
        const val = $(this).val();
        if (val && !dialog.get_value("dose_given")) {
            dialog.set_value("dose_given", val);
        }
    });

    dialog.show();
}

function open_ip_drug_chart_print(frm) {
    const rows = frm.doc.custom_ip_drug_chart || [];
    const body_rows = rows.length
        ? rows.map((r, idx) => `
            <tr>
                <td style="border:1px solid #444;padding:5px;text-align:center;">${idx + 1}</td>
                <td style="border:1px solid #444;padding:5px;">${frappe.utils.escape_html(r.entry_datetime || "")}</td>
                <td style="border:1px solid #444;padding:5px;">${frappe.utils.escape_html(r.investigation_test || "")}</td>
                <td style="border:1px solid #444;padding:5px;">${frappe.utils.escape_html(r.reading_value || "")}</td>
                <td style="border:1px solid #444;padding:5px;">${frappe.utils.escape_html(r.dose_given || "")}</td>
                <td style="border:1px solid #444;padding:5px;">${frappe.utils.escape_html(r.bp || "")}</td>
                <td style="border:1px solid #444;padding:5px;">${frappe.utils.escape_html(r.pulse_rate || "")}</td>
                <td style="border:1px solid #444;padding:5px;">${frappe.utils.escape_html(r.spo2 || "")}</td>
            </tr>
        `).join("")
        : `<tr><td colspan="8" style="border:1px solid #444;padding:10px;text-align:center;color:#666;">No chart entries logged yet.</td></tr>`;

    const html = `
        <div id="selvi-ip-chart-print" style="font-family:Arial,sans-serif;color:#111;">
            <div style="text-align:center;border-bottom:2px solid #111;padding-bottom:6px;margin-bottom:10px;">
                <div style="font-size:16px;font-weight:700;">SELVI HOSPITAL</div>
                <div style="font-size:11px;">K. Vadamadurai, MTP Road, Coimbatore - 641 017</div>
                <div style="font-size:13px;font-weight:700;margin-top:4px;text-decoration:underline;">INVESTIGATION &amp; DRUG CHART</div>
            </div>
            <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:8px;">
                <div><b>Patient:</b> ${frappe.utils.escape_html(frm.doc.patient_name || frm.doc.patient || "")}</div>
                <div><b>IP No:</b> ${frappe.utils.escape_html(frm.doc.name || "")}</div>
                <div><b>Weight:</b> ${frappe.utils.escape_html(frm.doc.custom_chart_weight || "-")}</div>
            </div>
            <table style="width:100%;border-collapse:collapse;font-size:11px;">
                <thead>
                    <tr style="background:#f3f4f6;">
                        <th style="border:1px solid #444;padding:5px;">S.No</th>
                        <th style="border:1px solid #444;padding:5px;">Date / Time</th>
                        <th style="border:1px solid #444;padding:5px;">Test</th>
                        <th style="border:1px solid #444;padding:5px;">Reading</th>
                        <th style="border:1px solid #444;padding:5px;">Drug / Insulin Given</th>
                        <th style="border:1px solid #444;padding:5px;">BP</th>
                        <th style="border:1px solid #444;padding:5px;">PR</th>
                        <th style="border:1px solid #444;padding:5px;">SpO2</th>
                    </tr>
                </thead>
                <tbody>${body_rows}</tbody>
            </table>
        </div>
    `;

    const d = new frappe.ui.Dialog({
        title: __("Investigation & Drug Chart Preview"),
        size: "large",
        fields: [{ fieldtype: "HTML", fieldname: "chart_html" }],
        primary_action_label: __("Print Chart"),
        primary_action() {
            const w = window.open("", "_blank");
            w.document.write(`<html><head><title>Investigation & Drug Chart</title></head><body>${html}<script>window.print();window.close();</script></body></html>`);
            w.document.close();
        }
    });
    d.fields_dict.chart_html.$wrapper.html(html);
    d.show();
}


function lock_saved_drug_chart_rows(frm) {
    const apply_lock = () => {
        const grid = frm.fields_dict?.custom_ip_drug_chart?.grid;
        if (!grid) return;

        grid.cannot_add_rows = true;
        if (grid.wrapper) {
            grid.wrapper.find(".grid-add-row").hide();
        }

        (grid.grid_rows || []).forEach((row) => {
            const is_saved = row.doc && !row.doc.__islocal && row.doc.name;
            if (is_saved) {
                (row.docfields || []).forEach((df) => {
                    df.read_only = 1;
                    row.set_field_property(df.fieldname, "read_only", 1);
                });
                if (row.columns) {
                    Object.keys(row.columns).forEach((fn) => {
                        const col = row.columns[fn];
                        if (col && col.field) {
                            col.field.df.read_only = 1;
                            col.field.refresh();
                        }
                    });
                }
                if (row.row_check) {
                    row.row_check.prop("disabled", true);
                }
                if (row.wrapper) {
                    row.wrapper.find(".grid-delete-row").hide();
                    row.wrapper.find("input, select, textarea").prop("disabled", true);
                }
            }
        });
    };

    apply_lock();
    setTimeout(apply_lock, 250);
    setTimeout(apply_lock, 800);
}

// --- FILTER ZERO-STOCK IN INPATIENT MEDICATIONS ---
frappe.ui.form.on("Inpatient Record", {
	setup(frm) {
		frm.set_query("drug_code", "drug_prescription", () => ({
			query: "selvi_hospital.inpatient_filters.get_instock_drug_codes"
		}));
	}
});

// --- AUTO-IMPORT FROM INPATIENT RECORD ON SALES INVOICE ---
frappe.ui.form.on("Sales Invoice", {
	onload(frm) {
		const ip_rec = frm.doc.custom_inpatient_record || frm.doc.inpatient_record;
		if (frm.is_new() && ip_rec && !(frm.doc.items || []).some(r => r.item_code)) {
			selvi_pull_ip_items(frm, ip_rec);
		}
	},
	refresh(frm) {
		const ip_rec = frm.doc.custom_inpatient_record || frm.doc.inpatient_record;
		if (!frm.is_new()) return;

		if (ip_rec) {
			// Hide Marley's encounter-only Prescriptions button on IP invoices
			setTimeout(() => {
				frm.remove_custom_button(__("Prescriptions"), __("Get Items From"));
			}, 300);

			frm.add_custom_button(__("IP Prescriptions"), () => {
				selvi_pull_ip_items(frm, ip_rec);
			}, __("Get Items From"));

			if (!(frm.doc.items || []).some(r => r.item_code)) {
				selvi_pull_ip_items(frm, ip_rec);
			}
		}
	},
	custom_inpatient_record(frm) {
		if (frm.is_new() && frm.doc.custom_inpatient_record) {
			selvi_pull_ip_items(frm, frm.doc.custom_inpatient_record);
			frm.add_custom_button(__("IP Prescriptions"), () => {
				selvi_pull_ip_items(frm, frm.doc.custom_inpatient_record);
			}, __("Get Items From"));
		}
	}
});

async function selvi_pull_ip_items(frm, ip_rec) {
	if (!ip_rec || frm._selvi_ip_importing) return;
	frm._selvi_ip_importing = true;
	try {
		const r = await frappe.call({
			method: "selvi_hospital.inpatient_filters.get_inpatient_billable_items",
			args: { inpatient_record: ip_rec }
		});
		const billable_items = (r && r.message) || [];
		if (!billable_items.length) {
			frappe.msgprint(__("No in-stock prescriptions found on Inpatient Record {0}.", [ip_rec]));
			return;
		}

		frm.clear_table("items");
		for (const row of billable_items) {
			const child = frm.add_child("items");
			await frappe.model.set_value(child.doctype, child.name, "item_code", row.item_code);
			await frappe.model.set_value(child.doctype, child.name, "qty", row.qty);
			if (row.rate && !child.rate) {
				await frappe.model.set_value(child.doctype, child.name, "rate", row.rate);
			}
			if (row.item_tax_template) {
				await frappe.model.set_value(child.doctype, child.name, "item_tax_template", row.item_tax_template);
			}
			if (row.cgst) {
				await frappe.model.set_value(child.doctype, child.name, "custom_cgst_", row.cgst);
			}
			if (row.sgst) {
				await frappe.model.set_value(child.doctype, child.name, "custom_sgst_", row.sgst);
			}
		}
		frm.refresh_field("items");
		if (frm.cscript && frm.cscript.calculate_taxes_and_totals) {
			frm.cscript.calculate_taxes_and_totals();
		}
	} finally {
		frm._selvi_ip_importing = false;
	}
}
