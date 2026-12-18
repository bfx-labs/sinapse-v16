frappe.ui.form.on("IP Bill Summary", {
    setup(frm) {
        frm.set_query("item_code", "items", () => ({
            filters: {
                is_stock_item: 0,
                disabled: 0,
                item_group: ["in", ["Charges", "Services"]]
            }
        }));
    },
    async onload(frm) {
        await ensure_ip_default_items(frm);
    },
    refresh(frm) {

        // Keep the import action available on draft and unsaved summaries.
        frm.remove_custom_button(__("Import Source Invoices"), __("Billing"));

        if (frm.doc.docstatus === 0 || frm.is_new()) {
            frm.add_custom_button(
                __("Import Source Invoices"),
                () => {
                    if (typeof window.open_source_invoice_dialog === "function") {
                        window.open_source_invoice_dialog(frm);
                    } else {
                        frappe.msgprint(__("The invoice import dialog did not load. Refresh the page and try again."));
                    }
                }
            );
        }
        frm.remove_custom_button(__("Create Consolidated Sales Invoice"));
        if (
            frm.doc.docstatus === 1 &&
            !frm.doc.consolidated_sales_invoice
        ) {
            frm.page.clear_primary_action();
            frm.add_custom_button(
                __("Create Consolidated Sales Invoice"),
                async () => {
                    frappe.confirm(
                        __("Create a draft consolidated Sales Invoice?"),
                        async () => {
                            const response = await frappe.call({
                                method: "selvi_hospital.ip_bill_consolidation.create_consolidated_invoice",
                                args: { summary_name: frm.doc.name },
                                freeze: true,
                                freeze_message: __("Creating consolidated draft invoice...")
                            });

                            if (response.message && response.message.name) {
                                await frm.reload_doc();
                                frappe.set_route(
                                    "Form",
                                    "Sales Invoice",
                                    response.message.name
                                );
                            }
                        }
                    );
                }
            );
        } else if (frm.doc.docstatus === 0 && !frm.is_new()) {
            frm.page.set_primary_action(
                __("Submit"),
                () => frm.save("Submit")
            );
        } else if (frm.doc.docstatus === 1) {
            frm.page.clear_primary_action();
        }

        // Keep Connections showing Sales Invoice alone
        const renderSalesInvoiceConnectionOnly = () => {
            if (frm.doctype !== "IP Bill Summary" || !frm.dashboard || frm.is_new()) return;
            const $wrap = frm.dashboard.wrapper;
            if (!$wrap || !$wrap.length) return;

            $wrap.find('.document-link[data-doctype!="Sales Invoice"]').remove();
            const $siLink = $wrap.find('.document-link[data-doctype="Sales Invoice"]');
            if ($siLink.length) {
                $wrap.show();
                $wrap.find(".form-links").show();
            } else {
                $wrap.hide();
            }
        };

        renderSalesInvoiceConnectionOnly();
        setTimeout(renderSalesInvoiceConnectionOnly, 200);
        setTimeout(renderSalesInvoiceConnectionOnly, 600);

        console.log("[IP Bill Summary] refresh executed", frm.doc.name);

        ["patient", "inpatient_record", "patient_name"].forEach(fieldname => {
            const field = frm.fields_dict[fieldname];
            const section = field?.$wrapper?.closest(".form-section");
            if (section?.length) {
                section.removeClass("hide").show();
            }
        });

        frm.remove_custom_button(__("Open Sales Invoice"), __("Billing"));
        frm.remove_custom_button(__("Sales Invoice"));
        if (frm.doc.name && frm.doc.consolidated_sales_invoice) {
            frm.add_custom_button(
                __("Sales Invoice"),
                () => frappe.set_route(
                    "Form",
                    "Sales Invoice",
                    frm.doc.consolidated_sales_invoice
                )
            );
        }

        if (frm.doc.docstatus === 0 && frm.doc.__islocal) {
            if (frm.doc.inpatient_record && !frm.__ip_summary_loaded && !frm.__ip_summary_loading) {
                load_ip_bill_summary(frm);
            } else if (!frm.doc.inpatient_record && (!frm.doc.items || frm.doc.items.length === 0) && !frm.__ip_items_populating) {
                ensure_ip_default_items(frm);
            }
        }
    },

    inpatient_record(frm) {
        if (frm.doc.inpatient_record) {
            frm.__ip_summary_loaded = false;
            load_ip_bill_summary(frm);
        }
    },

    consolidated_sales_invoice(frm) {
        if (frm.__ip_summary_setting_invoice) return;

        if (frm.doc.consolidated_sales_invoice) {
            frm.__ip_summary_loaded = false;
            load_ip_bill_summary(frm);
        }
    },

    discount(frm) {
        calculate_final_payable_amount(frm);
    },

    custom_advance_paid(frm) {
        calculate_final_payable_amount(frm);
    },

    grand_total(frm) {
        if (frm.__ip_bill_calculating) return;
        calculate_final_payable_amount(frm);
    }
});

