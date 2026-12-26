frappe.ui.form.on("Medicine Return", {
    setup(frm) {
        frm.set_query("refund_account", () => ({
            filters: {
                company: frm.doc.company,
                is_group: 0
            }
        }));

        const batch_query = (doc, cdt, cdn) => {
            const row = locals[cdt][cdn];

            if (!row || !row.item_code) {
                return {
                    filters: {
                        name: ["in", []]
                    }
                };
            }

            return {
                query: "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.get_medicine_return_batch_query",
                filters: {
                    item_code: row.item_code,
                    warehouse: "Pharmacy - SH",
                    posting_date: doc.return_date || frappe.datetime.nowdate()
                }
            };
        };

        frm.set_query("batch_no", "items", batch_query);
    },

    refresh(frm) {
        const batch_query = (doc, cdt, cdn) => {
            const row = locals[cdt][cdn];

            if (!row || !row.item_code) {
                return {
                    filters: {
                        name: ["in", []]
                    }
                };
            }

            return {
                query: "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.get_medicine_return_batch_query",
                filters: {
                    item_code: row.item_code,
                    warehouse: "Pharmacy - SH",
                    posting_date: doc.return_date || frappe.datetime.nowdate()
                }
            };
        };

        frm.set_query("batch_no", "items", batch_query);
        calculate_total_refund(frm);
    },

    company(frm) {
        frm.set_value("refund_account", "");
    },

    items_add(frm) {
        calculate_total_refund(frm);
    },

    items_remove(frm) {
        calculate_total_refund(frm);
    }
});

