(() => {
    function calc_expected_due(frm, credit_days) {
        const bill_iso = frm.doc.bill_date;
        const post_iso = frm.doc.posting_date;
        const due_iso = frm.doc.due_date;
        if (!bill_iso) return null;

        if (cint(credit_days) > 0) {
            return frappe.datetime.add_days(bill_iso, cint(credit_days));
        }
        if (post_iso && due_iso) {
            const gap = frappe.datetime.get_day_diff(post_iso, bill_iso);
            if (gap > 0) {
                return frappe.datetime.add_days(due_iso, -gap);
            }
        }
        return null;
    }

    function apply_due_date_now(frm) {
        if (!frm || frm.doc.doctype !== "Purchase Invoice" || frm.doc.docstatus !== 0) return;
        if (!frm.doc.bill_date || frm._selvi_due_lock) return;

        const finish = (expected_iso) => {
            if (!expected_iso || frm.doc.due_date === expected_iso) return;
            frm._selvi_due_lock = true;
            try {
                // Update model + payment_schedule without triggering an infinite loop
                frm.doc.due_date = expected_iso;
                (frm.doc.payment_schedule || []).forEach((row) => {
                    row.due_date = expected_iso;
                });

                const field = frm.fields_dict && frm.fields_dict.due_date;
                if (field) {
                    field.value = expected_iso;
                    if (field.$input && field.$input.length) {
                        field.$input.val(frappe.datetime.str_to_user(expected_iso));
                    }
                    if (field.disp_area && field.disp_area.length) {
                        field.disp_area.text(frappe.datetime.str_to_user(expected_iso));
                    }
                }
                if (frm.fields_dict && frm.fields_dict.payment_schedule) {
                    frm.refresh_field("payment_schedule");
                }
                frm.dirty();
            } finally {
                setTimeout(() => { frm._selvi_due_lock = false; }, 200);
            }
        };

        if (frm.doc.supplier) {
            frappe.db.get_value("Supplier", frm.doc.supplier, "custom_credit_days").then((r) => {
                const days = cint(r?.message?.custom_credit_days || 0);
                finish(calc_expected_due(frm, days));
            });
        } else {
            finish(calc_expected_due(frm, 0));
        }
    }

    function watch_form(frm) {
        if (!frm || frm._selvi_due_watched) return;
        frm._selvi_due_watched = true;

        // Poll briefly while PR mapping / ERPNext scripts finish mutating the new doc
        let ticks = 0;
        const timer = setInterval(() => {
            ticks += 1;
            if (cur_frm === frm && frm.doc && frm.doc.docstatus === 0) {
                apply_due_date_now(frm);
            }
            if (ticks >= 20) clearInterval(timer); // ~5s max
        }, 250);
    }

    frappe.ui.form.on("Purchase Invoice", {
        onload(frm) { watch_form(frm); apply_due_date_now(frm); },
        onload_post_render(frm) { watch_form(frm); apply_due_date_now(frm); },
        refresh(frm) { watch_form(frm); apply_due_date_now(frm); },
        supplier(frm) { watch_form(frm); apply_due_date_now(frm); },
        posting_date(frm) { apply_due_date_now(frm); },
        bill_date(frm) { apply_due_date_now(frm); },
        payment_terms_template(frm) { setTimeout(() => apply_due_date_now(frm), 150); }
    });
})();