async function calculate_final_payable_amount(frm) {
    if (frm.doc.docstatus !== 0 || frm.__ip_bill_calculating) return;

    frm.__ip_bill_calculating = true;

    try {
        const totalCharges = Math.max(0, flt(frm.doc.total_charges));
        const discount = Math.max(0, flt(frm.doc.discount));
        const grandTotal = Math.max(0, totalCharges - discount);
        const advancePaid = Math.max(0, flt(frm.doc.custom_advance_paid));
        const amountPaid = Math.max(0, flt(frm.doc.amount_paid));
        const balanceDue = Math.max(0, grandTotal - advancePaid - amountPaid);

        // Update the draft's in-memory values immediately.
        frm.doc.grand_total = grandTotal;
        frm.doc.final_payable_amount = grandTotal;
        frm.doc.balance_due = balanceDue;

        // Refresh displayed fields without recursively firing field events.
        frm.refresh_field("grand_total");
        frm.refresh_field("final_payable_amount");
        frm.refresh_field("balance_due");

        // Mark the form as changed so the calculated values can be saved.
        frm.dirty();
    } finally {
        frm.__ip_bill_calculating = false;
    }
}

async function load_ip_bill_summary(frm) {
    // Never auto-update a submitted IP Bill Summary.
    if (frm.doc.docstatus !== 0) return;

    if (!frm.doc.inpatient_record || frm.__ip_summary_loading) return;

    frm.__ip_summary_loading = true;
    const requestId = (frm.__ip_summary_request_id || 0) + 1;
    frm.__ip_summary_request_id = requestId;

    const isCurrentRequest = () =>
        frm.__ip_summary_request_id === requestId;

    try {
        const invoiceFromRoute = frappe.route_options?.source_invoice;

        let response = await frappe.call({
            method: "selvi_hospital.sales_invoice.get_ip_bill_summary_data",
            args: {
                inpatient_record: frm.doc.inpatient_record,
                source_invoice: frm.doc.consolidated_sales_invoice || invoiceFromRoute || "",
                consolidated_sales_invoice:
                    frm.doc.consolidated_sales_invoice || invoiceFromRoute || ""
            }
        });

        if (!isCurrentRequest()) return;

        let data = response.message;
        if (!data) throw new Error("The summary API returned no data.");

        // Automatically select the invoice when exactly one is linked.
        const selectedInvoice =
            frm.doc.consolidated_sales_invoice ||
            invoiceFromRoute ||
            (data.invoices?.length === 1 ? data.invoices[0].name : "");

        if (selectedInvoice) {
            if (frm.doc.consolidated_sales_invoice !== selectedInvoice) {
                frm.__ip_summary_setting_invoice = true;
                try {
                    await frm.set_value(
                        "consolidated_sales_invoice",
                        selectedInvoice
                    );
                } finally {
                    frm.__ip_summary_setting_invoice = false;
                }
            }

            response = await frappe.call({
                method: "selvi_hospital.sales_invoice.get_ip_bill_summary_data",
                args: {
                    inpatient_record: frm.doc.inpatient_record,
                    source_invoice: selectedInvoice,
                    consolidated_sales_invoice: selectedInvoice
                }
            });

            if (!isCurrentRequest()) return;

            data = response.message;
            if (!data) throw new Error("The selected invoice returned no data.");
        }

        await frm.set_value("patient", data.patient || "");
        await frm.set_value("patient_name", data.patient_name || "");
        await frm.set_value("inpatient_record", data.inpatient_record || "");
        // Preserve the bill date; do not overwrite it from the API response.
        await frm.set_value("room_no", data.room_no || "");
        await sync_ip_bill_summary_practitioner(frm);

        if (!isCurrentRequest()) return;

        // Source Sales Invoices table was removed from IP Bill Summary.

        const roomCharges = flt(data.room_charges);
        const medCharges = 0;

        await frm.set_value("room_charges", roomCharges);
        await frm.set_value("medicines_consumables", medCharges);
        await frm.set_value("custom_advance_paid", flt(data.custom_advance_paid));
        await frm.set_value("amount_paid", flt(data.amount_paid));
        await frm.set_value("balance_due", flt(data.balance_due));

        if (!isCurrentRequest()) return;

        // Populate or update Charges (items) table directly from data.items (no second RPC call)
        const hasValidItems = (frm.doc.items || []).some(r => Boolean(r.item_code));
        if (!hasValidItems && Array.isArray(data.items)) {
            frm.clear_table("items");
            data.items.forEach((row) => {
                const d = frm.add_child("items");
                Object.assign(d, row);
            });
        } else {
            (frm.doc.items || []).forEach((row) => {
                if (row.item_code === "IP-ROOM-CHG") {
                    row.quantity = flt(row.quantity) || 1;
                    row.rate = roomCharges;
                    row.amount = flt(row.quantity) * roomCharges;
                } else if (row.item_code === "IP-MED-CONS") {
                    row.quantity = flt(row.quantity) || 1;
                    row.rate = medCharges;
                    row.amount = flt(row.quantity) * medCharges;
                }
            });
        }

        frm.refresh_field("items");
    sync_ip_item_rate_readonly(frm);
    if (frm.fields_dict.items && frm.fields_dict.items.grid) { frm.fields_dict.items.grid.refresh(); }
        await recalc_ip_items_total(frm);

        frm.refresh_fields();
        frm.__ip_summary_loaded = true;

    } catch (error) {
        console.error("IP Bill Summary loading failed:", error);
        frappe.msgprint(
            "Unable to populate IP Bill Summary. Check the browser console."
        );
    } finally {
        if (isCurrentRequest()) {
            frm.__ip_summary_loading = false;
        }
    }
}

