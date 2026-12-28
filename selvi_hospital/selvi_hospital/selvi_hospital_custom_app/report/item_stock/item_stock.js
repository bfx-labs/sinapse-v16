// Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

frappe.query_reports["Item Stock"] = {
filters: [
{
fieldname: "company",
label: __("Company"),
fieldtype: "Link",
options: "Company",
default: frappe.defaults.get_user_default("Company"),
hidden: 1,
},
{
fieldname: "from_date",
label: __("From Date"),
fieldtype: "Date",
default: frappe.datetime.add_months(frappe.datetime.get_today(), -1),
reqd: 1,
},
{
fieldname: "to_date",
label: __("To Date"),
fieldtype: "Date",
default: frappe.datetime.get_today(),
reqd: 1,
},
{
fieldname: "item_code",
label: __("Items"),
fieldtype: "MultiSelectList",
options: "Item",
get_data: async function (txt) {
let { message: data } = await frappe.call({
method: "erpnext.controllers.queries.item_query",
args: {
doctype: "Item",
txt: txt,
searchfield: "name",
start: 0,
page_len: 10,
filters: {},
as_dict: 1,
},
});
data = data.map(({ name, ...rest }) => {
return {
value: name,
description: Object.values(rest),
};
});

return data || [];
},
},
{
fieldname: "warehouse",
label: __("Warehouse"),
fieldtype: "Link",
options: "Warehouse",
default: "Pharmacy - SH",
on_change() {
    const r = frappe.query_report;
    if (r && r.report_name === "Item Stock" && frappe.query_reports["Item Stock"].render_item_stock_stats) {
        setTimeout(() => frappe.query_reports["Item Stock"].render_item_stock_stats(r), 100);
    }
},
},
{
fieldname: "item_group",
label: __("Item Group"),
fieldtype: "Link",
options: "Item Group",
},
{
fieldname: "batch_no",
label: __("Batch No"),
fieldtype: "Link",
options: "Batch",
on_change() {
const batch_no = frappe.query_report.get_filter_value("batch_no");
if (batch_no) {
frappe.query_report.set_filter_value("segregate_serial_batch_bundle", 1);
}
},
},
{
fieldname: "segregate_serial_batch_bundle",
label: __("Enable Serial / Batch Bundle"),
fieldtype: "Check",
default: 1,
hidden: 1,
},
],

is_super_or_admin: function () {
const user = frappe.session && frappe.session.user;
const roles = (frappe.boot && frappe.boot.user && frappe.boot.user.roles) || frappe.user_roles || [];
return user === "Administrator" || roles.includes("Super Admin");
},

render_item_stock_stats: function (report) {
const curPath = decodeURIComponent(window.location.pathname || "");
if (!curPath.endsWith("/query-report/Item Stock")) {
$(".selvi-item-stock-stats-wrap").remove();
return;
}
if (!report || !report.page) return;

const $main = $(report.page.main || report.page.wrapper);
if (!$main.length) return;

$main.find(".selvi-item-stock-stats-wrap, .selvi-near-expiry-stats-wrap, .selvi-consolidated-stats-wrap").remove();

if (!this.is_super_or_admin()) {
return;
}

const rows = Array.isArray(report.data) ? report.data : [];
const uniqueItems = new Set();
const latestValuationByKey = new Map();
const latestMrpByKey = new Map();
let clinicPurchaseQty = 0;
let clinicPurchaseValue = 0;
let ledgerEntries = 0;

rows.forEach((row) => {
if (!row || Array.isArray(row)) return;
const itemCode = row.item_code;
if (!itemCode) return;

ledgerEntries += 1;
uniqueItems.add(itemCode);

const wh = row.warehouse || "";
const batch = row.batch_no || "";
const key = `${itemCode}||${wh}||${batch}`;
if (row.stock_value !== undefined && row.stock_value !== null) {
latestValuationByKey.set(key, flt(row.stock_value));
}
if (row.qty_after_transaction !== undefined && row.qty_after_transaction !== null) {
const rowMrp = flt(row.mrp || row.custom_mrp || 0);
latestMrpByKey.set(key, Math.max(flt(row.qty_after_transaction), 0) * rowMrp);
}

const inQty = flt(row.in_qty);
const incRate = flt(row.incoming_rate);
const valRate = flt(row.valuation_rate);
if (inQty > 0 && incRate === 0 && valRate === 0) {
const mrp = flt(row.custom_mrp || row.mrp || 0);
clinicPurchaseQty += inQty;
clinicPurchaseValue += inQty * mrp;
}
});

let totalValuation = 0;
latestValuationByKey.forEach((val) => {
totalValuation += val;
});
let totalMrpValuation = 0;
latestMrpByKey.forEach((val) => {
totalMrpValuation += val;
});

const formatINR = (val) =>
"\u20b9 " +
Number(val || 0).toLocaleString("en-IN", {
minimumFractionDigits: 2,
maximumFractionDigits: 2,
});

const html = `
<div class="selvi-item-stock-stats-wrap" data-selvi-report="Item Stock" style="margin: 12px 15px 10px; font-variant-numeric: tabular-nums;">
<div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;">
<div style="background:#fff;border:1px solid #e5e7eb;border-left:3px solid #2563eb;border-radius:8px;padding:12px 14px;">
<div style="font-size:11.5px;color:#6b7280;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Total Items (Actual Stock)</div>
<div style="font-size:20px;font-weight:700;color:#111827;margin:4px 0 4px;" class="selvi-bin-total-items">${uniqueItems.size.toLocaleString("en-IN")}</div>
<div style="font-size:11.5px;color:#6b7280;" class="selvi-bin-total-qty">Loading total stock qty...</div>
</div>

<div style="background:#fff;border:1px solid #e5e7eb;border-left:3px solid #0d9488;border-radius:8px;padding:12px 14px;">
<div style="font-size:11.5px;color:#6b7280;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Total Valuation</div>
<div style="font-size:18px;font-weight:700;color:#111827;margin:4px 0 2px;">Rate: ${formatINR(totalValuation)}</div>
<div style="font-size:13px;font-weight:600;color:#0f766e;">MRP: ${formatINR(totalMrpValuation)}</div>
</div>

<div style="background:#fffbeb;border:1px solid #fde68a;border-left:3px solid #d97706;border-radius:8px;padding:12px 14px;">
<div style="font-size:11.5px;color:#b45309;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Clinic Purchase</div>
<div style="font-size:20px;font-weight:700;color:#b45309;margin:4px 0 4px;">Qty: ${clinicPurchaseQty.toLocaleString("en-IN")}</div>
<div style="font-size:11.5px;color:#b45309;">Value: <strong>${formatINR(clinicPurchaseValue)}</strong></div>
</div>
</div>
</div>
`;

const $filterSection = $main.find(".page-form").first();
if ($filterSection.length) {
$filterSection.after(html);
} else {
$main.prepend(html);
}

const selectedWh = (report && report.get_filter_value ? report.get_filter_value("warehouse") : frappe.query_report.get_filter_value("warehouse")) || "";
frappe.call({
    method: "selvi_hospital.selvi_hospital_custom_app.report.item_stock.item_stock.get_warehouse_stock_summary",
    args: { warehouse: selectedWh },
    callback: function (r) {
        if (!r || !r.message) return;
        const m = r.message;
        const labelWh = selectedWh || "All Warehouses";
        $main.find(".selvi-bin-total-items").text(
            Number(m.total_items || 0).toLocaleString("en-IN")
        );
        $main.find(".selvi-bin-total-qty").text(
            `Total Stock Qty: ${Number(m.total_qty || 0).toLocaleString("en-IN")} (${labelWh})`
        );
    },
});
},

formatter: function (value, row, column, data, default_formatter) {
value = default_formatter(value, row, column, data);
if (column.fieldname == "out_qty" && data && data.out_qty < 0) {
value = "<span style='color:red'>" + value + "</span>";
} else if (column.fieldname == "in_qty" && data && data.in_qty > 0) {
value = "<span style='color:green'>" + value + "</span>";
}

return value;
},

after_datatable_render: function () {
if (frappe.query_report && frappe.query_report.report_name === "Item Stock") {
this.render_item_stock_stats(frappe.query_report);
}
},

onload: function (report) {
		report.page.remove_inner_button(__("View Stock Balance"));
                report.page.add_inner_button(__("Today"), async () => {
                    const today = frappe.datetime.get_today();
                    await report.set_filter_value("from_date", today);
                    await report.set_filter_value("to_date", today);
                    report.refresh();
                });
		setTimeout(() => report.page.remove_inner_button(__("View Stock Balance")), 100);
if (!window._selvi_url_banner_observer) {
window._selvi_url_banner_observer = new MutationObserver(() => {
const path = decodeURIComponent(window.location.pathname || "");
document.querySelectorAll("[data-selvi-report]").forEach((el) => {
const owner = el.getAttribute("data-selvi-report");
if (!path.endsWith("/query-report/" + owner)) {
el.remove();
}
});
});
window._selvi_url_banner_observer.observe(document.body, { childList: true, subtree: true });
}

setTimeout(() => this.render_item_stock_stats(report), 150);
},
};
