frappe.ui.form.on("Purchase Receipt Item", {
    batch_no: async function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];

        if (!row.batch_no) {
            return;
        }

        const response = await frappe.db.get_value(
            "Batch",
            row.batch_no,
            ["item", "custom_mrp", "expiry_date"]
        );

        const batch = response.message;

        if (!batch) {
            return;
        }

        if (batch.item !== row.item_code) {
            frappe.msgprint(
                __("Selected Batch does not belong to this Item.")
            );
            return;
        }

        await frappe.model.set_value(
            cdt, cdn, "custom_mrp", batch.custom_mrp || 0
        );

        await frappe.model.set_value(
            cdt, cdn, "custom_expdate", batch.expiry_date || null
        );
    }
});

// Available Stock - Purchase Receipt Item
async function update_purchase_receipt_item_stock(frm, cdt, cdn) {
    if (frm.doc.docstatus !== 0) return;
    const row = locals[cdt][cdn];

    if (!row || !row.item_code) return;

    const batch_no = row.batch_no;
    const warehouse = row.warehouse || frm.doc.set_warehouse;

    if (!batch_no || !warehouse) {
        await frappe.model.set_value(
            cdt, cdn, "custom_available_stock", 0
        );
        return;
    }

    try {
        const r = await frappe.call({
            method: "erpnext.stock.doctype.batch.batch.get_batch_qty",
            args: {
                batch_no: batch_no,
                warehouse: warehouse,
                item_code: row.item_code,
                posting_date: frm.doc.posting_date,
                posting_time: frm.doc.posting_time
            }
        });

        await frappe.model.set_value(
            cdt,
            cdn,
            "custom_available_stock",
            flt(r.message)
        );

    } catch (error) {
        console.error("Purchase Receipt batch stock lookup failed:", error);
    }
}

frappe.ui.form.on("Purchase Receipt", {
    refresh(frm) {
        (frm.doc.items || []).forEach(row => {
            update_purchase_receipt_item_stock(
                frm, row.doctype, row.name
            );
        });
    },

    set_warehouse(frm) {
        (frm.doc.items || []).forEach(row => {
            update_purchase_receipt_item_stock(
                frm, row.doctype, row.name
            );
        });
    }
});

frappe.ui.form.on("Purchase Receipt Item", {
    item_code(frm, cdt, cdn) {
        update_purchase_receipt_item_stock(frm, cdt, cdn);
    },

    warehouse(frm, cdt, cdn) {
        update_purchase_receipt_item_stock(frm, cdt, cdn);
    },

    batch_no(frm, cdt, cdn) {
        update_purchase_receipt_item_stock(frm, cdt, cdn);
    }
});

// Current Stock display above Purchase Receipt Items table
async function show_purchase_receipt_current_stock(frm, cdt, cdn) {
    const wrapper = frm.fields_dict.custom_current_stock_display?.$wrapper;

    if (!wrapper) return;

    const row = locals[cdt]?.[cdn];

    // Show Current Stock only on a new, unsaved Purchase Receipt
    // and only after an Item has been selected.
    if (!frm.is_new() || frm.doc.docstatus !== 0 || !row || !row.item_code) {
        frm.__current_stock_request_id =
            (frm.__current_stock_request_id || 0) + 1;
        wrapper.html("");
        return;
    }

    const request_id = (frm.__current_stock_request_id || 0) + 1;
    frm.__current_stock_request_id = request_id;

    const warehouse = row.warehouse || frm.doc.set_warehouse;

    if (!row.batch_no || !warehouse) {
        wrapper.html(`
            <div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;color:#c0392b;font-size:18px;font-weight:bold;padding:5px 8px;">Current Stock: <span>Select Batch No. and Warehouse</span></div>
        `);
        return;
    }

    wrapper.html(`
        <div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;color:#c0392b;font-size:18px;font-weight:bold;padding:5px 8px;">Current Stock: <span>Loading...</span></div>
    `);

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

        if (frm.__current_stock_request_id !== request_id) return;

        const stock = flt(r.message);

        wrapper.html(`
            <div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;color:#c0392b;font-size:20px;font-weight:bold;padding:5px 8px;">Current Stock: <span>${frappe.format(stock, {fieldtype: "Float"})}</span></div>
        `);

    } catch (error) {
        if (frm.__current_stock_request_id !== request_id) return;

        wrapper.html(`
            <div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;color:#c0392b;font-size:18px;font-weight:bold;padding:5px 8px;">Current Stock: <span>Unable to fetch</span></div>
        `);

        console.error("Current Stock lookup failed:", error);
    }
}