// Keep all totals synchronized for every charge field.
const IP_BILL_CHARGE_FIELDS = [
    "theatre_charges",
    "surgeon_charge",
    "assisting_charges",
    "c_arm_charges",
    "room_charges",
    "consultant_doctor_charges",
    "medicines_consumables",
    "sicu_charges",
    "anaesthesia_charge",
    "implant_charges"
];

frappe.ui.form.on("IP Bill Summary", {
    total_charges(frm) {
        if (frm.doc.docstatus === 0) {
            calculate_final_payable_amount(frm);
        }
    },

    theatre_charges: update_total_charges,
    surgeon_charge: update_total_charges,
    assisting_charges: update_total_charges,
    c_arm_charges: update_total_charges,
    room_charges: update_total_charges,
    consultant_doctor_charges: update_total_charges,
    medicines_consumables: update_total_charges,
    sicu_charges: update_total_charges,
    anaesthesia_charge: update_total_charges,
    implant_charges: update_total_charges,

    amount_paid(frm) {
        calculate_final_payable_amount(frm);
    }
});

async function update_total_charges(frm) {
    if (frm.doc.docstatus !== 0) return;

    const total = IP_BILL_CHARGE_FIELDS.reduce(
        (sum, fieldname) => sum + flt(frm.doc[fieldname]),
        0
    );

    if (flt(frm.doc.total_charges) !== total) {
        await frm.set_value("total_charges", total);
    }

    await calculate_final_payable_amount(frm);
}

