// Global "Clear Filters" button for all Frappe Query Reports
(function () {
    function reset_report_filters(report) {
        const filters = report.filters || [];
        filters.forEach((f) => {
            if (!f || !f.df) return;
            const df = f.df;

            // Keep Serial / Batch Bundle always enabled on Item Stock
            if (
                report.report_name === "Item Stock" &&
                df.fieldname === "segregate_serial_batch_bundle"
            ) {
                report.set_filter_value(df.fieldname, 1);
                return;
            }

            let val = "";
            if (df.default !== undefined && df.default !== null && df.default !== "") {
                val = typeof df.default === "function" ? df.default() : df.default;
            } else if (df.fieldtype === "MultiSelectList") {
                val = [];
            } else if (df.fieldtype === "Check") {
                val = 0;
            }

            report.set_filter_value(df.fieldname, val);
        });

        report.refresh();
    }

    function ensure_clear_button() {
        const route = (typeof frappe !== "undefined" && frappe.get_route) ? frappe.get_route() : [];
        if (route[0] !== "query-report") return;

        const report = frappe.query_report;
        if (!report || !report.page || !report.page.page_actions) return;

        const $actions = $(report.page.page_actions);
        if ($actions.find(".selvi-clear-filters-btn").length) return;

        const $btn = $('<button class="btn btn-default btn-sm selvi-clear-filters-btn" style="margin-right: 6px;">Clear Filters</button>');
        $btn.on("click", () => reset_report_filters(report));

        // Insert right before the primary action / standard actions inside the top toolbar
        const $custom = $actions.find(".custom-actions");
        if ($custom.length) {
            $custom.prepend($btn);
        } else {
            $actions.prepend($btn);
        }
    }

    // Poll lightly whenever on a query-report page (survives soft navigation & slow loads)
    setInterval(ensure_clear_button, 800);
})();
