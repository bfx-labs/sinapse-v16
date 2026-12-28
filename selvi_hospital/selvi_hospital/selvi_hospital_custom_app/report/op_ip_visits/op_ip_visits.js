frappe.query_reports["OP IP Visits"] = {
    filters: [
        { fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
        { fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
        { fieldname: "visit_type", label: __("Visit Type"), fieldtype: "Select", options: "All\nOP\nIP", default: "All" },
    ],
    onload(report) {
        report.page.add_inner_button(__("Today"), async () => {
            const today = frappe.datetime.get_today();
            await report.set_filter_value("from_date", today);
            await report.set_filter_value("to_date", today);
            report.refresh();
        });
    },
};