window.open_source_invoice_dialog = function(frm) {
    if (!frm.doc.inpatient_record) {
        frappe.msgprint(__("Select an Inpatient Record first."));
        return;
    }

    frappe.call({
        method: "selvi_hospital.ip_bill_import.get_available_source_invoices",
        args: {
            inpatient_record: frm.doc.inpatient_record,
            summary_name: frm.doc.name
        },
        freeze: true,
        freeze_message: __("Loading submitted Sales Invoices..."),
        callback(r) {
            if (r.exc) return;

            const invoices = r.message || [];

            const rows = invoices.map(inv => {
                const unavailable = Boolean(inv.already_imported);
                const disabled = unavailable ? "disabled" : "";

                return `
                    <tr>
                        <td>
                            <input type="checkbox"
                                class="ip-source-invoice-check"
                                value="${frappe.utils.escape_html(inv.name)}"
                                ${disabled}>
                        </td>
                        <td>${frappe.utils.escape_html(inv.name)}</td>
                        <td>${frappe.utils.escape_html(String(inv.posting_date || ""))}</td>
                        <td class="text-right">
                            ${format_currency(inv.grand_total)}
                        </td>
                        <td>
                            ${unavailable
                                ? __("Already imported into {0}", [
                                    frappe.utils.escape_html(inv.imported_in || "")
                                ])
                                : __("Available")}
                        </td>
                    </tr>`;
            }).join("");

            const dialog = new frappe.ui.Dialog({
                title: __("Import Sales Invoices"),
                size: "extra-large",
                fields: [{
                    fieldtype: "HTML",
                    fieldname: "invoice_list"
                }],
                primary_action_label: __("Import Selected"),
                primary_action() {
                    const selected = dialog.$wrapper
                        .find(".ip-source-invoice-check:checked")
                        .map(function () {
                            return this.value;
                        }).get();

                    if (!selected.length) {
                        frappe.msgprint(__("Select at least one invoice."));
                        return;
                    }

                    const existing = new Set(
                        (frm.doc.source_invoices || [])
                            .map(row => row.source_invoice)
                    );

                    const duplicates = selected.filter(name => existing.has(name));

                    if (duplicates.length) {
                        frappe.msgprint(
                            __("These invoices are already in this summary: {0}", [
                                duplicates.join(", ")
                            ])
                        );
                        return;
                    }

                    const import_selected_invoices = () => {
                        frappe.call({
                            method: "selvi_hospital.ip_bill_import.import_source_invoices",
                            args: {
                                summary_name: frm.doc.name,
                                invoice_names: selected
                            },
                            freeze: true,
                            freeze_message: __("Importing invoices..."),
                            callback(result) {
                                if (result.exc) return;

                                const importedCount = result.message?.imported_count;

                                if (importedCount !== selected.length) {
                                    frappe.msgprint(
                                        __("Import was not confirmed. Refresh the form and check the imported invoice rows.")
                                    );
                                    return;
                                }

                                dialog.hide();
                                frm.reload_doc().then(async () => {
                                    const roomAmt = flt(frm.doc.room_charges);
                                    const medAmt = 0;
                                    let changed = false;
                                    (frm.doc.items || []).forEach((row) => {
                                        if (row.item_code === "IP-ROOM-CHG" && flt(row.rate) !== roomAmt) {
                                            row.quantity = flt(row.quantity) || 1;
                                            row.rate = roomAmt;
                                            row.amount = flt(row.quantity) * roomAmt;
                                            changed = true;
                                        } else if (row.item_code === "IP-MED-CONS" && flt(row.rate) !== medAmt) {
                                            row.quantity = flt(row.quantity) || 1;
                                            row.rate = medAmt;
                                            row.amount = flt(row.quantity) * medAmt;
                                            changed = true;
                                        }
                                    });
                                    if (changed) {
                                        frm.refresh_field("items");
        if (frm.fields_dict.items && frm.fields_dict.items.grid) { frm.fields_dict.items.grid.refresh(); }
                                        await recalc_ip_items_total(frm);
                                        await frm.save();
                                    }
                                    frappe.show_alert({
                                        message: __("{0} source invoice(s) imported successfully.", [
                                            importedCount
                                        ]),
                                        indicator: "green"
                                    });
                                });
                            }
                        });
                    };

                    if (frm.is_new()) {
                        frm.save()
                            .then(() => {
                                if (!frm.doc.name) {
                                    frappe.msgprint(
                                        __("The IP Bill Summary could not be saved.")
                                    );
                                    return;
                                }
                                import_selected_invoices();
                            })
                            .catch(() => {});
                        return;
                    }

                    import_selected_invoices();
                }
            });

            dialog.fields_dict.invoice_list.$wrapper.html(`
                <div class="mb-3">
                    ${__("Select submitted invoices belonging to this admission.")}
                    ${__("Invoices already imported elsewhere are disabled.")}
                </div>
                <div style="overflow-x:auto">
                    <table class="table table-bordered">
                        <thead>
                            <tr>
                                <th>${__("Select")}</th>
                                <th>${__("Sales Invoice")}</th>
                                <th>${__("Posting Date")}</th>
                                <th class="text-right">${__("Total Including GST")}</th>
                                <th>${__("Import Status")}</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${rows || `<tr><td colspan="5">${__("No submitted invoices found.")}</td></tr>`}
                        </tbody>
                    </table>
                </div>
            `);

            dialog.show();
        }
    });
}


function is_locked_ip_charge_item(item_code) {
    return ["IP-ROOM-CHG"].includes((item_code || "").trim());
}

function sync_ip_item_rate_readonly(frm) {
    if (!frm || frm.doctype !== "IP Bill Summary") return;
    const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
    if (!grid) return;

    const rows = frm.doc.items || [];
    for (let i = 0; i < rows.length; i++) {
        const row = rows[i];
        const locked = is_locked_ip_charge_item(row.item_code);
        const grid_row = grid.grid_rows_by_docname && grid.grid_rows_by_docname[row.name];
        if (grid_row && grid_row.docfields) {
            for (let j = 0; j < grid_row.docfields.length; j++) {
                const df = grid_row.docfields[j];
                if (df.fieldname === "rate") {
                    df.read_only = locked ? 1 : 0;
                }
            }
        }
        if (grid_row && grid_row.columns && grid_row.columns.rate) {
            grid_row.toggle_editable("rate", !locked);
        }
    }
}

