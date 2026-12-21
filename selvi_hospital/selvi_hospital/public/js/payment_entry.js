function is_purchase_payment(frm) {
    return (
        frm.doc.payment_type === "Pay" ||
        frm.doc.party_type === "Supplier" ||
        (frm.doc.references || []).some(r => r.reference_doctype === "Purchase Invoice")
    );
}

function apply_payment_mode_field_rules(frm) {
    const mode = frm.doc.mode_of_payment || "";
    const is_purchase = is_purchase_payment(frm);
    const is_upi_app = ["GPay", "Paytm", "UPI"].includes(mode);
    const is_cash = mode === "Cash";
    const is_bank_or_card = ["Credit Card", "Cheque", "Bank Draft", "Wire Transfer"].includes(mode);

    if (frm.fields_dict.custom_cash_tendered) {
        frm.set_df_property("custom_cash_tendered", "reqd", (is_purchase && is_cash) ? 1 : 0);
    }

    const ref_labels = {
        "GPay": __("GPay Transaction ID"),
        "Paytm": __("Paytm Transaction ID"),
        "UPI": __("UPI Transaction ID"),
        "Credit Card": __("Card Approval / Transaction ID"),
        "Wire Transfer": __("UTR / Transaction Reference No"),
        "Cheque": __("Cheque No"),
        "Bank Draft": __("Bank Draft / DD No"),
    };
    const date_labels = {
        "GPay": __("Transaction Date"),
        "Paytm": __("Transaction Date"),
        "UPI": __("Transaction Date"),
        "Credit Card": __("Transaction Date"),
        "Wire Transfer": __("Transfer Date"),
        "Cheque": __("Cheque Date"),
        "Bank Draft": __("Bank Draft / DD Date"),
    };

    frm.set_df_property("reference_no", "label", ref_labels[mode] || __("Cheque/Reference No"));
    frm.set_df_property("reference_date", "label", date_labels[mode] || __("Cheque/Reference Date"));

    const require_ref = is_purchase && (is_upi_app || is_bank_or_card);
    frm.toggle_display("reference_no", !is_cash);
    frm.set_df_property("reference_no", "reqd", require_ref ? 1 : 0);

    if (is_purchase && is_upi_app && !frm.doc.reference_date) {
        frm.set_value("reference_date", frappe.datetime.get_today());
    }
    frm.toggle_display("reference_date", is_bank_or_card);
    frm.set_df_property("reference_date", "reqd", (is_purchase && is_bank_or_card) ? 1 : 0);

    frm.refresh_fields(["custom_cash_tendered", "reference_no", "reference_date"]);
}

frappe.ui.form.on("Payment Entry", {
    refresh(frm) { apply_payment_mode_field_rules(frm); },
    payment_type(frm) { apply_payment_mode_field_rules(frm); },
    party_type(frm) { apply_payment_mode_field_rules(frm); },
    mode_of_payment(frm) { apply_payment_mode_field_rules(frm); }
});
