(function () {
    const IGNORED_QUERY_KEYS = new Set(["page", "limit", "start", "view"]);

    const navEntries = window.performance && window.performance.getEntriesByType
        ? window.performance.getEntriesByType("navigation")
        : [];
    const isPageReload = !navEntries.length || navEntries[0].type === "reload" || navEntries[0].type === "navigate";

    function has_query_filters() {
        if (!window.location || !window.location.search) return false;
        const params = new URLSearchParams(window.location.search);
        for (const key of params.keys()) {
            if (!IGNORED_QUERY_KEYS.has(key)) return true;
        }
        return false;
    }

    function clean_url_query_filters() {
        if (!has_query_filters() || !window.history || !window.history.replaceState) return;
        const clean_url = window.location.pathname + (window.location.hash || "");
        window.history.replaceState({}, document.title, clean_url);
    }

    function clear_active_list_filters() {
        if (window.frappe) {
            frappe.route_options = null;
        }
        if (window.cur_list && cur_list.filter_area && typeof cur_list.filter_area.clear === "function") {
            cur_list.filter_area.clear();
            if (typeof cur_list.refresh === "function") {
                cur_list.refresh();
            }
        }
    }

    if (has_query_filters() && window.location.pathname.startsWith("/desk/")) {
        clean_url_query_filters();
        if (window.frappe) {
            frappe.route_options = null;
        }
        [150, 500, 1200].forEach((ms) => setTimeout(clear_active_list_filters, ms));
    }

    if (typeof frappe.get_user_settings === "function" && !frappe.__selviUserSettingsPatched) {
        frappe.__selviUserSettingsPatched = true;
        const origGetUserSettings = frappe.get_user_settings;
        frappe.get_user_settings = function (doctype, key) {
            const settings = origGetUserSettings.apply(this, arguments);
            if (settings && Array.isArray(settings.Filters)) {
                settings.Filters = [];
            }
            if (key === "Filters") {
                return [];
            }
            return settings;
        };
    }

    function patchListView() {
        const ListViewProto = frappe.views && frappe.views.ListView && frappe.views.ListView.prototype;
        if (!ListViewProto || ListViewProto.__selviListInitResetPatched) return;

        ListViewProto.__selviListInitResetPatched = true;
        const origInit = ListViewProto.init;
        if (typeof origInit === "function") {
            ListViewProto.init = async function () {
                if (this.doctype && frappe.user_settings && frappe.user_settings[this.doctype]) {
                    frappe.user_settings[this.doctype].Filters = [];
                }
                if (frappe.route_options && window.location.pathname.startsWith("/desk/")) {
                    if (this.__isInitialPageBoot !== false && isPageReload) {
                        frappe.route_options = null;
                    }
                }
                return await origInit.apply(this, arguments);
            };
        }
    }

    patchListView();
    $(document).ready(patchListView);

    window.addEventListener("popstate", () => {
        if (has_query_filters()) {
            clean_url_query_filters();
            setTimeout(clear_active_list_filters, 150);
        }
    });
})();
