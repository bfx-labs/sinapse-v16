async function update_advance_balance(frm) {
    let allocatedAdvance = 0;
    let fullAdvance = 0;
    const paymentEntries = new Set();

    for (const row of (frm.doc.advances || [])) {
        if (
            row.reference_type &&
            row.reference_name &&
            flt(row.allocated_amount) > 0
        ) {
            allocatedAdvance += flt(row.allocated_amount);

            if (row.reference_type === "Payment Entry") {
                paymentEntries.add(row.reference_name);
            }
        }
    }

    for (const paymentEntry of paymentEntries) {
        const result = await frappe.db.get_value(
            "Payment Entry",
            paymentEntry,
            "paid_amount"
        );
        fullAdvance += flt(result.message?.paid_amount);
    }

    const patientPayable = flt(frm.doc.patient_payable_amount);
    const advanceBalance = Math.max(fullAdvance - allocatedAdvance, 0);
    const patientBalance = Math.max(patientPayable - allocatedAdvance, 0);

    if (flt(frm.doc.custom_advance_amount) !== fullAdvance) {
        await frm.set_value("custom_advance_amount", fullAdvance);
    }

    if (flt(frm.doc.custom_advance_balance_amount) !== advanceBalance) {
        await frm.set_value("custom_advance_balance_amount", advanceBalance);
    }

    if (flt(frm.doc.custom_balance_amount) !== patientBalance) {
        await frm.set_value("custom_balance_amount", patientBalance);
    }
}
frappe.ui.form.on("Sales Invoice", {
    patient_payable_amount(frm) {
        update_advance_balance(frm);
    },
    advances_add(frm) {
        update_advance_balance(frm);
    },
    advances_remove(frm) {
        update_advance_balance(frm);
    },
    validate(frm) {
        update_advance_balance(frm);
    }
});

frappe.ui.form.on("Sales Invoice Advance", {
    allocated_amount(frm) {
        update_advance_balance(frm);
    },
    reference_name(frm) {
        update_advance_balance(frm);
    },
    reference_type(frm) {
        update_advance_balance(frm);
    }
});

async function sync_inpatient_practitioner(frm) {
    const inpatient = frm.doc.custom_inpatient_record;
    if (!inpatient) return;

    const result = await frappe.db.get_value(
        "Inpatient Record",
        inpatient,
        "primary_practitioner"
    );

    const practitioner = result.message?.primary_practitioner;
    if (!practitioner) return;

    await frm.set_value("ref_practitioner", practitioner);

    const practitioner_result = await frappe.db.get_value(
        "Healthcare Practitioner",
        practitioner,
        "practitioner_name"
    );

    const practitioner_name =
        practitioner_result.message?.practitioner_name;

    if (practitioner_name) {
        await frm.set_value("custom_doctor_name_", practitioner_name);
    }
}

frappe.ui.form.on("Sales Invoice", {
    custom_inpatient_record(frm) {
        sync_inpatient_practitioner(frm);
    }
});


// Fetch MRP and expiry from the selected Batch
function bind_sinapse_item_batch_queries(frm) {
    frm.set_query("item_code", "items", function (doc, cdt, cdn) {
        const row = locals[cdt]?.[cdn];
        return {
            query: "selvi_hospital.sales_invoice.sales_invoice_item_query",
            filters: {
                is_sales_item: 1,
                customer: doc.customer,
                has_variants: 0,
                warehouse: row?.warehouse || doc.set_warehouse,
                company: doc.company,
                posting_date: doc.posting_date,
                posting_time: doc.posting_time
            }
        };
    });

    frm.set_query("batch_no", "items", function (doc, cdt, cdn) {
        const row = locals[cdt]?.[cdn];
        return {
            query: "selvi_hospital.sales_invoice.sales_invoice_batch_query",
            filters: {
                item_code: row?.item_code,
                warehouse: row?.warehouse || doc.set_warehouse,
                company: doc.company,
                posting_date: doc.posting_date,
                posting_time: doc.posting_time
            }
        };
    });
}

frappe.ui.form.on("Sales Invoice Item", {
    batch_no: async function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];

        if (!row.batch_no || !row.item_code) return;

        const batchResponse = await frappe.db.get_value(
            "Batch",
            row.batch_no,
            ["item", "custom_mrp", "expiry_date"]
        );

        const batch = batchResponse.message;

        if (!batch) return;

        if (batch.item !== row.item_code) {
            frappe.msgprint(
                __("Selected Batch does not belong to this Item.")
            );
            return;
        }

        let rate = flt(batch.custom_mrp || 0);

        const itemResponse = await frappe.db.get_value(
            "Item",
            row.item_code,
            ["item_group", "stock_uom", "custom_no_of_qtypacks"]
        );

        const item = itemResponse.message;

        if (
            item &&
            ["Tablets", "CAPSULES"].includes(item.item_group) &&
            item.stock_uom === "Nos" &&
            flt(item.custom_no_of_qtypacks) > 0
        ) {
            const packingQty = flt(item.custom_no_of_qtypacks);
            const conversionFactor = flt(row.conversion_factor || 1);

            rate = rate * conversionFactor / packingQty;
        }

        await frappe.model.set_value(cdt, cdn, "custom_mrp", rate);
        await frappe.model.set_value(cdt, cdn, "price_list_rate", rate);
        await frappe.model.set_value(cdt, cdn, "rate", rate);

        await frappe.model.set_value(
            cdt, cdn, "custom_expiry_date",
            batch.expiry_date || null
        );
    }
});


