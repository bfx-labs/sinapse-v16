(() => {
    const purge = (expected) => {
        const active = expected || (frappe.query_report && frappe.query_report.report_name) || "";
        $(".selvi-clean-summary-cards, .selvi-consolidated-stats-wrap, .selvi-near-expiry-stats-wrap, [data-selvi-report]").each(function () {
            if ($(this).attr("data-selvi-report") !== active) $(this).remove();
        });
        if (active !== "Consolidated Sales Summary") $(".report-summary").show();
    };
    $(document).ready(() => {
        purge();
        if (frappe.router && frappe.router.on) {
            frappe.router.on("change", () => setTimeout(() => purge(), 50));
        }
    });
})();
