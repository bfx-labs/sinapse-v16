frappe.treeview_settings["Item Group"] = frappe.treeview_settings["Item Group"] || {};

const orig_onload = frappe.treeview_settings["Item Group"].onload;
frappe.treeview_settings["Item Group"].onload = function (treeview) {
    if (orig_onload) orig_onload(treeview);
    frappe.set_route("List", "Item Group", "List");
};
