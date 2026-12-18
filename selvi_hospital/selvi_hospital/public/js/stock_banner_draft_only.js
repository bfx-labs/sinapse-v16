(function () {
    const TARGET_DOCTYPES = [
        "Stock Entry",
        "Sales Invoice",
        "Purchase Receipt",
        "Purchase Invoice",
        "Delivery Note",
        "Material Request",
        "Medicine Return",
        "Stock Reconciliation"
    ];

    const STOCK_BANNER_FIELDS = [
        "custom_stock",
        "custom_current_stock_display",
        "custom_stock_info"
    ];

    function toggle_stock_banners_for_draft_only(frm) {
        if (!frm || !frm.fields_dict) return;
        const is_editable_draft = frm.doc && cint(frm.doc.docstatus) === 0;

        STOCK_BANNER_FIELDS.forEach(function (fieldname) {
            const field = frm.fields_dict[fieldname];
            if (!field) return;

            if (!is_editable_draft) {
                if (field.$wrapper) {
                    field.$wrapper.empty();
                }
                frm.toggle_display(fieldname, false);
            } else {
                frm.toggle_display(fieldname, true);
            }
        });
    }

    TARGET_DOCTYPES.forEach(function (dt) {
        frappe.ui.form.on(dt, {
            onload(frm) {
                toggle_stock_banners_for_draft_only(frm);
            },
            refresh(frm) {
                toggle_stock_banners_for_draft_only(frm);
                setTimeout(() => toggle_stock_banners_for_draft_only(frm), 200);
            },
            after_save(frm) {
                toggle_stock_banners_for_draft_only(frm);
            },
            on_submit(frm) {
                toggle_stock_banners_for_draft_only(frm);
            }
        });
    });
})();
