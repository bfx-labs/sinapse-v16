function is_discharged_inpatient(frm) {
    return frm?.doc?.status === "Discharged";
}

function remove_confirm_room_days_button(frm) {
    if (!frm || !is_discharged_inpatient(frm)) return;
    frm.remove_custom_button(__("Confirm Room Days"));
}

function guard_confirm_room_days_button(frm) {
    if (!frm || frm.__confirm_room_days_guarded) return;
    frm.__confirm_room_days_guarded = true;

    const orig_add_custom_button = frm.add_custom_button.bind(frm);
    frm.add_custom_button = function (label, fn, group) {
        if (
            is_discharged_inpatient(frm) &&
            (label === __("Confirm Room Days") || label === "Confirm Room Days")
        ) {
            frm.remove_custom_button(__("Confirm Room Days"));
            return null;
        }
        return orig_add_custom_button(label, fn, group);
    };
}

frappe.ui.form.on("Inpatient Record", {
    refresh(frm) {
        guard_confirm_room_days_button(frm);
        remove_confirm_room_days_button(frm);
        if (frm.is_new() || !frm.doc.name) return;

        setTimeout(() => {
            frm.remove_custom_button(__("Generate Billables"));
            frm.remove_custom_button(__("Generate Billables"), __("Billing"));
            remove_confirm_room_days_button(frm);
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
    },
    after_save(frm) {
        remove_confirm_room_days_button(frm);
        setTimeout(() => remove_confirm_room_days_button(frm), 0);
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

        grid.cannot_add_rows = false;
        if (grid.wrapper) {
            grid.wrapper.find(".grid-add-row").show();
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
		guard_confirm_room_days_button(frm);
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

// Auto-prompt and navigate to Discharge Summary on Discharged status
frappe.ui.form.on("Inpatient Record", {
    refresh(frm) {
        if (!frm.doc.name || frm.is_new()) return;

        const prev_status = frm._selvi_prev_status;
        frm._selvi_prev_status = frm.doc.status;

        if (frm.doc.status === "Discharged") {
            frm.add_custom_button(__("Discharge Summary"), () => {
                selvi_open_or_create_discharge_summary(frm);
            }, __("Create"));

            if (prev_status && prev_status !== "Discharged") {
                selvi_prompt_discharge_summary(frm);
            }
        }
    },
});

function selvi_prompt_discharge_summary(frm) {
    frappe.confirm(
        __("Patient is now Discharged. Open Discharge Summary and pre-fill data from this Inpatient Record?"),
        () => selvi_open_or_create_discharge_summary(frm, true),
        () => {}
    );
}

function selvi_open_or_create_discharge_summary(frm, auto_prefill = true) {
    frappe.call({
        method: "frappe.client.get_value",
        args: {
            doctype: "Discharge Summary",
            filters: { inpatient_record: frm.doc.name },
            fieldname: "name",
        },
        callback(r) {
            if (r.message && r.message.name) {
                frappe.set_route("Form", "Discharge Summary", r.message.name);
                return;
            }
            const defaults = {
                inpatient_record: frm.doc.name,
                patient: frm.doc.patient,
                patient_name: frm.doc.patient_name,
                company: frm.doc.company,
                discharge_practitioner: frm.doc.discharge_practitioner || frm.doc.primary_practitioner,
                admission_encounter: frm.doc.admission_encounter,
                admitted_datetime: frm.doc.admitted_datetime,
                medical_department: frm.doc.medical_department,
                primary_practitioner: frm.doc.primary_practitioner,
                secondary_practitioner: frm.doc.secondary_practitioner,
            };
            if (auto_prefill) {
                sessionStorage.setItem("selvi_prefill_ds_ip", frm.doc.name);
            }
            frappe.new_doc("Discharge Summary", defaults);
        },
    });
}

// Create Sales Invoice from Inpatient Record with all required fields & prescribed medications
frappe.ui.form.on("Inpatient Record", {
    refresh(frm) {
        if (!frm.doc.name || frm.is_new()) return;

        // Add Create -> Sales Invoice button
        frm.add_custom_button(__("Sales Invoice"), () => {
            selvi_create_sales_invoice_from_ip(frm);
        }, __("Create"));

        // Keep Sales Invoice connection visible in Connections tab
        setTimeout(() => {
            const $wrap = frm.dashboard && frm.dashboard.transactions_area;
            if (!$wrap || !$wrap.length) return;
            if ($wrap.find('.document-link[data-doctype="Sales Invoice"]').length) return;

            frappe.db.count("Sales Invoice", {
                filters: { custom_inpatient_record: frm.doc.name, docstatus: ["!=", 2] }
            }).then((count) => {
                const $target = $wrap.find(".form-documents .col-md-4, .form-documents .col-sm-6").first();
                if (!$target.length) return;
                const $link = $(`
                    <div class="document-link" data-doctype="Sales Invoice">
                        <div class="document-link-badge" data-doctype="Sales Invoice">
                            ${count > 0 ? `<span class="count">${count}</span>` : ""}
                            <a class="badge-link" href="/app/sales-invoice?custom_inpatient_record=${encodeURIComponent(frm.doc.name)}">${__("Sales Invoice")}</a>
                        </div>
                        <button class="btn btn-new btn-secondary btn-xs icon-btn" data-doctype="Sales Invoice" title="${__("Create Sales Invoice")}">
                            <svg class="icon icon-xs"><use href="#icon-add"></use></svg>
                        </button>
                    </div>
                `);
                $link.find(".btn-new").on("click", () => selvi_create_sales_invoice_from_ip(frm));
                $target.append($link);
            });
        }, 500);
    },
});

async function selvi_create_sales_invoice_from_ip(frm) {
    const practitioner = frm.doc.primary_practitioner || frm.doc.discharge_practitioner || "";
    let customer = "";

    if (frm.doc.patient) {
        const res = await frappe.db.get_value("Patient", frm.doc.patient, ["customer", "sex", "dob"]);
        customer = (res && res.message && res.message.customer) || "";
    }

    const drugs = (frm.doc.drug_prescription || []).filter((d) => d.drug_code);

    frappe.model.with_doctype("Sales Invoice", () => {
        const si = frappe.model.get_new_doc("Sales Invoice");
        si.company = frm.doc.company || frappe.defaults.get_user_default("Company");
        si.patient = frm.doc.patient;
        si.patient_name = frm.doc.patient_name;
        si.customer = customer;
        si.ref_practitioner = practitioner;
        si.custom_inpatient_record = frm.doc.name;
        si.custom_patient_appointment = ""; // Inpatient bill uses Inpatient Record ID, not Appointment ID

        // Import prescribed medications into Sales Invoice items
        drugs.forEach((d) => {
            const row = frappe.model.add_child(si, "Sales Invoice Item", "items");
            row.item_code = d.drug_code;
            row.item_name = d.drug_name || d.drug_code;
            row.qty = flt(d.quantity) > 0 ? flt(d.quantity) : 1;
            row.warehouse = "Pharmacy - SH";
        });

        frappe.set_route("Form", "Sales Invoice", si.name);
        if (drugs.length) {
            frappe.show_alert({
                message: __("Imported {0} medication(s) from Inpatient Record {1}", [drugs.length, frm.doc.name]),
                indicator: "green",
            });
        }
    });
}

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

// Override Create Sales Invoice: freeze until fully populated, import ONLY prescribed medications (no room charges)
async function selvi_create_sales_invoice_from_ip(frm) {
    frappe.dom.freeze(__("Preparing Sales Invoice..."));
    try {
        const practitioner = frm.doc.primary_practitioner || frm.doc.discharge_practitioner || "";
        let customer = "";

        if (frm.doc.patient) {
            const res = await frappe.db.get_value("Patient", frm.doc.patient, ["customer"]);
            customer = (res && res.message && res.message.customer) || "";
        }

        // Determine active room number from inpatient_occupancies
        const occ = frm.doc.inpatient_occupancies || [];
        const active_occ = occ.find((o) => !o.left) || (occ.length ? occ[occ.length - 1] : null);
        const room_number = (active_occ && active_occ.service_unit) || "";

        // Import ONLY prescribed medications (skip room charge items)
        const drugs = (frm.doc.drug_prescription || []).filter((d) => {
            if (!d.drug_code) return false;
            const code = (d.drug_code || "").toUpperCase();
            return code !== "IP-ROOM-CHG" && !code.includes("ROOM");
        });


        await frappe.model.with_doctype("Sales Invoice");

        const si = frappe.model.get_new_doc("Sales Invoice");
        si.company = frm.doc.company || frappe.defaults.get_user_default("Company");
        si.patient = frm.doc.patient;
        si.patient_name = frm.doc.patient_name;
        si.customer = customer;
        si.ref_practitioner = practitioner;
        si.custom_inpatient_record = frm.doc.name;
        si.custom_room_number = room_number;
        si.custom_patient_appointment = "";

        // Strip any auto-added room charge rows if present
        si.items = [];
        drugs.forEach((d) => {
            const row = frappe.model.add_child(si, "Sales Invoice Item", "items");
            row.item_code = d.drug_code;
            row.item_name = d.drug_name || d.drug_code;
            row.qty = flt(d.quantity) > 0 ? flt(d.quantity) : 1;
            row.warehouse = "Pharmacy - SH";
        });

        await frappe.set_route("Form", "Sales Invoice", si.name);
        if (drugs.length) {
            frappe.show_alert({
                message: __("Imported {0} medication(s) from {1}", [drugs.length, frm.doc.name]),
                indicator: "green",
            });
        }
    } finally {
        frappe.dom.unfreeze();
    }
}

// Override Create Sales Invoice: freeze until populated, NO room number/room charges, ONLY prescribed medications
async function selvi_create_sales_invoice_from_ip(frm) {
    frappe.dom.freeze(__("Preparing Sales Invoice..."));
    try {
        const practitioner = frm.doc.primary_practitioner || frm.doc.discharge_practitioner || "";
        let customer = "";

        if (frm.doc.patient) {
            const res = await frappe.db.get_value("Patient", frm.doc.patient, ["customer"]);
            customer = (res && res.message && res.message.customer) || "";
        }

        // Import ONLY prescribed medications (skip room charge items)
        const drugs = (frm.doc.drug_prescription || []).filter((d) => {
            if (!d.drug_code) return false;
            const code = (d.drug_code || "").toUpperCase();
            return code !== "IP-ROOM-CHG" && !code.includes("ROOM");
        });

        const occ = frm.doc.inpatient_occupancies || [];
        const active_occ = occ.find((o) => !o.left) || (occ.length ? occ[occ.length - 1] : null);
        const room_number = (active_occ && active_occ.service_unit) || "";

        await frappe.model.with_doctype("Sales Invoice");

        const si = frappe.model.get_new_doc("Sales Invoice");
        si.company = frm.doc.company || frappe.defaults.get_user_default("Company");
        si.patient = frm.doc.patient;
        si.patient_name = frm.doc.patient_name;
        si.customer = customer;
        si.ref_practitioner = practitioner;
        si.custom_inpatient_record = frm.doc.name;
        si.custom_room_number = room_number;
        si.custom_patient_appointment = "";

        si.items = [];
        drugs.forEach((d) => {
            const row = frappe.model.add_child(si, "Sales Invoice Item", "items");
            row.item_code = d.drug_code;
            row.item_name = d.drug_name || d.drug_code;
            row.qty = flt(d.quantity) > 0 ? flt(d.quantity) : 1;
            row.warehouse = "Pharmacy - SH";
        });

        await frappe.set_route("Form", "Sales Invoice", si.name);
        if (drugs.length) {
            frappe.show_alert({
                message: __("Imported {0} medication(s) from {1}", [drugs.length, frm.doc.name]),
                indicator: "green",
            });
        }
    } finally {
        frappe.dom.unfreeze();
    }
}
