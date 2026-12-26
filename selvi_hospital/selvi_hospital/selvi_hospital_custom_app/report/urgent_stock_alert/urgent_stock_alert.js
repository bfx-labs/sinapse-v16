frappe.query_reports["Urgent Stock Alert"] = {
    filters: [
        {
            fieldname: "warehouse",
            label: __("Warehouse"),
            fieldtype: "Link",
            options: "Warehouse",
            default: "Pharmacy - SH"
        },
        {
            fieldname: "days_threshold",
            label: __("Days Left"),
            fieldtype: "Int",
            default: 15,
            reqd: 1
        }
    ],
    onload(report) {
        const $field = report.page.fields_dict.days_threshold.$wrapper;
        if (!$field.find(".custom-filter-lbl").length) {
            $field.css({ display: "flex", alignItems: "center", gap: "8px" });
            $field.prepend('<span class="custom-filter-lbl" style="font-size:12px;font-weight:600;color:#475569;white-space:nowrap;">Days Left:</span>');
        }
    },
    formatter(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);
        if (column.fieldname === "stock_status" && data) {
            if (data.stock_status === "Out of Stock" || data.stock_status === "Critical (< 7d)") {
                value = `<span class="indicator-pill red">${data.stock_status}</span>`;
            } else {
                value = `<span class="indicator-pill orange">${data.stock_status}</span>`;
            }
        }
        return value;
    }
};