// Item Master discount: draft invoices only.
// price_list_rate retains the original rate; rate is the discounted rate.
async function apply_op_ip_discount(frm, cdt, cdn) {
    if (frm.doc.docstatus !== 0) return;

    const rows = cdt && cdn
        ? [locals[cdt]?.[cdn]].filter(Boolean)
        : (frm.doc.items || []);

    for (const row of rows) {
        if (!row.item_code) continue;

        const itemCode = row.item_code;
        const requestId = (row.__item_discount_request || 0) + 1;
        row.__item_discount_request = requestId;

        const result = await frappe.db.get_value(
            "Item", itemCode, ["custom_discount"]
        );

        if (
            row.item_code !== itemCode ||
            row.__item_discount_request !== requestId
        ) return;

        const discount = Math.min(
            Math.max(flt(result.message?.custom_discount), 0), 100
        );

        // Preserve the original rate as the discount base.
        let grossRate = flt(row.price_list_rate);
        if (!grossRate) {
            grossRate = flt(row.rate);
            await frappe.model.set_value(
                row.doctype, row.name, "price_list_rate", grossRate
            );
        }

        const discountedRate = grossRate * (1 - discount / 100);

        await frappe.model.set_value(
            row.doctype, row.name, "discount_percentage", discount
        );
        await frappe.model.set_value(
            row.doctype, row.name, "rate", discountedRate
        );
    }

    if (frm.doc.docstatus !== 0) return;

    const grossTotal = (frm.doc.items || []).reduce(
        (sum, row) => sum + flt(row.price_list_rate) * flt(row.qty), 0
    );

    const netBeforeTax = (frm.doc.items || []).reduce(
        (sum, row) => sum + flt(row.rate) * flt(row.qty), 0
    );

    await frm.set_value("custom_gross_total", grossTotal);
    await frm.set_value(
        "custom_total_discount",
        Math.max(grossTotal - netBeforeTax, 0)
    );

    frm.refresh_field("items");
    frm.refresh_field("custom_gross_total");
    frm.refresh_field("custom_total_discount");
}

function configure_discount_display(frm) {
    const grid = frm.fields_dict.items?.grid;
    if (!grid) return;

    for (const field of [
        "amount", "discount_percentage", "discount_amount", "net_amount"
    ]) {
        grid.update_docfield_property(field, "hidden", 0);
        grid.update_docfield_property(field, "in_list_view", 1);
    }

    grid.update_docfield_property(
        "custom_discount_percentage", "hidden", 1
    );
    grid.update_docfield_property(
        "custom_discount_percentage", "in_list_view", 0
    );
    grid.update_docfield_property(
        "distributed_discount_amount", "hidden", 1
    );
    grid.update_docfield_property(
        "distributed_discount_amount", "in_list_view", 0
    );

    frm.set_df_property("custom_gross_total", "read_only", 1);
    frm.set_df_property("custom_total_discount", "read_only", 1);

    grid.refresh();
}

frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        configure_discount_display(frm);
        if (frm.doc.docstatus === 0 && frm.doc.items?.length) {
        }
    },
    custom_inpatient_record(frm) {
        apply_op_ip_discount(frm);
    },
    items_add(frm, cdt, cdn) {
        apply_op_ip_discount(frm, cdt, cdn);
    },
    before_save(frm) {
        return apply_op_ip_discount(frm);
    }
});

frappe.ui.form.on("Sales Invoice Item", {
    item_code(frm, cdt, cdn) {
        apply_op_ip_discount(frm, cdt, cdn);
    },
    price_list_rate(frm, cdt, cdn) {
        apply_op_ip_discount(frm, cdt, cdn);
    },
    qty(frm, cdt, cdn) {
        apply_op_ip_discount(frm, cdt, cdn);
    }
});

// Update Sales Invoice Stock column using the selected batch and warehouse
async function update_sales_invoice_batch_stock(frm, cdt, cdn) {
    const row = locals[cdt]?.[cdn];
    if (!row) return;

    const request_id = (row.__batch_stock_request_id || 0) + 1;
    row.__batch_stock_request_id = request_id;

    const warehouse = row.warehouse || frm.doc.set_warehouse;

    if (!row.item_code || !row.batch_no || !warehouse) {
        if (flt(row.custom_stock) !== 0) {
            row.custom_stock = 0;
            frm.refresh_field("items");
        }
        return;
    }

    try {
        const r = await frappe.call({
            method: "erpnext.stock.doctype.batch.batch.get_batch_qty",
            args: {
                batch_no: row.batch_no,
                warehouse: warehouse,
                item_code: row.item_code,
                posting_date: frm.doc.posting_date,
                posting_time: frm.doc.posting_time
            }
        });

        if (row.__batch_stock_request_id !== request_id) return;

        const stock = flt(r.message);

        if (flt(row.custom_stock) !== stock) {
            row.custom_stock = stock;
            frm.refresh_field("items");
        }

    } catch (error) {
        console.error("Sales Invoice batch stock lookup failed:", error);
    }
}

frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        (frm.doc.items || []).forEach(row => {
            update_sales_invoice_batch_stock(frm, row.doctype, row.name);
        });
    },

    set_warehouse(frm) {
        (frm.doc.items || []).forEach(row => {
            update_sales_invoice_batch_stock(frm, row.doctype, row.name);
        });
    }
});

frappe.ui.form.on("Sales Invoice Item", {
    item_code(frm, cdt, cdn) {
        const row = locals[cdt]?.[cdn];
        if (row && (row.batch_no || row.serial_and_batch_bundle)) {
            row.batch_no = "";
            row.serial_and_batch_bundle = "";
            frm.refresh_field("items");
        }
        update_sales_invoice_batch_stock(frm, cdt, cdn);
    },

    batch_no(frm, cdt, cdn) {
        update_sales_invoice_batch_stock(frm, cdt, cdn);
    },

    warehouse(frm, cdt, cdn) {
        const row = locals[cdt]?.[cdn];
        if (row && (row.batch_no || row.serial_and_batch_bundle)) {
            row.batch_no = "";
            row.serial_and_batch_bundle = "";
            frm.refresh_field("items");
        }
        update_sales_invoice_batch_stock(frm, cdt, cdn);
    }
});

// Update Sales Invoice Stock column using the selected batch and warehouse

// Automatically select the earliest-expiring batch with positive stock (FEFO)
async function set_first_available_sales_invoice_batch(frm, cdt, cdn) {
    const row = locals[cdt]?.[cdn];

    if (!row || !row.item_code || row.batch_no) return;

    const requestId = (row.__auto_batch_request_id || 0) + 1;
    row.__auto_batch_request_id = requestId;

    let warehouse = row.warehouse || frm.doc.set_warehouse;

    // If no warehouse is selected, find one with available stock
    // belonging to the current company.
    if (!warehouse) {
        const companyWarehouses = await frappe.db.get_list("Warehouse", {
            filters: {
                company: frm.doc.company,
                is_group: 0
            },
            fields: ["name"],
            page_length: 500
        });

        const warehouseNames = companyWarehouses.map(w => w.name);

        if (warehouseNames.length) {
            const bins = await frappe.db.get_list("Bin", {
                filters: {
                    item_code: row.item_code,
                    warehouse: ["in", warehouseNames],
                    actual_qty: [">", 0]
                },
                fields: ["warehouse", "actual_qty"],
                order_by: "actual_qty desc",
                page_length: 1
            });

            if (bins.length) {
                warehouse = bins[0].warehouse;
                row.warehouse = warehouse;
                if (!frm.__sinapse_bulk_importing) {
                    frm.refresh_field("items");
                }
            }
        }
    }

    if (!warehouse) {
        console.warn("No warehouse with available stock found for:", row.item_code);
        return;
    }

    row.__auto_batch_retry_count = 0;

    try {
        const itemResponse = await frappe.db.get_value(
            "Item",
            row.item_code,
            "has_batch_no"
        );

        if (row.__auto_batch_request_id !== requestId) return;
        if (!itemResponse.message?.has_batch_no) return;

        const response = await frappe.call({
            method: "erpnext.stock.doctype.serial_and_batch_bundle.serial_and_batch_bundle.get_auto_data",
            args: {
                item_code: row.item_code,
                warehouse: warehouse,
                company: frm.doc.company,
                posting_date: frm.doc.posting_date,
                posting_time: frm.doc.posting_time,
                has_batch_no: 1,
                based_on: "Expiry"
            }
        });

        if (row.__auto_batch_request_id !== requestId) return;
        if (row.batch_no) return;

        const batches = response.message || [];

        const availableBatches = batches.filter(
            batch => batch.batch_no && flt(batch.qty) > 0
        );

        const firstBatch = availableBatches[0];

        if (firstBatch) {
            await frappe.model.set_value(
                cdt,
                cdn,
                "batch_no",
                firstBatch.batch_no
            );
        }

    } catch (error) {
        console.error("Automatic FEFO batch selection failed:", error);
        frappe.msgprint(
            __("Unable to fetch available batches for {0}.", [row.item_code])
        );
    }
}

frappe.ui.form.on("Sales Invoice Item", {
    item_code(frm, cdt, cdn) {
        if (frm.__sinapse_bulk_importing) return;

        // Wait until ERPNext finishes populating dependent Item fields.
        setTimeout(() => {
            set_first_available_sales_invoice_batch(frm, cdt, cdn);
        }, 500);
    },

    warehouse(frm, cdt, cdn) {
        if (frm.__sinapse_bulk_importing) return;

        setTimeout(() => {
            set_first_available_sales_invoice_batch(frm, cdt, cdn);
        }, 300);
    }
});



// Current Stock display above Sales Invoice Items table