frappe.ui.form.on("Medicine Return Item", {
    async item_code(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        const code = row.item_code;

        await frappe.model.set_value(cdt, cdn, {
            batch_no: "",
            expiry_date: "",
            mrp: 0,
            refund_amount: 0,
            valuation_rate: 0,
            serial_and_batch_bundle: "",
            warehouse: "Pharmacy - SH"
        });

        await frm.set_value("available_stock", 0);
        if (!code) return;

        frm._stock_lookup_item = code;

        const item = await frappe.db.get_doc("Item", code);
        if (locals[cdt][cdn].item_code !== code) return;

        row.has_batch_no = item.has_batch_no;
        row.has_serial_no = item.has_serial_no;

        const isTablet = item.item_group === "Tablets" && item.stock_uom === "Nos";

        await frappe.model.set_value(cdt, cdn, {
            item_name: item.item_name,
            item_group: item.item_group,
            stock_uom: item.stock_uom,
            uom: item.stock_uom,
            conversion_factor: 1,
            stock_qty: flt(row.qty),
            valuation_rate: flt(item.valuation_rate)
        });

        frm.fields_dict.items.grid.update_docfield_property(
            "uom", "read_only", isTablet ? 1 : 0
        );

        const batch_result = await frappe.call({
            method: "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.get_medicine_return_batches",
            args: {
                item_code: code,
                warehouse: "Pharmacy - SH",
                posting_date: frm.doc.return_date || frappe.datetime.nowdate()
            }
        });

        if (frm._stock_lookup_item === code) {
            frm._medicine_return_batches = batch_result.message || [];

            if (item.has_batch_no) {
                await frm.set_value("available_stock", 0);
            } else {
                const stock_result = await frappe.db.get_value(
                    "Bin",
                    {
                        item_code: code,
                        warehouse: "Pharmacy - SH"
                    },
                    "actual_qty"
                );

                await frm.set_value(
                    "available_stock",
                    flt(stock_result.message?.actual_qty)
                );
            }
        }

        if (!item.has_batch_no && !item.has_serial_no) {
            const result = await frappe.db.get_value(
                "Item Price",
                {
                    item_code: code,
                    price_list: "Standard Selling"
                },
                "price_list_rate"
            );

            const mrp = flt(result.message?.price_list_rate);
            await frappe.model.set_value(cdt, cdn, {
                mrp,
                expiry_date: item.end_of_life || ""
            });

            calculate_row_refund(frm, cdt, cdn);
        }
    },

    pick_serial_and_batch(frm, cdt, cdn) {
        const row = locals[cdt][cdn];

        if (!row.item_code) {
            frappe.msgprint("Select a medicine first.");
            return;
        }

        if (!row.warehouse) {
            frappe.msgprint("Select a warehouse first.");
            return;
        }

        if (!row.has_batch_no && !row.has_serial_no) {
            frappe.msgprint("This item does not require batch or serial selection.");
            return;
        }

        row.type_of_transaction = "Inward";
        row.title = __("Select Batch No");

        new erpnext.SerialBatchPackageSelector(frm, row, async (result) => {
            if (!result) return;

            const entries = await frappe.db.get_list(
                "Serial and Batch Entry",
                {
                    filters: { parent: result.name },
                    fields: ["batch_no"],
                    limit: 100
                }
            );

            const batches = [...new Set(
                (entries || []).map(e => e.batch_no).filter(Boolean)
            )];

            if (batches.length > 1) {
                frappe.msgprint(
                    "Select one batch per return row. Add another row for another batch."
                );
                return;
            }

            if (batches.length === 1) {
                const batch = await frappe.db.get_value(
                    "Batch",
                    batches[0],
                    ["expiry_date", "custom_mrp"]
                );

                const individualMRP = await get_individual_medicine_mrp(
                    row.item_code,
                    batch.message?.custom_mrp
                );

                await frappe.model.set_value(cdt, cdn, {
                    batch_no: batches[0],
                    expiry_date: batch.message?.expiry_date || "",
                    mrp: individualMRP,
                    qty: Math.abs(flt(result.total_qty)),
                    serial_and_batch_bundle: result.name
                });
            } else {
                await frappe.model.set_value(cdt, cdn, {
                    qty: Math.abs(flt(result.total_qty)),
                    serial_and_batch_bundle: result.name
                });
            }

            calculate_row_refund(frm, cdt, cdn);
        });
    },

    batch_no: async function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row.batch_no || !row.item_code) return;

        const selectedBatchNo = row.batch_no;
        const selectedItemCode = row.item_code;

        let batchInfo = (frm._medicine_return_batches || []).find(
            b => b.name === selectedBatchNo
        );

        if (!batchInfo) {
            const batchResult = await frappe.call({
                method: "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.get_medicine_return_batches",
                args: {
                    item_code: selectedItemCode,
                    warehouse: row.warehouse || "Pharmacy - SH",
                    posting_date: frm.doc.return_date || frappe.datetime.nowdate()
                }
            });

            batchInfo = (batchResult.message || []).find(
                b => b.name === selectedBatchNo
            );
        }

        if (
            locals[cdt][cdn].batch_no !== selectedBatchNo ||
            locals[cdt][cdn].item_code !== selectedItemCode
        ) return;

        const batch = await frappe.db.get_doc("Batch", selectedBatchNo);
        const availableQty = flt(batchInfo?.available_qty);

        const individualMRP = await get_individual_medicine_mrp(
            row.item_code,
            batch.custom_mrp
        );

        const item = await frappe.db.get_doc("Item", row.item_code);

        const selectedUOM =
            item.item_group === "Tablets" && item.stock_uom === "Nos"
                ? "Nos"
                : (row.uom || item.stock_uom);

        const selectedUOMRow = (item.uoms || []).find(
            u => u.uom === selectedUOM
        );

        const conversionFactor =
            selectedUOM === item.stock_uom
                ? 1
                : flt(selectedUOMRow?.conversion_factor || 0);

        if (conversionFactor <= 0) {
            frappe.msgprint("No valid UOM conversion found for this item.");
            return;
        }

        await frappe.model.set_value(cdt, cdn, {
            expiry_date: batch.expiry_date || "",
            mrp: individualMRP,
            custom_available_stock: availableQty,
            uom: selectedUOM,
            conversion_factor: conversionFactor,
            stock_uom: item.stock_uom,
            stock_qty: flt(row.qty) * conversionFactor
        });

        await frm.set_value("available_stock", availableQty);

        // Reapply individual MRP after other batch handlers finish.
        setTimeout(async () => {
            const current = locals[cdt][cdn];
            if (current.batch_no !== row.batch_no || current.item_code !== row.item_code) return;

            const latestBatch = await frappe.db.get_doc("Batch", current.batch_no);
            const finalMRP = await get_individual_medicine_mrp(
                current.item_code,
                latestBatch.custom_mrp
            );

            await frappe.model.set_value(cdt, cdn, "mrp", finalMRP);
            calculate_row_refund(frm, cdt, cdn);
        }, 500);

        calculate_row_refund(frm, cdt, cdn);
    },

    mrp(frm, cdt, cdn) {
        calculate_row_refund(frm, cdt, cdn);
    },

    qty(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        frappe.model.set_value(
            cdt, cdn, "stock_qty",
            flt(row.qty) * flt(row.conversion_factor || 1)
        );
        calculate_row_refund(frm, cdt, cdn);
    },

    uom: async function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row.item_code || !row.uom) return;

        const item = await frappe.db.get_doc("Item", row.item_code);

        if (item.item_group === "Tablets" && item.stock_uom === "Nos") {
            await frappe.model.set_value(cdt, cdn, {
                uom: "Nos",
                conversion_factor: 1,
                stock_qty: flt(row.qty)
            });
            return;
        }

        const selected = (item.uoms || []).find(u => u.uom === row.uom);
        const factor = row.uom === item.stock_uom
            ? 1
            : flt(selected?.conversion_factor || 0);

        if (factor <= 0) {
            frappe.msgprint("No valid UOM conversion found for this item.");
            return;
        }

        await frappe.model.set_value(cdt, cdn, {
            conversion_factor: factor,
            stock_qty: flt(row.qty) * factor
        });
    }
});

async function get_individual_medicine_mrp(item_code, batch_mrp) {
    const item = await frappe.db.get_doc("Item", item_code);
    const mrp = flt(batch_mrp || 0);
    const pack_qty = flt(item.custom_no_of_qtypacks);

    if (
        item.item_group === "Tablets" &&
        item.stock_uom === "Nos" &&
        pack_qty > 0
    ) {
        return mrp / pack_qty;
    }

    return mrp;
}

