const PI_STATUS_MAP = {
    "Draft": ["Draft", "grey", "status,=,Draft"],
    "Return": ["Return", "purple", "status,=,Return"],
    "Debit Note Issued": ["Debit Note Issued", "yellow", "status,=,Debit Note Issued"],
    "Submitted": ["Submitted", "blue", "status,=,Submitted"],
    "Paid": ["Paid", "green", "status,=,Paid"],
    "Partly Paid": ["Partly Paid", "cyan", "status,=,Partly Paid"],
    "Unpaid": ["Unpaid", "orange", "status,=,Unpaid"],
    "Overdue": ["Overdue", "red", "status,=,Overdue"],
    "Cancelled": ["Cancelled", "darkgrey", "status,=,Cancelled"],
    "Internal Transfer": ["Internal Transfer", "light-blue", "status,=,Internal Transfer"],
};

frappe.listview_settings["Purchase Invoice"] = Object.assign(
    frappe.listview_settings["Purchase Invoice"] || {},
    {
        add_fields: ["status", "docstatus", "outstanding_amount", "is_return", "due_date"],
        get_indicator: function (doc) {
            let status = doc.status;
            if (!status) {
                status = doc.docstatus === 0 ? "Draft" : doc.docstatus === 2 ? "Cancelled" : "Submitted";
            }
            return PI_STATUS_MAP[status] || [__(status), "grey", `status,=,${status}`];
        },
        refresh: function (listview) {
            const css_colors = {
                "Draft": ["#f3f4f6", "#374151"],
                "Overdue": ["#fee2e2", "#b91c1c"],
                "Unpaid": ["#ffedd5", "#c2410c"],
                "Paid": ["#dcfce7", "#15803d"],
                "Partly Paid": ["#cffafe", "#0e7490"],
                "Cancelled": ["#e5e7eb", "#1f2937"],
                "Return": ["#f3e8ff", "#7e22ce"],
                "Debit Note Issued": ["#fef9c3", "#a16207"],
                "Submitted": ["#dbeafe", "#1d4ed8"],
                "Internal Transfer": ["#e0f2fe", "#0369a1"],
            };
            listview.$result.find(".indicator-pill").each(function () {
                const label = $(this).text().trim();
                const pair = css_colors[label];
                if (pair) {
                    $(this).css({
                        "background-color": pair[0],
                        "color": pair[1],
                    });
                }
            });
        },
    }
);
