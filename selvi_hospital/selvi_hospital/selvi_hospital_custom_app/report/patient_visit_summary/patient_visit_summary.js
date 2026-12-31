frappe.query_reports["Patient Visit Summary"] = {
    filters: [
        { fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
        { fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
        { fieldname: "visit_type", label: __("Visit Type"), fieldtype: "Select", options: "All Visit Types\nOP\nIP", default: "All Visit Types" },
        { fieldname: "patient_type", label: __("Patient Type"), fieldtype: "Select", options: "All Patient Types\nNew\nOld", default: "All Patient Types" },
        { fieldname: "patient_category", label: __("Category"), fieldtype: "Select", options: "All Categories\nG\nD\nM", default: "All Categories" },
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
