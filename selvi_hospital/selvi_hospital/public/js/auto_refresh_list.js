(function () {
    if (window.__selvi_universal_refresh_v2) return;
    window.__selvi_universal_refresh_v2 = true;

    const LIST_POLL_MS = 4000;
    const REPORT_POLL_MS = 20000;
    let refreshTimer = null;
    let lastRefreshAt = 0;
    let lastTypingAt = 0;
    let lastSignatureByDt = {};
    let pollInFlight = false;

    $(document).on("keydown input", "input, textarea, select", function () {
        lastTypingAt = Date.now();
    });

    function getRouteParts() {
        return (typeof frappe !== "undefined" && frappe.get_route) ? (frappe.get_route() || []) : [];
    }

    function getCurrentListDoctype() {
        const route = getRouteParts();
        if (route.length >= 2 && String(route[0]).toLowerCase() === "list") {
            return route[1];
        }
        return null;
    }

    function getActiveListView(expectedDt) {
        const dt = expectedDt || getCurrentListDoctype();
        if (!dt) return null;
        const pageLv = window.cur_page && cur_page.page && cur_page.page.list_view;
        if (pageLv && pageLv.doctype === dt) return pageLv;
        if (window.cur_list && cur_list.doctype === dt) return cur_list;
        return null;
    }

    function isModalOpen() {
        return $(".modal.show, .modal.in").length > 0;
    }

    function isUserActivelyEditing() {
        if (isModalOpen()) return true;
        if ($("ul.awesomplete:visible:not([hidden])").length > 0) return true;
        if (Date.now() - lastTypingAt < 2500) return true;

        const lv = getActiveListView();
        if (lv && typeof lv.get_checked_items === "function" && lv.get_checked_items().length > 0) {
            return true;
        }
        const active = document.activeElement;
        if (active && (active.tagName === "TEXTAREA" || active.isContentEditable)) {
            return true;
        }
        return false;
    }

    function refreshActivePage(force) {
        if (document.hidden) return;
        if (!force && isUserActivelyEditing()) return;

        const now = Date.now();
        if (!force && now - lastRefreshAt < 1000) return;

        const route = getRouteParts();
        const routeType = route[0] ? String(route[0]).toLowerCase() : "";

        const listDoctype = getCurrentListDoctype();
        if (listDoctype) {
            const lv = getActiveListView(listDoctype);
            if (lv && typeof lv.refresh === "function") {
                lastRefreshAt = now;
                lv.refresh();
            }
            return;
        }

        if (
            routeType === "query-report" &&
            frappe.query_report &&
            frappe.query_report.report_name === route[1] &&
            typeof frappe.query_report.refresh === "function"
        ) {
            lastRefreshAt = now;
            frappe.query_report.refresh();
            return;
        }

        if (
            (routeType === "workspaces" || routeType === "workspace" || !routeType) &&
            frappe.workspace &&
            typeof frappe.workspace.refresh === "function"
        ) {
            lastRefreshAt = now;
            frappe.workspace.refresh();
        }
    }

    function scheduleRealtimeRefresh(doctype) {
        const currentDt = getCurrentListDoctype();
        if (doctype && currentDt !== doctype) return;
        if (isModalOpen()) return;
        clearTimeout(refreshTimer);
        refreshTimer = setTimeout(() => refreshActivePage(true), 200);
    }

    function checkListChangesAndRefresh() {
        if (document.hidden || pollInFlight || isUserActivelyEditing()) return;
        const dt = getCurrentListDoctype();
        if (!dt) return;
        const lv = getActiveListView(dt);
        if (!lv) return;

        const filters = typeof lv.get_filters_for_args === "function" ? lv.get_filters_for_args() : [];
        const sigKey = dt + "::" + JSON.stringify(filters || []);
        pollInFlight = true;

        Promise.all([
            new Promise((resolve) => {
                frappe.call({
                    method: "frappe.client.get_count",
                    args: { doctype: dt, filters: filters },
                    silent: true,
                    callback: (r) => resolve(r && r.message),
                    error: () => resolve(null),
                });
            }),
            new Promise((resolve) => {
                frappe.call({
                    method: "frappe.client.get_list",
                    args: {
                        doctype: dt,
                        fields: ["name", "modified"],
                        filters: filters,
                        order_by: "modified desc",
                        limit_page_length: 1,
                    },
                    silent: true,
                    callback: (r) => resolve(r && r.message && r.message[0] ? r.message[0] : null),
                    error: () => resolve(null),
                });
            }),
        ]).then(([count, latest]) => {
            if (count === null) return;
            const sig = `${count}|${latest ? latest.name : ""}|${latest ? latest.modified : ""}`;
            if (!(sigKey in lastSignatureByDt)) {
                // Record baseline without triggering an extra refresh on initial load
                lastSignatureByDt[sigKey] = sig;
                return;
            }
            if (lastSignatureByDt[sigKey] !== sig) {
                lastSignatureByDt[sigKey] = sig;
                if (!isUserActivelyEditing() && getCurrentListDoctype() === dt) {
                    lastRefreshAt = Date.now();
                    lv.refresh();
                }
            }
        }).finally(() => {
            pollInFlight = false;
        });
    }

    // Immediately refresh when Quick Entry or any modal closes
    $(document).on("hidden.bs.modal", function () {
        const dt = getCurrentListDoctype();
        if (dt) setTimeout(() => refreshActivePage(true), 200);
    });

    // Catch all Desk and custom app mutations (save/insert/cancel/delete)
    $(document).ajaxSuccess(function (_event, _xhr, settings) {
        if (!settings || !settings.url) return;
        const url = String(settings.url);
        if (
            url.includes("frappe.desk.form.save.savedocs") ||
            url.includes("frappe.desk.form.save.cancel") ||
            url.includes("frappe.client.insert") ||
            url.includes("frappe.client.save") ||
            url.includes("frappe.client.delete") ||
            url.includes("frappe.desk.reportview.delete_items") ||
            url.includes("selvi_hospital.patient_appointment_delete.delete_visit_entry") ||
            url.includes("selvi_hospital.sales_invoice_delete.delete_cancelled_sales_invoice") ||
            url.includes("write_off_expired_batch")
        ) {
            setTimeout(() => {
                if (!isModalOpen() && getCurrentListDoctype()) {
                    refreshActivePage(true);
                }
            }, 250);
        }
    });

    function bindGlobalHooks() {
        if (typeof frappe !== "undefined" && frappe.realtime && !window.__selvi_rt_universal_v2) {
            window.__selvi_rt_universal_v2 = true;

            frappe.realtime.on("list_update", (data) => {
                if (data && data.doctype) scheduleRealtimeRefresh(data.doctype);
            });

            frappe.realtime.on("doc_update", (data) => {
                if (
                    data && data.doctype && data.name &&
                    window.cur_frm && cur_frm.doctype === data.doctype &&
                    cur_frm.docname === data.name && !cur_frm.is_dirty() &&
                    !isUserActivelyEditing()
                ) {
                    cur_frm.reload_doc();
                }
            });
        }

        if (typeof frappe !== "undefined" && frappe.router && typeof frappe.router.on === "function" && !window.__selvi_router_universal_v2) {
            window.__selvi_router_universal_v2 = true;
            frappe.router.on("change", () => {
                const dt = getCurrentListDoctype();
                if (!dt) return;
                setTimeout(() => {
                    const lv = getActiveListView(dt);
                    if (!lv) return;
                    // Avoid double-fetching a list that literally just initialized
                    if (lv.__selvi_init_at && Date.now() - lv.__selvi_init_at < 500) return;
                    lastRefreshAt = Date.now();
                    lv.refresh();
                }, 150);
            });
        }
    }

    $(document).on("app_ready", bindGlobalHooks);
    bindGlobalHooks();

    window.addEventListener("popstate", () => {
        if (getCurrentListDoctype()) setTimeout(() => refreshActivePage(true), 200);
    });

    document.addEventListener("visibilitychange", () => {
        if (!document.hidden && getCurrentListDoctype()) {
            setTimeout(() => refreshActivePage(true), 150);
        }
    });

    // Lightweight change-detection poll (fallback when Socket.IO is unavailable over LAN)
    setInterval(() => {
        if (document.hidden) return;
        const route = getRouteParts();
        const routeType = route[0] ? String(route[0]).toLowerCase() : "";
        if (getCurrentListDoctype()) {
            checkListChangesAndRefresh();
        } else if (routeType === "query-report" && Date.now() - lastRefreshAt >= REPORT_POLL_MS) {
            refreshActivePage(false);
        }
    }, LIST_POLL_MS);
})();