function recalc_ip_items_total(frm) {
    if (frm.doc.docstatus !== 0) return;
    let total = 0;
    (frm.doc.items || []).forEach((row) => {
        const qty = flt(row.quantity) || 1;
        row.quantity = qty;
        row.amount = qty * flt(row.rate);
        total += flt(row.amount);
    });
    frm.refresh_field("items");
        if (frm.fields_dict.items && frm.fields_dict.items.grid) { frm.fields_dict.items.grid.refresh(); }
    if (flt(frm.doc.total_charges) !== total) {
        frm.set_value("total_charges", total);
    } else {
        calculate_final_payable_amount(frm);
    }
}

frappe.ui.form.on("Inpatient Record Item", {
    item_code(frm, cdt, cdn) {
        if (frm.doctype !== "IP Bill Summary") return;
        const row = locals[cdt][cdn];
        if (!row) return;
        if (!row.quantity) row.quantity = 1;
        row.amount = flt(row.quantity) * flt(row.rate);
        recalc_ip_items_total(frm);
    },
    quantity(frm, cdt, cdn) {
        if (frm.doctype !== "IP Bill Summary") return;
        const row = locals[cdt][cdn];
        if (!row) return;
        row.amount = flt(row.quantity) * flt(row.rate);
        recalc_ip_items_total(frm);
    },
    rate(frm, cdt, cdn) {
        if (frm.doctype !== "IP Bill Summary") return;
        const row = locals[cdt][cdn];
        if (!row) return;
        if (is_locked_ip_charge_item(row.item_code)) {
            sync_ip_item_rate_readonly(frm);
            frappe.show_alert({
                message: __("Rate for {0} is locked in IP Bill Summary.", [row.item_code]),
                indicator: "orange"
            });
            recalc_ip_items_total(frm);
            return;
        }
        row.amount = (flt(row.quantity) || 1) * flt(row.rate);
        recalc_ip_items_total(frm);
    },
    items_remove(frm) {
        if (frm.doctype !== "IP Bill Summary") return;
        recalc_ip_items_total(frm);
    }
});


async function ensure_ip_default_items(frm) {
    if (frm.doc.docstatus !== 0 || frm.__ip_items_populating) return;
    if (frm.doc.items && frm.doc.items.length > 0) return;
    frm.__ip_items_populating = true;
    try {
        const r = await frappe.call({
            method: "selvi_hospital.ip_bill_summary.get_default_ip_charge_items",
            args: {
                inpatient_record: frm.doc.inpatient_record || null,
                room_charges: frm.doc.inpatient_record ? null : 0,
                medicines_consumables: frm.doc.inpatient_record ? null : 0
            }
        });
        if (!frm.doc.items || frm.doc.items.length === 0) {
            (r.message || []).forEach((row) => {
                const d = frm.add_child("items");
                Object.assign(d, row);
            });
            frm.refresh_field("items");
        if (frm.fields_dict.items && frm.fields_dict.items.grid) { frm.fields_dict.items.grid.refresh(); }
            recalc_ip_items_total(frm);
        }
    } finally {
        frm.__ip_items_populating = false;
    }
}

async function sync_ip_bill_summary_practitioner(frm) {
    if (!frm || !frm.doc || !frm.doc.inpatient_record) return;
    try {
        const ip = await frappe.db.get_value(
            "Inpatient Record",
            frm.doc.inpatient_record,
            ["primary_practitioner", "referring_practitioner", "admission_encounter"]
        );
        const ipData = ip?.message || {};
        let pracId = ipData.primary_practitioner || ipData.referring_practitioner || "";
        if (!pracId && ipData.admission_encounter) {
            const enc = await frappe.db.get_value("Patient Encounter", ipData.admission_encounter, "practitioner");
            pracId = enc?.message?.practitioner || "";
        }
        let pracName = "";
        if (pracId) {
            const hp = await frappe.db.get_value("Healthcare Practitioner", pracId, "practitioner_name");
            pracName = hp?.message?.practitioner_name || pracId;
        }
        if (frm.doc.custom_practitioner_name !== pracName) {
            await frm.set_value("custom_practitioner_name", pracName);
        }
    } catch (e) {
        console.error("Failed to sync practitioner name on IP Bill Summary:", e);
    }
}
