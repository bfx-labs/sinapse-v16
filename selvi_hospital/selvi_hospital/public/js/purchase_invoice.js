// Keep the standard ERPNext Purchase Invoice item grid rendering.
// Populate CGST% and SGST% display fields on Purchase Invoice Item rows from active Input GST taxes.
function sinapse_sync_pi_row_gst_display(frm) {
    if (frm.doc.docstatus !== 0) return;

    let doc_cgst = 0;
    let doc_sgst = 0;
    (frm.doc.taxes || []).forEach((t) => {
        const acc = (t.account_head || "").toUpperCase();
        if (acc.includes("INPUT CGST")) doc_cgst = flt(t.rate);
        if (acc.includes("INPUT SGST")) doc_sgst = flt(t.rate);
    });

    (frm.doc.items || []).forEach((row) => {
        const is_free = cint(row.is_free_item) || row.custom_type === "Free";
        const cgst = is_free ? 0 : doc_cgst;
        const sgst = is_free ? 0 : doc_sgst;
        if (flt(row.custom_cgst) !== cgst) row.custom_cgst = cgst;
        if (flt(row.custom_sgst) !== sgst) row.custom_sgst = sgst;
        if (row.custom_gst !== undefined && flt(row.custom_gst) !== (cgst + sgst)) {
            row.custom_gst = cgst + sgst;
        }
    });
    frm.refresh_field("items");
}

frappe.ui.form.on("Purchase Invoice", {
    refresh(frm) {
        sinapse_sync_pi_row_gst_display(frm);
    },
    taxes_and_charges(frm) {
        setTimeout(() => sinapse_sync_pi_row_gst_display(frm), 400);
    }
});

frappe.ui.form.on("Purchase Invoice Item", {
    item_code(frm) {
        setTimeout(() => sinapse_sync_pi_row_gst_display(frm), 400);
    },
    is_free_item(frm, cdt, cdn) {
        const row = locals[cdt]?.[cdn];
        if (row && cint(row.is_free_item)) {
            frappe.model.set_value(cdt, cdn, "rate", 0);
            frappe.model.set_value(cdt, cdn, "amount", 0);
        }
        setTimeout(() => sinapse_sync_pi_row_gst_display(frm), 200);
    }
});

// Flush focused custom_mrp input before Save so inline grid edits never revert to 0
frappe.ui.form.on("Purchase Invoice", {
    before_save(frm) {
        const active = document.activeElement;
        if (active && active.getAttribute && active.getAttribute("data-fieldname") === "custom_mrp") {
            const cdn = $(active).closest("[data-name]").attr("data-name");
            const val = flt($(active).val());
            if (cdn && locals["Purchase Invoice Item"] && locals["Purchase Invoice Item"][cdn]) {
                locals["Purchase Invoice Item"][cdn].custom_mrp = val;
            }
        }
    }
});