// Position Current Stock at the top-right edge of the Items table.
function position_current_stock_display(frm) {
    const stockField = frm.fields_dict.custom_current_stock_display;
    const itemsField = frm.fields_dict.items;

    if (!stockField || !itemsField) return;

    const grid = itemsField.$wrapper.find(".form-grid").first();
    if (!grid.length) return;

    stockField.$wrapper
        .detach()
        .css({
            width: "100%",
            margin: "0 0 4px 0",
            padding: "0"
        })
        .insertBefore(grid);
}

async function show_sales_invoice_current_stock(frm, cdt, cdn) {
    const wrapper = frm.fields_dict.custom_current_stock_display?.$wrapper;

    if (!wrapper) return;

    if (frm.doc.docstatus !== 0) {
        frm.__sales_current_stock_request_id =
            (frm.__sales_current_stock_request_id || 0) + 1;
        wrapper.empty().hide();
        return;
    }

    const row = locals[cdt]?.[cdn];

    const request_id = (frm.__sales_current_stock_request_id || 0) + 1;
    frm.__sales_current_stock_request_id = request_id;

    if (!row?.item_code) {
        wrapper.empty().hide();
        return;
    }

    frm.__sinapse_stock_item_cache = frm.__sinapse_stock_item_cache || {};
    let is_stock_item = frm.__sinapse_stock_item_cache[row.item_code];

    if (is_stock_item === undefined) {
        const item_res = await frappe.db.get_value("Item", row.item_code, "is_stock_item");
        if (frm.__sales_current_stock_request_id !== request_id) return;
        is_stock_item = cint(item_res?.message?.is_stock_item);
        frm.__sinapse_stock_item_cache[row.item_code] = is_stock_item;
    }

    if (!is_stock_item) {
        wrapper.empty().hide();
        return;
    }

    wrapper.show();
    position_current_stock_display(frm);

    const warehouse = row?.warehouse || frm.doc.set_warehouse;

    if (!row?.batch_no || !warehouse) {
        wrapper.html(`
            <div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;color:#c0392b;font-size:18px;font-weight:bold;padding:5px 8px;">
                Current Stock: <span>0</span>
            </div>
        `);
        return;
    }

    try {
        const r = await frappe.call({
            method: "erpnext.stock.doctype.batch.batch.get_batch_qty",
            args: {
                batch_no: row.batch_no,
                warehouse: warehouse,
                item_code: row.item_code,
                posting_date: frm.doc.posting_date,
                posting_time: frm.doc.posting_time
            }
        });

        if (frm.__sales_current_stock_request_id !== request_id) return;

        const qty = flt(r.message);

        wrapper.html(`
            <div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;color:#c0392b;font-size:18px;font-weight:bold;padding:5px 8px;">
                Current Stock: <span>${format_number(qty)}</span>
            </div>
        `);

    } catch (error) {
        if (frm.__sales_current_stock_request_id !== request_id) return;
        console.error("Sales Invoice batch stock lookup failed:", error);
        wrapper.html(`
            <div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;color:#c0392b;font-size:18px;font-weight:bold;padding:5px 8px;">
                Current Stock: <span>Unable to fetch</span>
            </div>
        `);
    }
}


frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        frm.fields_dict.items?.$wrapper.find("label.control-label").hide();

        const rows = frm.doc.items || [];
        const last_row = [...rows].reverse().find(row => row.item_code);

        if (last_row) {
            show_sales_invoice_current_stock(frm, last_row.doctype, last_row.name);
        } else {
            frm.fields_dict.custom_current_stock_display?.$wrapper.empty();
        }
    },

    set_warehouse(frm) {
        const rows = frm.doc.items || [];
        const last_row = [...rows].reverse().find(row => row.item_code);

        if (last_row) {
            show_sales_invoice_current_stock(frm, last_row.doctype, last_row.name);
        }
    }
});

frappe.ui.form.on("Sales Invoice Item", {
    item_code(frm, cdt, cdn) {
        show_sales_invoice_current_stock(frm, cdt, cdn);
    },

    batch_no(frm, cdt, cdn) {
        show_sales_invoice_current_stock(frm, cdt, cdn);
    },

    warehouse(frm, cdt, cdn) {
        show_sales_invoice_current_stock(frm, cdt, cdn);
    }
});


// Filter batch-tracked items by available stock in the selected warehouse.
frappe.ui.form.on("Sales Invoice", {
    onload(frm) {
        frm.__sinapse_stock_item_cache = {};
        bind_sinapse_item_batch_queries(frm);
    },
    refresh(frm) {
        frm.__sinapse_stock_item_cache = {};
        bind_sinapse_item_batch_queries(frm);
    }
});



