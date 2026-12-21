(() => {
    const PRIVILEGED_ROLES = new Set(["Administrator", "Super Admin"]);

    const isPrivilegedUser = () => {
        if (frappe.session && frappe.session.user === "Administrator") return true;
        const roles = []
            .concat(frappe.user_roles || [])
            .concat((frappe.boot && frappe.boot.user && frappe.boot.user.roles) || []);
        return roles.some((r) => PRIVILEGED_ROLES.has(r));
    };

    const SELECTORS = [
        ".form-timeline",
        ".timeline-items",
        ".timeline-head",
        ".new-timeline-item",
        ".comment-box",
        ".form-footer .timeline-items",
        ".form-footer .form-timeline",
        "[data-fieldname='timeline']",
        "[data-component='timeline']"
    ].join(", ");

    const hideTimelineNodes = () => {
        if (isPrivilegedUser()) return;
        document.querySelectorAll(SELECTORS).forEach((el) => {
            if (el.style.display !== "none") {
                el.style.setProperty("display", "none", "important");
            }
        });
    };

    const startWatcher = () => {
        if (isPrivilegedUser()) return;
        hideTimelineNodes();

        if (!window._selviTimelineObserver) {
            window._selviTimelineObserver = new MutationObserver(() => {
                hideTimelineNodes();
            });
            window._selviTimelineObserver.observe(document.body, {
                childList: true,
                subtree: true
            });
        }

        if (frappe.router && typeof frappe.router.on === "function" && !window._selviTimelineRouterBound) {
            window._selviTimelineRouterBound = true;
            frappe.router.on("change", () => {
                hideTimelineNodes();
                setTimeout(hideTimelineNodes, 150);
                setTimeout(hideTimelineNodes, 500);
            });
        }
    };

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", startWatcher);
    } else {
        startWatcher();
    }
})();
