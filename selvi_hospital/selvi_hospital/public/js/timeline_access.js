(() => {
    const ALLOWED_ROLES = new Set(["Administrator", "Super Admin"]);

    const canSeeTimeline = () => {
        const user = (window.frappe && frappe.session && frappe.session.user) || "";
        if (user === "Administrator") return true;
        const roles = []
            .concat((window.frappe && frappe.user_roles) || [])
            .concat((window.frappe && frappe.boot && frappe.boot.user && frappe.boot.user.roles) || []);
        return roles.some((r) => ALLOWED_ROLES.has(r));
    };

    const applyTimelineCss = () => {
        if (!window.frappe || !frappe.session) {
            setTimeout(applyTimelineCss, 150);
            return;
        }
        if (canSeeTimeline()) return;
        if (document.getElementById("selvi-hide-timeline-css")) return;

        const style = document.createElement("style");
        style.id = "selvi-hide-timeline-css";
        style.textContent = `
            .form-footer,
            .new-timeline,
            .comment-box,
            .form-timeline,
            .timeline-items,
            .timeline-head,
            .timeline-message-box,
            .new-timeline-item {
                display: none !important;
            }
        `;
        document.head.appendChild(style);
    };

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", applyTimelineCss);
    } else {
        applyTimelineCss();
    }
})();

(() => {
    const isAdminOrSuper = () => {
        const u = (window.frappe && frappe.session && frappe.session.user) || "";
        if (u === "Administrator") return true;
        const r = [].concat((window.frappe && frappe.user_roles) || []).concat((window.frappe && frappe.boot && frappe.boot.user && frappe.boot.user.roles) || []);
        return r.includes("Super Admin");
    };

    const isPharmacyView = () => {
        const path = ((window.location && window.location.pathname) || "").toLowerCase();
        const route = ((window.frappe && frappe.get_route && frappe.get_route()) || []).map((x) => String(x || "").toLowerCase());
        return path.endsWith("/pharmacy") || path.includes("/pharmacy/") || route.includes("pharmacy");
    };

    const openFloatModal = (info, onSaved) => {
        if (info.has_entry && !isAdminOrSuper()) {
            frappe.msgprint(__("Today's Opening Balance ({0}) is locked. Only Administrator or Super Admin can edit it.", [format_currency(info.opening_change || 0, "INR")]));
            return;
        }
        const d = new frappe.ui.Dialog({
            title: __("Opening Balance ({0})", [info.date]),
            fields: [
                {
                    fieldname: "amount",
                    fieldtype: "Currency",
                    label: __("Opening Change Amount"),
                    reqd: 1,
                    default: info.opening_change || 0
                }
            ],
            primary_action_label: __("Save"),
            primary_action: async (vals) => {
                d.hide();
                const res = await frappe.call({
                    method: "selvi_hospital.sales_invoice_delete.set_today_cash_float",
                    args: { amount: vals.amount, posting_date: info.date }
                });
                frappe.show_alert({ message: __("Opening Balance saved"), indicator: "green" });
                if (onSaved && res.message) onSaved(res.message);
            }
        });
        d.show();
    };

    const mountBar = (info) => {
        if (document.getElementById("selvi-pharmacy-float-bar")) return;
        const container =
            document.querySelector(".workspace-page-layout .codex-editor") ||
            document.querySelector(".layout-main-section-wrapper .layout-main-section") ||
            document.querySelector(".page-body .page-wrapper");
        if (!container) return;

        const fmt = (v) => format_currency(v || 0, "INR");

        const bar = document.createElement("div");
        bar.id = "selvi-pharmacy-float-bar";
        bar.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:12px;max-width:960px;margin:12px auto 4px auto;padding:10px 14px;border-radius:8px;background:#f8fafc;border:1px solid #cbd5e1;";

        const badge = document.createElement("div");
        badge.id = "selvi-pharmacy-float-badge";
        badge.style.cssText = "font-size:13px;font-weight:600;color:#1e293b;";
        const renderText = () => {
            const stripHtml = (s) => String(s || "").replace(/<[^>]*>/g, "").trim(); const cleanAmt = String(fmt(info.opening_change || 0)).replace(/<[^>]*>/g, "").trim();
				badge.textContent = `Today Opening Balance: ${cleanAmt}`;
        };
        renderText();

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-sm btn-primary";
        btn.textContent = "Opening Balance";
        btn.onclick = () => openFloatModal(info, (updated) => {
            Object.assign(info, updated);
            renderText();
        });

        bar.appendChild(badge);
        bar.appendChild(btn);
        container.prepend(bar);
    };

    let _selviFloatSyncing = false;
    const syncWidget = async () => {
        if (!window.frappe || !frappe.session || frappe.session.user === "Guest") return;
        const old = document.getElementById("selvi-pharmacy-float-bar");
        if (!isPharmacyView()) {
            if (old) old.remove();
            return;
        }
        if (old && document.body.contains(old)) return;
        if (_selviFloatSyncing) return;
        _selviFloatSyncing = true;
        try {
            const res = await frappe.call({ method: "selvi_hospital.sales_invoice_delete.get_today_cash_float" });
            mountBar(res.message || {});
        } finally {
            _selviFloatSyncing = false;
        }
    };

    if (window.frappe && frappe.router && typeof frappe.router.on === "function") {
        frappe.router.on("change", () => setTimeout(syncWidget, 250));
    }
    $(document).ready(() => setTimeout(syncWidget, 300));
    setInterval(syncWidget, 800);
})();
