// Global "Clear Filters" button for all Frappe Query Reports
(function () {
    function add_clear_filter_btn(report) {
        if (!report || !report.page) return;
        const $btnWrap = $(report.page.inner_toolbar);
        if ($btnWrap.find('[data-label="Clear%20Filters"], .selvi-clear-filters-btn').length) {
            return;
        }

        const $btn = report.page.add_inner_button(__("Clear Filters"), () => {
            const filters = report.filters || [];
            filters.forEach((f) => {
                if (!f || !f.df) return;
                const df = f.df;

                // Always keep Serial / Batch Bundle enabled on Item Stock
                if (
                    report.report_name === "Item Stock" &&
                    df.fieldname === "segregate_serial_batch_bundle"
                ) {
                    report.set_filter_value(df.fieldname, 1);
                    return;
                }

                if (df.default !== undefined && df.default !== null && df.default !== "") {
                    report.set_filter_value(df.fieldname, df.default);
                } else if (df.fieldtype === "MultiSelectList") {
                    report.set_filter_value(df.fieldname, []);
                } else if (df.fieldtype === "Check") {
                    report.set_filter_value(df.fieldname, 0);
                } else {
                    report.set_filter_value(df.fieldname, "");
                }
            });

            report.refresh();
        });

        if ($btn && $btn.addClass) {
            $btn.addClass("selvi-clear-filters-btn");
        }
    }

    function patch_query_report() {
        if (!frappe.views || !frappe.views.QueryReport) return false;
        const proto = frappe.views.QueryReport.prototype;
        if (proto._selvi_clear_btn_patched) return true;
        proto._selvi_clear_btn_patched = true;

        const orig_refresh = proto.refresh;
        proto.refresh = function (...args) {
            const res = orig_refresh.apply(this, args);
            setTimeout(() => add_clear_filter_btn(this), 150);
            return res;
        };

        const orig_setup_page_head = proto.setup_page_head;
        if (typeof orig_setup_page_head === "function") {
            proto.setup_page_head = function (...args) {
                const res = orig_setup_page_head.apply(this, args);
                setTimeout(() => add_clear_filter_btn(this), 150);
                return res;
            };
        }

        // Handle currently open report right away
        if (frappe.query_report && frappe.query_report.page) {
            add_clear_filter_btn(frappe.query_report);
        }
        return true;
    }

    $(document).ready(() => {
        if (!patch_query_report()) {
            const timer = setInterval(() => {
                if (patch_query_report()) clearInterval(timer);
            }, 300);
            setTimeout(() => clearInterval(timer), 15000);
        }

        if (frappe.router && frappe.router.on) {
            frappe.router.on("change", () => {
                setTimeout(() => {
                    if (frappe.query_report && frappe.query_report.page) {
                        add_clear_filter_btn(frappe.query_report);
                    }
                }, 400);
            });
        }
    });
})();
