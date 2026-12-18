
(function () {
    "use strict";

    const REPORT_NAME = "Stock Ledger";
    let routeToken = 0;

    function applyStockLedgerDefault() {
        const token = ++routeToken;
        const route = frappe.get_route();

        if (
            !route ||
            route[0] !== "query-report" ||
            route[1] !== REPORT_NAME
        ) {
            return;
        }

        let attempts = 0;

        function setDefault() {
            if (token !== routeToken) return;

            const report = frappe.query_report;

            if (
                report &&
                report.report_name === REPORT_NAME &&
                typeof report.set_filter_value === "function" &&
                typeof report.get_filter_value === "function"
            ) {
                const currentValue = report.get_filter_value(
                    "segregate_serial_batch_bundle"
                );

                if (Number(currentValue) !== 1) {
                    report.set_filter_value(
                        "segregate_serial_batch_bundle",
                        1
                    );
                    report.refresh();
                }

                return;
            }

            if (attempts++ < 40) {
                setTimeout(setDefault, 250);
            } else {
                console.warn(
                    "Stock Ledger default checkbox could not be applied."
                );
            }
        }

        setTimeout(setDefault, 250);
    }

    if (frappe.router && typeof frappe.router.on === "function") {
        frappe.router.on("change", applyStockLedgerDefault);
    }

    applyStockLedgerDefault();
})();