function calculate_row_refund(frm, cdt, cdn) {
    const row = locals[cdt][cdn];
    frappe.model.set_value(
        cdt, cdn, "refund_amount",
        flt(row.mrp) * flt(row.qty)
    );
    calculate_total_refund(frm);
}

function calculate_total_refund(frm) {
    const total = (frm.doc.items || []).reduce(
        (sum, row) => sum + flt(row.refund_amount), 0
    );
    frm.set_value("total_refund", total);
}

// Populate Medicine Return from Sales Invoice shortcut or original_purchase_reference
async function populate_medicine_return_items(frm, info) {
    if (!info || !info.valid) return;

    frm.__populating_from_si = true;
    try {
        await frm.set_value("company", info.company || "Selvi Hospital");
        if (info.original_purchase_reference || info.sales_invoice) {
            await frm.set_value("original_purchase_reference", info.original_purchase_reference || info.sales_invoice);
        }
        if (info.patient) {
            await frm.set_value("patient", info.patient);
        }
        if (info.patient_name) {
            await frm.set_value("patient_name", info.patient_name);
        }
        if (info.mobile_number) {
            await frm.set_value("mobile_number", info.mobile_number);
        }
        if (info.facility_type) {
            await frm.set_value("facility_type", info.facility_type);
        }
        if (info.refund_mode) {
            await frm.set_value("refund_mode", info.refund_mode);
        }
        if (info.refund_account) {
            await frm.set_value("refund_account", info.refund_account);
        }
        if (info.remarks) {
            await frm.set_value("remarks", info.remarks);
        }
        if (info.available_stock !== undefined) {
            await frm.set_value("available_stock", flt(info.available_stock));
        }

        frm.clear_table("items");
        (info.items || []).forEach((d) => {
            frm.add_child("items", {
                item_code: d.item_code,
                item_name: d.item_name,
                item_group: d.item_group,
                stock_uom: d.stock_uom,
                uom: d.uom,
                conversion_factor: d.conversion_factor,
                batch_no: d.batch_no,
                expiry_date: d.expiry_date,
                mrp: d.mrp,
                qty: d.qty,
                stock_qty: d.stock_qty,
                custom_available_stock: flt(d.custom_available_stock),
                valuation_rate: flt(d.valuation_rate),
                refund_amount: flt(d.refund_amount || (flt(d.mrp) * flt(d.qty)))
            });
        });

        frm.refresh_field("items");

        const gross = (frm.doc.items || []).reduce((s, r) => s + flt(r.refund_amount), 0);
        const disc_pct = (frm.doc.facility_type || "Hospital") === "Clinic" ? 10 : 20;
        const disc_amt = flt((gross * disc_pct) / 100, 2);
        await frm.set_value("gross_refund", flt(gross, 2));
        await frm.set_value("discount_percentage", disc_pct);
        await frm.set_value("discount_amount", disc_amt);
        await frm.set_value("total_refund", flt(gross - disc_amt, 2));

        frappe.show_alert({
            message: __("Loaded {0} item(s) from {1}.", [info.items.length, info.sales_invoice]),
            indicator: "green"
        }, 6);
    } finally {
        frm.__populating_from_si = false;
    }
}

frappe.ui.form.on("Medicine Return", {
    refresh(frm) {
        if (!frm.is_new() || frm.__si_auto_loaded) return;

        const has_real_items = (frm.doc.items || []).some((r) => Boolean(r.item_code));
        if (has_real_items) return;

        const pending = window.__pending_medicine_return_from_si;
        if (pending && pending.valid) {
            frm.__si_auto_loaded = true;
            window.__pending_medicine_return_from_si = null;
            setTimeout(() => populate_medicine_return_items(frm, pending), 250);
            return;
        }

        if (frm.doc.original_purchase_reference) {
            frm.__si_auto_loaded = true;
            const ref = frm.doc.original_purchase_reference.trim();
            setTimeout(() => {
                frappe.call({
                    method: "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.get_sales_invoice_for_medicine_return",
                    args: { sales_invoice: ref },
                    callback: async (r) => {
                        const info = r && r.message;
                        if (info && info.valid) {
                            await populate_medicine_return_items(frm, info);
                        }
                    }
                });
            }, 250);
        }
    },
    original_purchase_reference(frm) {
        if (!frm.is_new() || frm.__populating_from_si || !frm.doc.original_purchase_reference) return;
        const ref = frm.doc.original_purchase_reference.trim();
        if (!ref) return;

        frappe.call({
            method: "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.get_sales_invoice_for_medicine_return",
            args: { sales_invoice: ref },
            callback: async (r) => {
                const info = r && r.message;
                if (info && info.valid) {
                    await populate_medicine_return_items(frm, info);
                } else if (info && info.message) {
                    frappe.show_alert({ message: __(info.message), indicator: "orange" }, 5);
                }
            }
        });
    }
});