// SINAPSE: Smooth automatic OP Charge + prescription import from linked Patient Encounter
async function sinapse_import_encounter_prescriptions(frm) {
    const encounter_name = frm.doc.custom_perscription;

    if (!encounter_name || frm.__sinapse_auto_import_started) return;
    if (frm.__sinapse_imported_encounter === encounter_name) return;
    if ((frm.doc.items || []).some(row => row.item_code)) return;

    frm.__sinapse_auto_import_started = true;
    frm.__sinapse_imported_encounter = encounter_name;
    frm.__sinapse_bulk_importing = true;

    try {
        const encounter_response = await frappe.call({
            method: "frappe.client.get",
            args: {
                doctype: "Patient Encounter",
                name: encounter_name
            }
        });

        const encounter = encounter_response.message;
        if (!encounter) throw new Error("Patient Encounter not found.");

        if (!frm.doc.patient && encounter.patient) {
            await frm.set_value("patient", encounter.patient);
        }

        if (!frm.doc.company && encounter.company) {
            await frm.set_value("company", encounter.company);
        }

        let customer = frm.doc.customer;

        if (!customer && encounter.patient) {
            const patient_response = await frappe.db.get_value(
                "Patient", encounter.patient, "customer"
            );
            customer = patient_response.message?.customer;

            if (customer) await frm.set_value("customer", customer);
        }

        if (!customer) {
            frappe.msgprint(
                __("Please link this Patient to a Customer before creating the invoice.")
            );
            return;
        }

        let op_charge_added = false;



        // 1. Auto-import unbilled OP Consultation Charge from the Encounter's linked Visit (Appointment)
        if (encounter.appointment) {
            const appt_response = await frappe.call({
                method: "frappe.client.get",
                args: {
                    doctype: "Patient Appointment",
                    name: encounter.appointment
                }
            });
            const appt = appt_response.message;

            if (appt && !cint(appt.invoiced)) {
                const pricing_res = await frappe.call({
                    method: "selvi_hospital.consultation_charge.get_appointment_billing_item_and_rate",
                    args: { doc: appt }
                });
                const pricing = pricing_res.message || {};

                if (pricing.service_item) {
                    const existing_empty = (frm.doc.items || []).find(r => !r.item_code);
                    const op_row = existing_empty || frappe.model.add_child(
                        frm.doc, "Sales Invoice Item", "items"
                    );
                    op_row.qty = 1;
                    op_row.reference_dt = "Patient Appointment";
                    op_row.reference_dn = appt.name;
                    if (pricing.practitioner_charge != null) {
                        op_row.rate = flt(pricing.practitioner_charge);
                    }
                    await frappe.model.set_value(
                        op_row.doctype, op_row.name, "item_code", pricing.service_item
                    );
                    await new Promise(resolve => setTimeout(resolve, 400));
                    op_charge_added = true;
                }
            }
        }

        // 2. Auto-import billable prescriptions from the Patient Encounter
        const response = await frappe.call({
            method: "healthcare.healthcare.utils.get_drugs_to_invoice",
            args: {
                encounter: encounter_name,
                customer: customer,
                link_customer: 0
            }
        });

        const prescriptions = response.message || [];

        if (!prescriptions.length && !op_charge_added) {
            frappe.msgprint(
                __("No billable OP charges or prescriptions found in Patient Encounter {0}.",
                    [encounter_name])
            );
            return;
        }

        const imported_drug_codes = [];

        for (const prescription of prescriptions) {
            const empty_rx_row = (frm.doc.items || []).find(r => !r.item_code);
            const row = empty_rx_row || frappe.model.add_child(
                frm.doc, "Sales Invoice Item", "items"
            );

            if (prescription.quantity != null) {
                row.qty = flt(prescription.quantity);
            }
            if (prescription.description) {
                row.description = prescription.description;
            }
            if (prescription.reference_name) {
                row.reference_dn = prescription.reference_name;
            }
            if (prescription.reference_type) {
                row.reference_dt = prescription.reference_type;
            }
            if (prescription.rate != null) {
                row.rate = flt(prescription.rate);
            }

            row.use_serial_batch_fields = 1;

            await frappe.model.set_value(
                row.doctype, row.name, "item_code",
                prescription.drug_code
            );
            await new Promise(resolve => setTimeout(resolve, 350));
            imported_drug_codes.push(prescription.drug_code);
        }

        if (imported_drug_codes.length) {
            await new Promise(resolve => setTimeout(resolve, 500));
            for (const row of (frm.doc.items || [])) {
                if (row.item_code && imported_drug_codes.includes(row.item_code)) {
                    await set_first_available_sales_invoice_batch(
                        frm, row.doctype, row.name
                    );
                }
            }
        }

        frm.__sinapse_bulk_importing = false;
        frm.refresh_field("items");

        frappe.show_alert({
            message: __("Imported OP charges and prescriptions from {0}", [encounter_name]),
            indicator: "green"
        });

    } catch (error) {
        frm.__sinapse_auto_import_started = false;
        frm.__sinapse_imported_encounter = null;
        console.error("Sinapse encounter import failed:", error);
        frappe.msgprint(
            __("Encounter import failed. Please share the browser console error.")
        );
    } finally {
        frm.__sinapse_bulk_importing = false;
    }
}

frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        if (
            frm.is_new() &&
            frm.doc.docstatus === 0 &&
            frm.doc.custom_perscription
        ) {
            sinapse_import_encounter_prescriptions(frm);
        }
    }
});

frappe.ui.form.on("Sales Invoice", {
    custom_perscription(frm) {
        if (
            frm.doc.docstatus === 0 &&
            frm.doc.custom_perscription &&
            frm.__sinapse_imported_encounter !== frm.doc.custom_perscription
        ) {
            frm.__sinapse_auto_import_started = false;
            sinapse_import_encounter_prescriptions(frm);
        }
    }
});


