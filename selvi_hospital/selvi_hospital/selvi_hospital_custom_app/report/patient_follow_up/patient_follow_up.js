frappe.query_reports["Patient Follow-up"] = {
    filters: [
        { fieldname: "patient", label: __("Patient"), fieldtype: "Link", options: "Patient" },
        { fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
        { fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
        { fieldname: "follow_up_status", label: __("Follow-up Status"), fieldtype: "Select", options: "All\nUpcoming\nDue Today\nOverdue\nVisited", default: "All" }
    ],
    formatter(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);
        if (!data) return value;

        if (column.fieldname === "follow_up_status") {
            const color = value === "Visited" ? "green" : value === "Due Today" ? "orange" : value === "Overdue" ? "red" : "blue";
            return `<span class="indicator-pill ${color}">${value}</span>`;
        }
        if (column.fieldname === "visit_status") {
            const isVisited = value === "Visited";
            const color = isVisited ? "green" : "orange";
            const isLocked = data.next_visit_date && data.next_visit_date < frappe.datetime.get_today();
            if (isLocked) {
                return `<span class="indicator-pill ${color}" title="${__("Previous day locked")}">${value}</span>`;
            }
            return `<span class="indicator-pill ${color} sinapse-visit-toggle"
                data-review-id="${frappe.utils.escape_html(data.review_id)}"
                data-current="${frappe.utils.escape_html(value)}"
                style="cursor:pointer;"
                title="${__("Click to toggle Visited / Not Visited")}">${value}</span>`;
        }
        return value;
    },
    onload(report) {
        report.page.add_inner_button(__("Today"), async () => {
            const today = frappe.datetime.get_today();
            await report.set_filter_value("patient", "");
            await report.set_filter_value("from_date", today);
            await report.set_filter_value("to_date", today);
            await report.set_filter_value("follow_up_status", "");
            report.refresh();
        });

        report.page.add_inner_button(__("Clear Filters"), async () => {
            await report.set_filter_value("patient", "");
            await report.set_filter_value("from_date", "");
            await report.set_filter_value("to_date", "");
            await report.set_filter_value("follow_up_status", "");
            report.refresh();
        });

        report.page.wrapper.off("click.fu_summary").on("click.fu_summary", ".report-summary .summary-item", async function () {
            const label = $(this).find(".summary-label").text().trim();
            if (!["Upcoming", "Due Today", "Overdue", "Visited"].includes(label)) return;
            const current = report.get_filter_value("follow_up_status") || "";
            await report.set_filter_value("follow_up_status", current === label ? "" : label);
            report.refresh();
        });

        report.page.wrapper.off("click.fu_toggle").on("click.fu_toggle", ".sinapse-visit-toggle", async function (e) {
            e.preventDefault();
            e.stopPropagation();
            const review_id = $(this).attr("data-review-id");
            const current = $(this).attr("data-current");
            const next_status = current === "Visited" ? "Not Visited" : "Visited";
            await frappe.call({
                method: "selvi_hospital.follow_up.update_follow_up_tracking",
                args: {
                    review_id: review_id,
                    visit_status: next_status,
                    item_status: next_status === "Visited" ? "Taken" : "Pending"
                }
            });
            frappe.show_alert({ message: __("Marked as {0}", [next_status]), indicator: next_status === "Visited" ? "green" : "orange" });
            report.refresh();
        });
    }
};
