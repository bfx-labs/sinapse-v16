frappe.ui.form.on("IP Bill Summary", {
    on_submit(frm) {
        frappe.db.get_value("IP Bill Summary", frm.doc.name, "consolidated_sales_invoice", (r) => {
            const si_name = (r && r.consolidated_sales_invoice) || frm.doc.consolidated_sales_invoice;
            if (si_name) {
                frappe.show_alert({
                    message: __("Draft Sales Invoice {0} created. Redirecting...", [si_name]),
                    indicator: "blue"
                });
                frappe.set_route("Form", "Sales Invoice", si_name);
            }
        });
    },
    refresh(frm) {
        if (frm.doc.docstatus === 1 && frm.doc.consolidated_sales_invoice) {
            frm.add_custom_button(__("Open Sales Invoice"), () => {
                frappe.set_route("Form", "Sales Invoice", frm.doc.consolidated_sales_invoice);
            });
        }
    }
});
