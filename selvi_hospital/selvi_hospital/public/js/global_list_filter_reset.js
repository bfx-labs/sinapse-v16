(function () {
    const IGNORED_QUERY_KEYS = new Set(["page", "limit", "start", "view", "order_by", "sort_order"]);

    function isHardReload() {
        try {
            const entries = window.performance.getEntriesByType("navigation");
            return entries.length > 0 && entries[0].type === "reload";
        } catch (e) {
            return false;
        }
    }

    function hasQueryFilters() {
        if (!window.location || !window.location.search) return false;
        const params = new URLSearchParams(window.location.search);
        for (const key of params.keys()) {
            if (!IGNORED_QUERY_KEYS.has(key)) return true;
        }
        return false;
    }

    function cleanUrlQueryFilters() {
        if (!hasQueryFilters() || !window.history.replaceState) return;
        const cleanUrl = window.location.pathname + (window.location.hash || "");
        window.history.replaceState({}, document.title, cleanUrl);
    }

    function stripFiltersFromSettings(obj) {
        if (!obj || typeof obj !== "object") return obj;
        if (Array.isArray(obj.Filters)) obj.Filters = [];
        if (Array.isArray(obj.filters)) obj.filters = [];
        if (obj.List && typeof obj.List === "object") {
            if (Array.isArray(obj.List.Filters)) obj.List.Filters = [];
            if (Array.isArray(obj.List.filters)) obj.List.filters = [];
        }
        return obj;
    }

    function getActiveListView(doctype) {
        const pageLv = window.cur_page && cur_page.page && cur_page.page.list_view;
        if (pageLv && (!doctype || pageLv.doctype === doctype)) return pageLv;
        if (window.cur_list && (!doctype || cur_list.doctype === doctype)) return cur_list;
        return null;
    }

    function normDt(val) {
        return String(val || "").toLowerCase().replace(/[\s_-]+/g, "");
    }

    function parseHrefQuery(href) {
        try {
            const u = new URL(href, window.location.origin);
            const out = {};
            let found = false;
            u.searchParams.forEach((v, k) => {
                if (!IGNORED_QUERY_KEYS.has(k) && v !== "") {
                    out[k] = v;
                    found = true;
                }
            });
            return found ? out : null;
        } catch (e) {
            return null;
        }
    }

    window.__selvi_pending_route_opts = null;
    window.__selvi_sidebar_clicked_at = 0;

    window.__selvi_get_pending_route_opts = function (doctype) {
        const p = window.__selvi_pending_route_opts;
        if (!p || Date.now() - p.at > 4000) return null;
        if (p.doctype && doctype && normDt(p.doctype) !== normDt(doctype)) return null;
        return p.opts;
    };

    window.__selvi_clear_pending_route_opts = function () {
        window.__selvi_pending_route_opts = null;
    };

    // Track real sidebar clicks vs Form/Dashboard connection clicks BEFORE Frappe clears route_options
    document.addEventListener("click", function (e) {
        const target = e.target && e.target.closest ? e.target.closest("a, button, .sidebar-item-container") : null;
        if (!target) return;

        if (target.closest(".body-sidebar, .desk-sidebar, .layout-side-section, .standard-sidebar")) {
            window.__selvi_sidebar_clicked_at = Date.now();
            window.__selvi_pending_route_opts = null;
            return;
        }

        const link = target.closest(".document-link a, .form-dashboard a, a[href]");
        if (link && link.getAttribute("href")) {
            const q = parseHrefQuery(link.getAttribute("href"));
            const dtAttr = link.closest("[data-doctype]") ? link.closest("[data-doctype]").getAttribute("data-doctype") : null;
            if (q) {
                window.__selvi_pending_route_opts = { doctype: dtAttr, opts: q, at: Date.now() };
            }
        }
    }, true);

    // Clear URL/route filters ONLY on browser hard reload (F5 / Ctrl+R)
    const hardReloadPending = isHardReload();
    let initialBootHandled = false;
    if (hardReloadPending && hasQueryFilters()) {
        if (window.location.pathname.startsWith("/desk/") || window.location.pathname.startsWith("/app/")) {
            cleanUrlQueryFilters();
            if (window.frappe) frappe.route_options = null;
        }
    }

    function patchFrappeCore() {
        if (typeof frappe === "undefined") return;

        // Capture frappe.route_options synchronously when set_route runs
        if (typeof frappe.set_route === "function" && !frappe.__selviSetRoutePatched) {
            frappe.__selviSetRoutePatched = true;
            const origSetRoute = frappe.set_route;
            frappe.set_route = function () {
                const args = Array.prototype.slice.call(arguments);
                const ro = frappe.route_options;
                if (ro && typeof ro === "object" && Object.keys(ro).length > 0) {
                    const lastArg = args[args.length - 1];
                    let dt = args.length >= 2 ? args[1] : args[0];
                    if (Array.isArray(args[0])) dt = args[0][1] || args[0][0];
                    if (typeof lastArg === "object" && lastArg !== null && !Array.isArray(lastArg)) {
                        window.__selvi_pending_route_opts = { doctype: dt, opts: Object.assign({}, ro, lastArg), at: Date.now() };
                    } else {
                        window.__selvi_pending_route_opts = { doctype: dt, opts: Object.assign({}, ro), at: Date.now() };
                    }
                }
                return origSetRoute.apply(this, arguments);
            };
        }

        if (typeof frappe.get_user_settings === "function" && !frappe.__selviUserSettingsPatched) {
            frappe.__selviUserSettingsPatched = true;
            const origGet = frappe.get_user_settings;
            frappe.get_user_settings = function (doctype, key) {
                if (key === "Filters" || key === "filters") return [];
                return stripFiltersFromSettings(origGet.apply(this, arguments));
            };
        }

        if (frappe.model && frappe.model.user_settings && !frappe.model.user_settings.__selviSavePatched) {
            frappe.model.user_settings.__selviSavePatched = true;
            const origSave = frappe.model.user_settings.save;
            frappe.model.user_settings.save = function (doctype, key, value) {
                if (key === "Filters" || key === "filters") return origSave.call(this, doctype, key, []);
                if (value && typeof value === "object") {
                    const cloned = Object.assign({}, value);
                    if (Array.isArray(cloned.Filters)) cloned.Filters = [];
                    if (Array.isArray(cloned.filters)) cloned.filters = [];
                    if (cloned.List && typeof cloned.List === "object") {
                        cloned.List = Object.assign({}, cloned.List, { filters: [], Filters: [] });
                    }
                    return origSave.call(this, doctype, key, cloned);
                }
                return origSave.call(this, doctype, key, value);
            };
        }
    }

    function patchListView() {
        const ListViewProto = frappe.views && frappe.views.ListView && frappe.views.ListView.prototype;
        if (!ListViewProto || ListViewProto.__selviListResetV3) return;
        ListViewProto.__selviListResetV3 = true;

        const origInit = ListViewProto.init;
        if (typeof origInit === "function") {
            ListViewProto.init = async function () {
                if (this.doctype && frappe.user_settings && frappe.user_settings[this.doctype]) {
                    stripFiltersFromSettings(frappe.user_settings[this.doctype]);
                }
                if (this.doctype === "Patient Appointment") {
                    if (this.settings) this.settings.filters = [];
                    if (frappe.listview_settings["Patient Appointment"]) {
                        frappe.listview_settings["Patient Appointment"].filters = [];
                    }
                }
                if (!initialBootHandled) {
                    initialBootHandled = true;
                    if (hardReloadPending) frappe.route_options = null;
                }
                this.__selvi_init_at = Date.now();
                return await origInit.apply(this, arguments);
            };
        }
    }

    function handleRouteChange() {
        if (typeof frappe === "undefined" || !frappe.get_route) return;
        const route = frappe.get_route() || [];
        if (String(route[0] || "").toLowerCase() !== "list" || !route[1]) return;

        const doctype = route[1];
        const lv = getActiveListView(doctype);
        if (!lv) return;

        // Do not clobber a ListView that just initialized or just applied link filters
        if (lv.__selvi_init_at && Date.now() - lv.__selvi_init_at < 800) return;
        if (lv.__selvi_applied_route_at && Date.now() - lv.__selvi_applied_route_at < 1500) return;

        const pending = window.__selvi_get_pending_route_opts(doctype);
        const hasRo = Boolean(frappe.route_options && Object.keys(frappe.route_options).length > 0);
        if (pending || hasRo || hasQueryFilters()) {
            if (doctype === "Patient Appointment" && typeof window.__selvi_apply_pa_route_filters === "function") {
                window.__selvi_apply_pa_route_filters(lv);
            }
            return;
        }

        // Clear stale filters only on a fresh sidebar click (never when returning with active link filters)
        const clickedSidebarRecently = Date.now() - window.__selvi_sidebar_clicked_at < 2500;
        if (!clickedSidebarRecently) return;

        if (doctype === "Patient Appointment" && typeof window.__selvi_reset_pa_list_on_enter === "function") {
            window.__selvi_reset_pa_list_on_enter(lv);
            return;
        }
        const fa = lv.filter_area;
        if (fa && typeof fa.get === "function" && fa.get().length > 0) {
            Promise.resolve(fa.clear()).then(() => {
                if (typeof lv.refresh === "function") lv.refresh();
            });
        }
    }

    function bindAll() {
        patchFrappeCore();
        patchListView();
        if (typeof frappe !== "undefined" && frappe.router && !window.__selvi_filter_reset_router_v3) {
            window.__selvi_filter_reset_router_v3 = true;
            frappe.router.on("change", () => setTimeout(handleRouteChange, 30));
        }
    }

    bindAll();
    $(document).ready(bindAll);$(document).on("app_ready", bindAll);
})();