// Show Current Stock only for new and draft Sales Invoices.
frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        if (!frm.fields_dict.items) return;

        const hide_stock = frm.doc.docstatus === 1 ||
                           frm.doc.docstatus === 2;

        frm.fields_dict.items.grid.update_docfield_property(
            "custom_stock",
            "hidden",
            hide_stock ? 1 : 0
        );

        frm.refresh_field("items");
    }
});

// Exclude GST from Sales Invoice calculations (GST is already included in MRP).
function sinapse_clear_sales_invoice_gst(frm) {
    if (frm.doc.docstatus !== 0) return;

    const is_gst_text = (val) => /CGST|SGST|IGST|GST/i.test(String(val || ""));

    for (const row of (frm.doc.items || [])) {
        if (row.item_tax_template) {
            row.item_tax_template = "";
        }
        if (row.item_tax_rate && row.item_tax_rate !== "{}") {
            row.item_tax_rate = "{}";
        }
    }

    if (frm.doc.taxes && frm.doc.taxes.length) {
        const non_gst_taxes = frm.doc.taxes.filter(
            (t) => !is_gst_text(t.account_head) && !is_gst_text(t.description)
        );
        if (non_gst_taxes.length !== frm.doc.taxes.length) {
            frm.doc.taxes = non_gst_taxes;
            frm.refresh_field("taxes");
        }
    }

    if (is_gst_text(frm.doc.taxes_and_charges)) {
        frm.doc.taxes_and_charges = "";
        frm.refresh_field("taxes_and_charges");
    }

    if (locals["Item Wise Tax Detail"]) {
        for (const d of (frm.doc.item_wise_tax_details || [])) {
            if (d.name && locals["Item Wise Tax Detail"][d.name]) {
                delete locals["Item Wise Tax Detail"][d.name];
            }
        }
    }
    frm.doc.item_wise_tax_details = [];
    frm.doc.total_taxes_and_charges = 0;
    frm.doc.base_total_taxes_and_charges = 0;
}

frappe.ui.form.on("Sales Invoice", {
    onload(frm) {
        sinapse_clear_sales_invoice_gst(frm);
    },
    refresh(frm) {
        sinapse_clear_sales_invoice_gst(frm);
    }
});

frappe.ui.form.on("Sales Invoice Item", {
    item_code(frm) {
        setTimeout(() => sinapse_clear_sales_invoice_gst(frm), 300);
    }
});

// Enforce global Sales Invoice Item grid column layout with sticky Item column for all users
function sinapse_enforce_sales_invoice_grid(frm) {
    if (!frm.fields_dict.items || !frm.fields_dict.items.grid) return;

    const desired = [
        { fieldname: "item_code", columns: 2, sticky: 1 },
        { fieldname: "qty", columns: 1, sticky: 0 },
        { fieldname: "price_list_rate", columns: 1, sticky: 0 },
        { fieldname: "custom_expiry_date", columns: 1, sticky: 0 },
        { fieldname: "batch_no", columns: 1, sticky: 0 },
        { fieldname: "rate", columns: 1, sticky: 0 },
        { fieldname: "custom_stock", columns: 1, sticky: 0 },
        { fieldname: "custom_cgst_", columns: 1, sticky: 0 },
        { fieldname: "custom_sgst_", columns: 1, sticky: 0 },
        { fieldname: "amount", columns: 1, sticky: 0 },
        { fieldname: "discount_percentage", columns: 1, sticky: 0 },
        { fieldname: "net_amount", columns: 1, sticky: 0 },
    ];

    const current =
        frappe.model.user_settings?.["Sales Invoice"]?.GridView?.["Sales Invoice Item"];

    const matches =
        Array.isArray(current) &&
        current.length === desired.length &&
        desired.every(
            (col, idx) =>
                current[idx] &&
                current[idx].fieldname === col.fieldname &&
                cint(current[idx].columns) === col.columns &&
                cint(current[idx].sticky) === col.sticky
        );

    if (!matches) {
        frappe.model.user_settings.save("Sales Invoice", "GridView", {
            "Sales Invoice Item": desired,
        });
        // Disabled: causes duplicate header rows in Frappe v16
        // frm.fields_dict.items.grid.setup_user_defined_columns();
        frm.fields_dict.items.grid.refresh();
    }
}

frappe.ui.form.on("Sales Invoice", {
    onload(frm) {
        sinapse_enforce_sales_invoice_grid(frm);
    },
    refresh(frm) {
        sinapse_enforce_sales_invoice_grid(frm);
    },
});

// Lock patient & practitioner header fields when Sales Invoice is fetched from a Visit Entry or Patient Encounter
function sinapse_toggle_visit_encounter_readonly(frm) {
    const is_from_visit_or_encounter = Boolean(
        frm.doc.custom_patient_appointment ||
        frm.doc.custom_perscription ||
        (frm.doc.items || []).some(
            (row) =>
                row.reference_dt === "Patient Appointment" ||
                row.reference_dt === "Patient Encounter"
        )
    );

    const header_fields = [
        "customer",
        "patient",
        "custom_patient_age",
        "custom_patient_sex",
        "ref_practitioner",
        "custom_doctor_name_",
    ];

    header_fields.forEach((fieldname) => {
        if (frm.fields_dict[fieldname]) {
            frm.set_df_property(
                fieldname,
                "read_only",
                is_from_visit_or_encounter ? 1 : 0
            );
        }
    });
}

