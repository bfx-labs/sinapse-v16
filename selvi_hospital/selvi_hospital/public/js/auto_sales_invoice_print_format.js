(function () {
    function get_sales_invoice_print_format(doc) {
        if (doc.custom_ip_bill_summary) {
            return "IP Bill Summary";
        }
        if (cint(doc.custom_is_clinic) === 1) {
            return "Clinic bill";
        }
        if (doc.custom_inpatient_record) {
            return "IP Bill";
        }
        return "OP Bill";
    }

    function patch_print_view_default() {
        const PrintViewClass = frappe.ui?.form?.PrintView;
        if (!PrintViewClass || !PrintViewClass.prototype || PrintViewClass.prototype.__selviDefaultFmtPatched) {
            return Boolean(PrintViewClass?.prototype?.__selviDefaultFmtPatched);
        }

        PrintViewClass.prototype.__selviDefaultFmtPatched = true;
        const orig_set_default = PrintViewClass.prototype.set_default_print_format;

        PrintViewClass.prototype.set_default_print_format = function () {
            const doc = this.frm && this.frm.doc;
            if (doc && doc.doctype === "Sales Invoice" && this.print_format_selector) {
                const target_format = get_sales_invoice_print_format(doc);
                this.print_format_selector.val(target_format);
                return;
            }
            return orig_set_default.apply(this, arguments);
        };
        return true;
    }

    patch_print_view_default();
    $(document).on("page-change", patch_print_view_default);
    frappe.after_ajax(patch_print_view_default);
})();
