(function () {
    if (window.__selvi_si_loader_v1) return;
    window.__selvi_si_loader_v1 = true;

    let active = false;
    let openedAt = 0;
    let lastQuietAt = 0;
    let activeAjax = 0;
    let pendingPromises = 0;
    let pollId = null;
    let safetyTimer = null;
    let hasEnteredNewSI = false;

    const MIN_HOLD_MS = 1200;
    const QUIET_MS = 450;
    const MAX_HOLD_MS = 12000;

    function ensureOverlay() {
        let el = document.getElementById("selvi-si-hydration-overlay");
        if (el) return el;
        const style = document.createElement("style");
        style.id = "selvi-si-hydration-style";
        style.textContent = `
            #selvi-si-hydration-overlay {
                position: fixed;
                inset: 0;
                z-index: 99999;
                background: rgba(255, 255, 255, 0.96);
                backdrop-filter: blur(3px);
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                gap: 14px;
                opacity: 0;
                pointer-events: none;
                transition: opacity 180ms ease;
            }
            #selvi-si-hydration-overlay.selvi-show {
                opacity: 1;
                pointer-events: all;
            }
            #selvi-si-hydration-overlay .selvi-si-spinner {
                width: 34px;
                height: 34px;
                border: 3px solid #e2e8f0;
                border-top-color: #171717;
                border-radius: 50%;
                animation: selviSiSpin 0.7s linear infinite;
            }
            #selvi-si-hydration-overlay .selvi-si-msg {
                font-size: 14px;
                font-weight: 500;
                color: #1f2937;
            }
            @keyframes selviSiSpin {
                to { transform: rotate(360deg); }
            }
        `;
        document.head.appendChild(style);
        el = document.createElement("div");
        el.id = "selvi-si-hydration-overlay";
        el.innerHTML = `<div class="selvi-si-spinner"></div><div class="selvi-si-msg">Preparing Sales Invoice...</div>`;
        document.body.appendChild(el);
        return el;
    }

    function showLoader(msg) {
        const el = ensureOverlay();
        el.querySelector(".selvi-si-msg").textContent = msg || "Preparing Sales Invoice...";
        el.classList.add("selvi-show");
        if (!active) {
            active = true;
            openedAt = Date.now();
            lastQuietAt = 0;
            hasEnteredNewSI = false;
            clearTimeout(safetyTimer);
            safetyTimer = setTimeout(hideLoader, MAX_HOLD_MS);
            clearInterval(pollId);
            pollId = setInterval(checkSettled, 120);
        }
    }

    function hideLoader() {
        active = false;
        clearInterval(pollId);
        clearTimeout(safetyTimer);
        const el = document.getElementById("selvi-si-hydration-overlay");
        if (el) el.classList.remove("selvi-show");
    }

    function isModalErrorVisible() {
        return $(".modal.show, .modal.in").length > 0 && !hasEnteredNewSI;
    }

    function checkSettled() {
        if (!active) return;
        const elapsed = Date.now() - openedAt;
        if (elapsed >= MAX_HOLD_MS) return hideLoader();
        if (isModalErrorVisible() && activeAjax === 0 && pendingPromises === 0) return hideLoader();

        // If user clicked Create -> Sales Invoice but route never moved to new SI
        if (!hasEnteredNewSI && elapsed >= 3500 && activeAjax === 0 && pendingPromises === 0) {
            return hideLoader();
        }

        if (activeAjax === 0 && pendingPromises === 0 && hasEnteredNewSI && elapsed >= MIN_HOLD_MS) {
            if (!lastQuietAt) lastQuietAt = Date.now();
            if (Date.now() - lastQuietAt >= QUIET_MS) {
                hideLoader();
            }
        } else {
            lastQuietAt = 0;
        }
    }

    // Track global AJAX calls during Sales Invoice hydration
    $(document).ajaxSend(function (_ev, _xhr, settings) {
        const url = String((settings && settings.url) || "");
        if (url.includes("frappe.client.get_count")) return;
        activeAjax += 1;
        lastQuietAt = 0;
    });
    $(document).ajaxComplete(function (_ev, _xhr, settings) {
        const url = String((settings && settings.url) || "");
        if (url.includes("frappe.client.get_count")) return;
        activeAjax = Math.max(0, activeAjax - 1);
    });

    // Helper for Client Scripts to hold the curtain until async loops finish
    window.__selvi_si_track_promise = function (promise) {
        pendingPromises += 1;
        lastQuietAt = 0;
        return Promise.resolve(promise).finally(() => {
            pendingPromises = Math.max(0, pendingPromises - 1);
        });
    };

    window.__selvi_si_show_loader = showLoader;
    window.__selvi_si_hide_loader = hideLoader;

    // 1. Trigger immediately on clicking Create -> Sales Invoice or "+" on Connections from Encounter/IP/Day Care
    document.addEventListener("click", function (e) {
        const btn = e.target && e.target.closest ? e.target.closest("button, a") : null;
        if (!btn) return;
        const route = (typeof frappe !== "undefined" && frappe.get_route) ? (frappe.get_route() || []) : [];
        if (String(route[0] || "") !== "Form") return;
        const srcDt = route[1];
        if (!["Patient Encounter", "Inpatient Record", "Day Care"].includes(srcDt)) return;

        const txt = (btn.textContent || "").trim();
        const isConnPlus = btn.matches(".btn-new") && btn.closest(".document-link[data-doctype=\"Sales Invoice\"]");
        if (isConnPlus || txt === "Sales Invoice" || txt === "Create Sales Invoice") {
            showLoader("Preparing Sales Invoice...");
        }
    }, true);

    // 2. Also trigger when landing on a pre-populated new Sales Invoice form
    frappe.ui.form.on("Sales Invoice", {
        onload(frm) {
            if (!frm.is_new()) return;
            const hasSource = Boolean(
                frm.doc.custom_perscription ||
                frm.doc.custom_inpatient_record ||
                frm.doc.custom_patient_appointment ||
                (frm.doc.items || []).some((r) => r && r.item_code) ||
                (frappe.route_options && (
                    frappe.route_options.custom_perscription ||
                    frappe.route_options.custom_inpatient_record ||
                    frappe.route_options.patient_encounter
                ))
            );
            if (hasSource || active) {
                if (!active) showLoader("Preparing Sales Invoice...");
                hasEnteredNewSI = true;
                openedAt = Date.now();
                lastQuietAt = 0;
            }
        },
        refresh(frm) {
            if (active && frm.is_new()) {
                hasEnteredNewSI = true;
            } else if (active && !frm.is_new()) {
                hideLoader();
            }
        },
    });
})();
