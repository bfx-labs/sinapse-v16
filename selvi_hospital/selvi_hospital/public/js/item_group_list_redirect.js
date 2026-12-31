function redirect_item_group_to_list() {
    const path = (window.location.pathname || "").toLowerCase();
    const route = (frappe.get_route && frappe.get_route()) || [];
    if (!route.length) return;

    // Do not redirect if already on list, report, or a specific document form
    if (
        path.includes("/item-group/view/list") ||
        path.includes("/item-group/view/report") ||
        (route[0] === "List" && route[1] === "Item Group") ||
        (route[0] === "Form" && route[1] === "Item Group")
    ) {
        return;
    }

    // Redirect bare /desk/item-group or Tree view to List view
    if (
        path === "/desk/item-group" ||
        path === "/desk/item-group/" ||
        path === "/desk/item-group/view/tree" ||
        (route[0] === "Tree" && route[1] === "Item Group")
    ) {
        frappe.set_route("List", "Item Group", "List");
    }
}

// Fire on route changes and on initial page load
frappe.router.on("change", () => setTimeout(redirect_item_group_to_list, 50));
$(document).ready(() => setTimeout(redirect_item_group_to_list, 300));
