(function () {
    const IDLE_LIMIT_MS = 5 * 60 * 1000; // 5 minutes of true inactivity
    const STORAGE_KEY = "selvi_last_user_activity_ts";
    let logging_out = false;

    function clearCachedRouteState() {
        try {
            localStorage.removeItem("session_last_route");
            localStorage.removeItem("last_visited");
            localStorage.removeItem(STORAGE_KEY);
            // Clear any cached Frappe form/route entries
            Object.keys(localStorage).forEach((k) => {
                if (k.startsWith("route_") || k.startsWith("frappe_route") || k.includes("last_visited")) {
                    localStorage.removeItem(k);
                }
            });
        } catch (e) {}
        try {
            sessionStorage.clear();
        } catch (e) {}
    }

    function performCleanLogout() {
        if (logging_out) return;
        logging_out = true;
        clearCachedRouteState();

        if (window.frappe && frappe.call) {
            frappe.call({
                method: "logout",
                callback: function () {
                    clearCachedRouteState();
                    window.location.replace("/login");
                },
                error: function () {
                    clearCachedRouteState();
                    window.location.replace("/login");
                }
            });
        } else {
            window.location.replace("/?cmd=web_logout");
        }
    }

    function patchFrappeLogout() {
        if (!window.frappe || !frappe.app) return;

        if (!frappe.app.__selviCleanLogoutPatched) {
            frappe.app.__selviCleanLogoutPatched = true;

            frappe.app.logout = function () {
                performCleanLogout();
            };

            if (typeof frappe.app.redirect_to_login === "function") {
                frappe.app.redirect_to_login = function () {
                    clearCachedRouteState();
                    window.location.replace("/login");
                };
            }
        }
    }

    function recordActivity() {
        if (logging_out) return;
        try {
            localStorage.setItem(STORAGE_KEY, String(Date.now()));
        } catch (e) {}
    }

    function checkIdle() {
        if (logging_out) return;
        if (!window.frappe || !frappe.session || frappe.session.user === "Guest") return;

        patchFrappeLogout();

        let lastTs = 0;
        try {
            lastTs = parseInt(localStorage.getItem(STORAGE_KEY) || "0", 10);
        } catch (e) {}

        if (!lastTs) {
            recordActivity();
            return;
        }

        if (Date.now() - lastTs >= IDLE_LIMIT_MS) {
            performCleanLogout();
        }
    }

    // Prevent browser Back button (bfcache) from showing cached pages after logout
    window.addEventListener("pageshow", function (event) {
        if (event.persisted) {
            window.location.reload();
        }
    });

    // If on login page, clear any leftover route cache and strip ?redirect-to=
    if (window.location.pathname === "/login") {
        clearCachedRouteState();
        if (window.location.search && window.location.search.includes("redirect-to")) {
            window.history.replaceState(null, "", "/login");
        }
    }

    // Initialize timestamp & patch logout as soon as Desk loads
    recordActivity();
    patchFrappeLogout();
    document.addEventListener("DOMContentLoaded", patchFrappeLogout);
    if (window.$) {
        $(document).on("page-change app_ready", patchFrappeLogout);
    }

    // Reset timer on real human interaction
    ["mousemove", "mousedown", "keydown", "scroll", "touchstart", "click"].forEach((evt) => {
        window.addEventListener(evt, recordActivity, { passive: true });
    });

    // Sync across multiple open tabs (if one tab logs out, redirect other tabs cleanly)
    window.addEventListener("storage", (e) => {
        if (e.key === STORAGE_KEY) {
            if (!e.newValue && window.frappe && frappe.session && frappe.session.user !== "Guest") {
                clearCachedRouteState();
                window.location.replace("/login");
            } else if (e.newValue) {
                logging_out = false;
            }
        }
    });

    // Check every 15 seconds
    setInterval(checkIdle, 15000);
})();