frappe.ui.form.on("Sales Invoice", {
    onload(frm) {
        sinapse_toggle_visit_encounter_readonly(frm);
    },
    refresh(frm) {
        sinapse_toggle_visit_encounter_readonly(frm);
    },
    custom_patient_appointment(frm) {
        sinapse_toggle_visit_encounter_readonly(frm);
    },
    custom_perscription(frm) {
        sinapse_toggle_visit_encounter_readonly(frm);
    },
});

// SINAPSE: Smooth automatic OP Charge import from linked Visit Entry (Patient Appointment)
async function sinapse_import_appointment_charge(frm) {
    const appointment_name = frm.doc.custom_patient_appointment;

    if (!appointment_name || frm.doc.custom_perscription) return;
    if (frm.__sinapse_appt_import_started) return;
    if (frm.__sinapse_imported_appointment === appointment_name) return;
    if ((frm.doc.items || []).some(row => row.item_code)) return;

    frm.__sinapse_appt_import_started = true;
    frm.__sinapse_imported_appointment = appointment_name;
    frm.__sinapse_bulk_importing = true;

    try {
        const appt_response = await frappe.call({
            method: "frappe.client.get",
            args: {
                doctype: "Patient Appointment",
                name: appointment_name
            }
        });

        const appt = appt_response.message;
        if (!appt) throw new Error("Patient Appointment not found.");

        if (!frm.doc.patient && appt.patient) {
            await frm.set_value("patient", appt.patient);
        }

        if (!frm.doc.company && appt.company) {
            await frm.set_value("company", appt.company);
        }

        if (!frm.doc.ref_practitioner && appt.practitioner) {
            await frm.set_value("ref_practitioner", appt.practitioner);
        }

        let customer = frm.doc.customer;
        if (!customer && appt.patient) {
            const patient_response = await frappe.db.get_value(
                "Patient", appt.patient, "customer"
            );
            customer = patient_response.message?.customer;
            if (customer) await frm.set_value("customer", customer);
        }

        if (cint(appt.invoiced)) {
            frappe.msgprint(
                __("Visit Entry {0} is already invoiced.", [appointment_name])
            );
            return;
        }

        const pricing_res = await frappe.call({
            method: "selvi_hospital.consultation_charge.get_appointment_billing_item_and_rate",
            args: { doc: appt }
        });
        const pricing = pricing_res.message || {};

        if (!pricing.service_item) {
            frappe.msgprint(
                __("No consultation billing item configured for Visit Entry {0}.", [appointment_name])
            );
            return;
        }

        const existing_empty = (frm.doc.items || []).find(r => !r.item_code);
        const op_row = existing_empty || frappe.model.add_child(
            frm.doc, "Sales Invoice Item", "items"
        );
        op_row.qty = 1;
        op_row.reference_dt = "Patient Appointment";
        op_row.reference_dn = appt.name;
        if (pricing.practitioner_charge != null) {
            op_row.rate = flt(pricing.practitioner_charge);
        }
        await frappe.model.set_value(
            op_row.doctype, op_row.name, "item_code", pricing.service_item
        );
        await new Promise(resolve => setTimeout(resolve, 400));

        frm.__sinapse_bulk_importing = false;
        frm.refresh_field("items");
        sinapse_toggle_visit_encounter_readonly(frm);

        frappe.show_alert({
            message: __("Imported OP charge from Visit Entry {0}", [appointment_name]),
            indicator: "green"
        });
    } catch (error) {
        frm.__sinapse_appt_import_started = false;
        frm.__sinapse_imported_appointment = null;
        console.error("Sinapse appointment import failed:", error);
        frappe.msgprint(
            __("Visit Entry OP charge import failed. Please check the browser console.")
        );
    } finally {
        frm.__sinapse_bulk_importing = false;
    }
}

frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        if (
            frm.is_new() &&
            frm.doc.docstatus === 0 &&
            frm.doc.custom_patient_appointment &&
            !frm.doc.custom_perscription
        ) {
            sinapse_import_appointment_charge(frm);
        }
    },
    custom_patient_appointment(frm) {
        if (
            frm.doc.docstatus === 0 &&
            frm.doc.custom_patient_appointment &&
            !frm.doc.custom_perscription &&
            frm.__sinapse_imported_appointment !== frm.doc.custom_patient_appointment
        ) {
            frm.__sinapse_appt_import_started = false;
            sinapse_import_appointment_charge(frm);
        }
    }
});

