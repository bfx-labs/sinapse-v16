const GST_TEMPLATE = "GST - CGST & SGST - SH";
const NO_GST_TEMPLATE = "GST - Not Applicable - SH";

async function set_item_tax_template(frm) {
    const is_drug = Number(frm.doc.custom_is_drug) === 1;
    const target_template = is_drug ? GST_TEMPLATE : NO_GST_TEMPLATE;

    let rows = frm.doc.taxes || [];
    let row = rows[0];

    if (!row) {
        row = frm.add_child("taxes");
    } else if (rows.length > 1) {
        frm.doc.taxes = [row];
    }

    if (row.item_tax_template !== target_template) {
        await frappe.model.set_value(
            row.doctype,
            row.name,
            "item_tax_template",
            target_template
        );
    }

    frm.refresh_field("taxes");
}

frappe.ui.form.on("Item", {
    refresh(frm) {
        if (frm.is_new() && !(frm.doc.taxes || []).length) {
            set_item_tax_template(frm);
        }
    },

    custom_is_drug(frm) {
        set_item_tax_template(frm);
    }
});
