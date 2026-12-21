function purge_make_payment(frm) {
    if (!frm || frm.doc.doctype !== "Patient Appointment") return;
    frm.remove_custom_button(__("Make Payment"));
    if (frm.page && frm.page.wrapper) {
        frm.page.wrapper.find(".page-actions .btn").each(function () {
            const label = ($(this).text() || "").trim();
            if (label === "Make Payment" || label === __("Make Payment")) {
                $(this).remove();
            }
        });
    }
}

function attach_make_payment_observer(frm) {
    if (!frm || !frm.page || !frm.page.wrapper) return;
    if (frm.__make_payment_observer) {
        frm.__make_payment_observer.disconnect();
        frm.__make_payment_observer = null;
    }
    const target = frm.page.wrapper.find(".page-actions")[0];
    if (!target) return;

    const observer = new MutationObserver(() => {
        purge_make_payment(frm);
    });
    observer.observe(target, { childList: true, subtree: true });
    frm.__make_payment_observer = observer;
}

function sync_appointment_fee_item(frm, force_update = false) {
    if (!frm.is_new() && !force_update) {
        purge_make_payment(frm);
        return;
    }

    if (cint(frm.doc.custom_no_fee) === 1) {
        if (frm.doc.billing_item) {
            frm.set_value("billing_item", "");
        }
        if (flt(frm.doc.paid_amount) !== 0) {
            frm.set_value("paid_amount", 0);
        }
        if (frm.fields_dict.custom_consultation_charge && flt(frm.doc.custom_consultation_charge) !== 0) {
            frm.set_value("custom_consultation_charge", 0);
        }
        purge_make_payment(frm);
        return;
    }

    const itemMap = {
        "Day 1": "OP-Charge",
        "Day 2": "review-charge",
        "New Visit": "OP-Charge",
        "Revisit": "review-charge"
    };

    const item = itemMap[frm.doc.custom_consultation_day];
    if (item && frm.doc.billing_item !== item) {
        frm.set_value("billing_item", item);
    }
}

frappe.ui.form.on("Patient Appointment", {
    setup(frm) {
        attach_make_payment_observer(frm);
        purge_make_payment(frm);
    },

    onload(frm) {
        if (frm.is_new() && !frm.doc.custom_consultation_day) {
            frm.set_value("custom_consultation_day", "New Visit");
        }
        sync_appointment_fee_item(frm, frm.is_new());
        attach_make_payment_observer(frm);
        purge_make_payment(frm);
    },

    refresh(frm) {
        attach_make_payment_observer(frm);
        purge_make_payment(frm);
    },

    paid_amount(frm) {
        purge_make_payment(frm);
    },

    custom_no_fee(frm) {
        sync_appointment_fee_item(frm, true);
    },

    appointment_type(frm) {
        if (
            (frm.doc.appointment_type || "").trim().toLowerCase() === "revisit"
        ) {
            frm.set_value("custom_consultation_day", "Revisit");
        }
    },

    custom_consultation_day(frm) {
        sync_appointment_fee_item(frm, true);
    }
});