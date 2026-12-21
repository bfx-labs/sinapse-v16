(function () {
    const AGING_FIELDS = new Set(["age", "range1", "range2", "range3", "range4", "range5", "future_amount"]);

    function apply_ap_summary_customizations() {
        const route = frappe.get_route_str ? (frappe.get_route() ? frappe.get_route_str() : "") : "";
        if (!route.includes("Accounts Payable Summary")) return;

        const qr = frappe.query_report;
        const rep = frappe.query_reports && frappe.query_reports["Accounts Payable Summary"];

        // 1. Hide Ageing Range & Ageing Based On filter inputs on the active report
        if (qr && qr.page && qr.page.fields_dict) {
            ["ageing_based_on", "range"].forEach((fn) => {
                if (qr.page.fields_dict[fn] && qr.page.fields_dict[fn].$wrapper) {
                    qr.page.fields_dict[fn].$wrapper.hide();
                }
            });
        }

        // 2. Patch report formatter once loaded
        if (rep && !rep.__selvi_patched) {
            rep.__selvi_patched = true;
            const orig_formatter = rep.formatter;
            rep.formatter = function (value, row, column, data, default_formatter) {
                value = orig_formatter
                    ? orig_formatter(value, row, column, data, default_formatter)
                    : default_formatter(value, row, column, data);

                if (!data) return value;
                const fn = (column.fieldname || "").toLowerCase();
                if (fn === "paid" || fn === "paid_amount") {
                    value = `<span style="color: #16a34a !important; font-weight: 600;">${value}</span>`;
                }
                if ((fn === "outstanding" || fn === "outstanding_amount") && flt(data[column.fieldname]) > 0) {
                    value = `<span style="color: #dc2626 !important; font-weight: 700;">${value}</span>`;
                }
                return value;
            };
        }

        // 3. Strip aging bucket columns from active query_report and re-render datatable once
        if (qr && Array.isArray(qr.columns) && qr.columns.some((c) => AGING_FIELDS.has(c.fieldname))) {
            qr.columns = qr.columns.filter((c) => !AGING_FIELDS.has(c.fieldname));
            if (qr.datatable) {
                qr.render_datatable();
            }
        }
    }

    // Poll briefly while on Accounts Payable Summary so lazy-loaded report scripts are always caught
    setInterval(apply_ap_summary_customizations, 500);
})();
