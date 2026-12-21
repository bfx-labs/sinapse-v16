(function () {
    if (window.__selvi_universal_refresh_bound) return;
    window.__selvi_universal_refresh_bound = true;

    const LIST_POLL_MS = 10000;
    const REPORT_POLL_MS = 20000;
    let refreshTimer = null;
    let pendingDoctypeRefresh = null;
    let lastRefreshAt = 0;

    function getRouteParts() {
        return (typeof frappe !== "undefined" && frappe.get_route) ? (frappe.get_route() || []) : [];
    }

    function getCurrentListDoctype() {
        const route = getRouteParts();
        if (route.length >= 2 && String(route[0]).toLowerCase() === "list") {
            return route[1];
        }
        if (
            window.cur_list &&
            window.cur_list.doctype &&
            $(".list-row-container:visible, .frappe-list:visible").length > 0
        ) {
            return window.cur_list.doctype;
        }
        return null;
    }

    function isModalOpen() {
        return $(".modal.show, .modal.in").length > 0;
    }

    function isUserBusy() {
        if (isModalOpen()) return true;

        const active = document.activeElement;
        if (active && ["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName)) {
            return true;
        }

        if (
            window.cur_list &&
            typeof window.cur_list.get_checked_items === "function" &&
            window.cur_list.get_checked_items().length > 0
        ) {
            return true;
        }

        return false;
    }

    function refreshActivePage(force) {
        if (document.hidden) return;
        if (!force && isUserBusy()) return;

        const now = Date.now();
        if (!force && now - lastRefreshAt < 1200) return;

        const route = getRouteParts();
        const routeType = route[0] ? String(route[0]).toLowerCase() : "";

        // 1. Any List / Kanban / Calendar / Image view
        const listDoctype = getCurrentListDoctype();
        if (listDoctype && window.cur_list && window.cur_list.doctype === listDoctype) {
            if (typeof window.cur_list.refresh === "function") {
                lastRefreshAt = now;
                pendingDoctypeRefresh = null;
                window.cur_list.refresh();
            }
            return;
        }

        // 2. Any Query Report / Script Report
        if (
            routeType === "query-report" &&
            typeof frappe !== "undefined" &&
            frappe.query_report &&
            frappe.query_report.report_name === route[1] &&
            typeof frappe.query_report.refresh === "function"
        ) {
            lastRefreshAt = now;
            frappe.query_report.refresh();
            return;
        }

        // 3. Any Workspace / Dashboard page (refreshes Number Cards & Shortcuts)
        if (
            (routeType === "workspaces" || routeType === "workspace" || !routeType) &&
            typeof frappe !== "undefined" &&
            frappe.workspace &&
            typeof frappe.workspace.refresh === "function"
        ) {
            lastRefreshAt = now;
            frappe.workspace.refresh();
        }
    }

    function triggerStaggeredRefresh(targetDoctype) {
        if (targetDoctype) {
            pendingDoctypeRefresh = targetDoctype;
        }
        [150, 550, 1100].forEach((delay) => {
            setTimeout(() => {
                if (isModalOpen()) return;
                const currentDt = getCurrentListDoctype();
                if (targetDoctype && targetDoctype !== "__any__" && currentDt && currentDt !== targetDoctype) {
                    return;
                }
                refreshActivePage(true);
            }, delay);
        });
    }

    function scheduleRealtimeRefresh(doctype) {
        const currentDt = getCurrentListDoctype();
        if (doctype && currentDt !== doctype) {
            pendingDoctypeRefresh = doctype;
            return;
        }
        if (isModalOpen()) {
            pendingDoctypeRefresh = doctype || currentDt || "__any__";
            return;
        }
        clearTimeout(refreshTimer);
        refreshTimer = setTimeout(() => {
            refreshActivePage(true);
        }, 250);
    }

    // Flush pending list/page refresh immediately when any Quick Entry or dialog modal closes
    $(document).on("hidden.bs.modal", function () {
        const currentDt = getCurrentListDoctype();
        if (currentDt) {
            triggerStaggeredRefresh(currentDt);
        } else {
            setTimeout(() => refreshActivePage(true), 200);
        }
    });

    // Guarantee refresh after any save/insert/submit/cancel/delete RPC across all DocTypes
    $(document).ajaxSuccess(function (_event, _xhr, settings) {
        if (!settings || !settings.url) return;
        const url = String(settings.url);
        if (
            url.includes("frappe.desk.form.save.savedocs") ||
            url.includes("frappe.client.insert") ||
            url.includes("frappe.client.save") ||
            url.includes("frappe.client.delete") ||
            url.includes("frappe.desk.reportview.delete_items")
        ) {
            let savedDoctype = null;
            try {
                if (typeof settings.data === "string") {
                    const params = new URLSearchParams(settings.data);
                    const docStr = params.get("doc");
                    if (docStr) {
                        const parsed = JSON.parse(docStr);
                        savedDoctype = parsed && parsed.doctype;
                    }
                    if (!savedDoctype) {
                        savedDoctype = params.get("doctype");
                    }
                }
            } catch (e) {}

            pendingDoctypeRefresh = savedDoctype || pendingDoctypeRefresh || "__any__";
            if (!isModalOpen()) {
                triggerStaggeredRefresh(savedDoctype || "__any__");
            }
        }
    });

    function bindGlobalHooks() {
        // Real-time Socket.IO events for Lists and clean Form views
        if (typeof frappe !== "undefined" && frappe.realtime && !window.__selvi_rt_universal_bound) {
            window.__selvi_rt_universal_bound = true;

            frappe.realtime.on("list_update", (data) => {
                if (data && data.doctype) {
                    scheduleRealtimeRefresh(data.doctype);
                }
            });

            frappe.realtime.on("doc_update", (data) => {
                if (
                    data &&
                    data.doctype &&
                    data.name &&
                    window.cur_frm &&
                    cur_frm.doctype === data.doctype &&
                    cur_frm.docname === data.name &&
                    !cur_frm.is_dirty() &&
                    !isUserBusy()
                ) {
                    cur_frm.reload_doc();
                }
            });
        }

        // Refresh immediately whenever navigating between ANY pages in Desk
        if (typeof frappe !== "undefined" && frappe.router && typeof frappe.router.on === "function" && !window.__selvi_router_universal_bound) {
            window.__selvi_router_universal_bound = true;
            frappe.router.on("change", () => {
                const currentDt = getCurrentListDoctype();
                if (currentDt) {
                    triggerStaggeredRefresh(currentDt);
                } else {
                    setTimeout(() => refreshActivePage(true), 300);
                }
            });
        }
    }

    $(document).on("app_ready", bindGlobalHooks);
    bindGlobalHooks();

    window.addEventListener("popstate", () => {
        const currentDt = getCurrentListDoctype();
        if (currentDt) {
            triggerStaggeredRefresh(currentDt);
        } else {
            setTimeout(() => refreshActivePage(true), 250);
        }
    });

    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) {
            const currentDt = getCurrentListDoctype();
            if (currentDt) {
                triggerStaggeredRefresh(currentDt);
            } else {
                setTimeout(() => refreshActivePage(true), 250);
            }
        }
    });

    // Silent background polling fallback across all Lists and Reports
    setInterval(() => {
        if (document.hidden || isUserBusy()) return;
        const route = getRouteParts();
        const routeType = route[0] ? String(route[0]).toLowerCase() : "";

        if (getCurrentListDoctype()) {
            if (Date.now() - lastRefreshAt >= LIST_POLL_MS) {
                refreshActivePage(false);
            }
        } else if (routeType === "query-report") {
            if (Date.now() - lastRefreshAt >= REPORT_POLL_MS) {
                refreshActivePage(false);
            }
        }
    }, 3000);
})();