frappe.ui.form.on("Purchase Receipt", {
    refresh(frm) {
        const rows = frm.doc.items || [];
        const last_row = [...rows].reverse().find(row => row.item_code);

        if (last_row) {
            show_purchase_receipt_current_stock(
                frm, last_row.doctype, last_row.name
            );
        } else {
            frm.fields_dict.custom_current_stock_display?.$wrapper.html("");
        }
    },

    set_warehouse(frm) {
        const rows = frm.doc.items || [];
        const last_row = [...rows].reverse().find(row => row.item_code);

        if (last_row) {
            show_purchase_receipt_current_stock(
                frm, last_row.doctype, last_row.name
            );
        }
    }
});

frappe.ui.form.on("Purchase Receipt Item", {
    item_code(frm, cdt, cdn) {
        show_purchase_receipt_current_stock(frm, cdt, cdn);
    },

    batch_no(frm, cdt, cdn) {
        show_purchase_receipt_current_stock(frm, cdt, cdn);
    },

    warehouse(frm, cdt, cdn) {
        show_purchase_receipt_current_stock(frm, cdt, cdn);
    }
});


// Free item rule on Purchase Receipt: rate = 0 and no GST applied/calculated
function sinapse_update_pr_tax_visibility(frm) {
    const items = frm.doc.items || [];
    const has_items = items.some(r => r.item_code || cint(r.is_free_item));
    const all_free = has_items && items.every(r => cint(r.is_free_item));

    if (all_free && frm.doc.docstatus === 0) {
        if (frm.doc.taxes_and_charges) {
            frm.set_value("taxes_and_charges", "");
        }
        if ((frm.doc.taxes || []).length) {
            frm.clear_table("taxes");
            frm.refresh_field("taxes");
        }
    }

    const hide_tax = all_free ? 1 : 0;
    [
        "taxes_section",
        "taxes_and_charges",
        "taxes",
        "sec_tax_breakup",
        "other_charges_calculation",
        "taxes_and_charges_added",
        "taxes_and_charges_deducted",
        "total_taxes_and_charges",
        "base_taxes_and_charges_added",
        "base_taxes_and_charges_deducted",
        "base_total_taxes_and_charges",
    ].forEach((fn) => {
        if (frm.fields_dict[fn]) {
            frm.set_df_property(fn, "hidden", hide_tax);
        }
    });
}

function sinapse_zero_free_row(frm, cdt, cdn) {
    const row = locals[cdt]?.[cdn];
    if (!row) return;

    if (cint(row.is_free_item)) {
        row.rate = 0;
        row.price_list_rate = 0;
        row.amount = 0;
        row.base_rate = 0;
        row.base_amount = 0;
        row.item_tax_template = "";
        row.item_tax_rate = JSON.stringify({
            "Input CGST - SH": 0,
            "Input SGST - SH": 0
        });
        frm.refresh_field("items");
    }
    sinapse_update_pr_tax_visibility(frm);
}

frappe.ui.form.on("Purchase Receipt", {
    onload(frm) {
        sinapse_update_pr_tax_visibility(frm);
    },
    refresh(frm) {
        sinapse_update_pr_tax_visibility(frm);
    },
    before_save(frm) {
        (frm.doc.items || []).forEach((row) => {
            if (cint(row.is_free_item)) {
                row.rate = 0;
                row.price_list_rate = 0;
                row.amount = 0;
            }
        });
        sinapse_update_pr_tax_visibility(frm);
    }
});

frappe.ui.form.on("Purchase Receipt Item", {
    is_free_item(frm, cdt, cdn) {
        sinapse_zero_free_row(frm, cdt, cdn);
        setTimeout(() => sinapse_zero_free_row(frm, cdt, cdn), 250);
    },
    item_code(frm, cdt, cdn) {
        setTimeout(() => sinapse_zero_free_row(frm, cdt, cdn), 350);
    },
    rate(frm, cdt, cdn) {
        const row = locals[cdt]?.[cdn];
        if (row && cint(row.is_free_item) && flt(row.rate) !== 0) {
            sinapse_zero_free_row(frm, cdt, cdn);
        }
    },
    items_remove(frm) {
        sinapse_update_pr_tax_visibility(frm);
    }
});

// Flush focused custom_mrp input before Save so inline grid edits never revert to 0
frappe.ui.form.on("Purchase Receipt", {
    before_save(frm) {
        const active = document.activeElement;
        if (active && active.getAttribute && active.getAttribute("data-fieldname") === "custom_mrp") {
            const cdn = $(active).closest("[data-name]").attr("data-name");
            const val = flt($(active).val());
            if (cdn && locals["Purchase Receipt Item"] && locals["Purchase Receipt Item"][cdn]) {
                locals["Purchase Receipt Item"][cdn].custom_mrp = val;
            }
        }
    }
});