// Preserve manually entered custom_mrp on Save (even if Save is clicked while still focused in cell)
function sinapse_flush_active_mrp_cell(frm) {
    const active = document.activeElement;
    if (active && active.getAttribute && active.getAttribute("data-fieldname") === "custom_mrp") {
        const $row = $(active).closest("[data-name]");
        const cdn = $row.attr("data-name");
        const val = flt($(active).val());
        if (cdn && locals["Sales Invoice Item"] && locals["Sales Invoice Item"][cdn]) {
            locals["Sales Invoice Item"][cdn].custom_mrp = val;
        }
    }
    for (const row of (frm.doc.items || [])) {
        const mrp = flt(row.custom_mrp);
        if (mrp > 0 && flt(row.price_list_rate) <= 0) {
            row.price_list_rate = mrp;
            if (flt(row.rate) <= 0) {
                const disc = flt(row.discount_percentage);
                row.rate = disc > 0 ? mrp * (1 - disc / 100) : mrp;
            }
        }
    }
}

frappe.ui.form.on("Sales Invoice", {
    before_save(frm) {
        sinapse_flush_active_mrp_cell(frm);
    }
});

frappe.ui.form.on("Sales Invoice Item", {
    custom_mrp(frm, cdt, cdn) {
        const row = locals[cdt]?.[cdn];
        if (!row) return;
        const mrp = flt(row.custom_mrp);
        if (mrp > 0) {
            row.price_list_rate = mrp;
            const disc = flt(row.discount_percentage);
            row.rate = disc > 0 ? mrp * (1 - disc / 100) : mrp;
            frm.refresh_field("items");
        }
    }
});

// --- GET PENDING SERVICE REQUESTS & LAB TESTS ---
frappe.ui.form.on("Sales Invoice", {
	refresh(frm) {
		if (!frm.is_new() || !frm.doc.patient) return;
		frm.add_custom_button(__("Pending Services & Labs"), async () => {
			const r = await frappe.call({
				method: "selvi_hospital.inpatient_filters.get_pending_service_requests_and_labs",
				args: { patient: frm.doc.patient }
			});
			const rows = (r && r.message) || [];
			if (!rows.length) {
				frappe.msgprint(__("No pending Service Requests or uninvoiced Lab Tests found for this patient."));
				return;
			}
			for (const row of rows) {
				const child = frm.add_child("items");
				await frappe.model.set_value(child.doctype, child.name, "item_code", row.item_code);
				await frappe.model.set_value(child.doctype, child.name, "qty", row.qty);
				if (row.reference_dt && row.reference_dn) {
					await frappe.model.set_value(child.doctype, child.name, "reference_dt", row.reference_dt);
					await frappe.model.set_value(child.doctype, child.name, "reference_dn", row.reference_dn);
				}
			}
			frm.refresh_field("items");
		}, __("Get Items From"));
	}
});

// For inpatient bills, show Inpatient Record ID and hide/clear Patient Appointment ID
frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        selvi_toggle_ip_vs_appointment(frm);
    },
    custom_inpatient_record(frm) {
        selvi_toggle_ip_vs_appointment(frm);
    },
});

function selvi_toggle_ip_vs_appointment(frm) {
    const is_ip = Boolean(frm.doc.custom_inpatient_record);
    frm.toggle_display("custom_patient_appointment", !is_ip);
    frm.toggle_display("custom_inpatient_record", true);
    if (is_ip && frm.doc.custom_patient_appointment) {
        frm.set_value("custom_patient_appointment", "");
    }
}

// IP Sales Invoice cleanup: hide unused IP Bill Summary / Day Care fields and auto-fill Room Number
frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        selvi_apply_ip_data_visibility(frm);
        selvi_fetch_room_number_from_ip(frm);
    },
    custom_inpatient_record(frm) {
        selvi_apply_ip_data_visibility(frm);
        selvi_fetch_room_number_from_ip(frm);
    },
});

function selvi_apply_ip_data_visibility(frm) {
    const is_ip = Boolean(frm.doc.custom_inpatient_record);

    // Always show Inpatient Record and Room Number when IP bill
    if (frm.fields_dict.custom_inpatient_record) {
        frm.toggle_display("custom_inpatient_record", true);
    }

    // Hide IP Bill Summary unless it has a value
    if (frm.fields_dict.custom_ip_bill_summary) {
        frm.toggle_display("custom_ip_bill_summary", Boolean(frm.doc.custom_ip_bill_summary));
    }

    // Hide Day Care unless it has a value
    if (frm.fields_dict.custom_day_care) {
        frm.toggle_display("custom_day_care", Boolean(frm.doc.custom_day_care));
    }

    // Keep Room Number visible on IP bills
    if (frm.fields_dict.custom_room_number) {
        frm.toggle_display("custom_room_number", is_ip || Boolean(frm.doc.custom_room_number));
    }
}

async function selvi_fetch_room_number_from_ip(frm) {
    const ip_name = frm.doc.custom_inpatient_record;
    if (!ip_name || frm.doc.custom_room_number) return;

    const r = await frappe.call({
        method: "frappe.client.get",
        args: { doctype: "Inpatient Record", name: ip_name },
    });
    const occ = (r.message && r.message.inpatient_occupancies) || [];
    if (!occ.length) return;

    // Pick the active occupancy (left == 0) or fall back to the latest row
    const active = occ.find((o) => !o.left) || occ[occ.length - 1];
    if (active && active.service_unit) {
        frm.set_value("custom_room_number", active.service_unit);
    }
}
