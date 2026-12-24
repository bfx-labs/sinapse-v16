(function () {
    if (window.__selvi_global_tabs_fix_v2) return;
    window.__selvi_global_tabs_fix_v2 = true;

    function injectTabCss() {
        if (document.getElementById("selvi-global-tabs-css")) return;
        const style = document.createElement("style");
        style.id = "selvi-global-tabs-css";
        style.textContent = `
            .form-tab-content > .tab-pane {
                display: none !important;
                opacity: 0 !important;
            }
            .form-tab-content > .tab-pane.active {
                display: block !important;
                opacity: 1 !important;
            }
            [data-page-route="Form/Patient Encounter"] .form-dashboard,
            [data-page-route="Form/Day Care"] .form-dashboard {
                display: none !important;
            }
            [data-page-route="Form/Patient Encounter"] .tab-pane.active .form-dashboard,
            [data-page-route="Form/Day Care"] .tab-pane.active .form-dashboard {
                display: block !important;
            }
        `;
        document.head.appendChild(style);
    }

    function getTargetSelector($link) {
        const raw = $link.attr("href") || $link.attr("data-target") || $link.attr("data-bs-target") || "";
        if (raw.startsWith("#") && raw.length > 1) return raw;
        const aria = ($link.attr("aria-controls") || "").trim();
        if (aria) return aria.startsWith("#") ? aria : "#" + aria;
        return "";
    }

    function enforceSingleActiveTab($tabs, $tabContent, targetSelector) {
        if (!$tabs.length || !$tabContent.length || !targetSelector) return;
        const $targetPane = $tabContent.children(".tab-pane").filter(function () {
            return "#" + this.id === targetSelector;
        });
        if (!$targetPane.length) return;

        $tabs.find(".nav-link").each(function () {
            const $l = $(this);
            const active = getTargetSelector($l) === targetSelector;
            $l.toggleClass("active", active).attr("aria-selected", active ? "true" : "false");
        });

        $tabContent.children(".tab-pane").each(function () {
            const active = "#" + this.id === targetSelector;
            $(this).toggleClass("active", active).toggleClass("show", active);
        });
    }

    function reconcileForm() {
        $(".form-tabs-list").each(function () {
            const $list = $(this);
            const $tabs = $list.find("#form-tabs, ul.nav").first();
            const $layout = $list.closest(".form-layout, .layout-main-section, .page-container");
            const $tabContent = $layout.find(".form-tab-content").first();
            if (!$tabs.length || !$tabContent.length) return;

            const $actives = $tabs.find(".nav-link.active");
            if ($actives.length <= 1 && $tabContent.children(".tab-pane.active").length <= 1) return;

            let chosen = "";
            const hashField = (window.location.hash || "").replace(/^#/, "").trim();
            if (hashField) {
                $tabs.find(".nav-link").each(function () {
                    const $l = $(this);
                    const sel = getTargetSelector($l);
                    if ($l.attr("data-fieldname") === hashField || sel === "#" + hashField) {
                        chosen = sel;
                    }
                });
            }
            if (!chosen) chosen = getTargetSelector($actives.first());
            if (chosen) enforceSingleActiveTab($tabs, $tabContent, chosen);
        });
    }

    function onTabActivate(e) {
        const $link = $(e.currentTarget);
        const target = getTargetSelector($link);
        if (!target) return;

        const $tabs = $link.closest("#form-tabs, ul.nav");
        const $layout = $link.closest(".form-layout, .layout-main-section, .page-container");
        const $tabContent = $layout.find(".form-tab-content").first();
        if (!$tabs.length || !$tabContent.length) return;

        enforceSingleActiveTab($tabs, $tabContent, target);
        requestAnimationFrame(() => enforceSingleActiveTab($tabs, $tabContent, target));
        setTimeout(() => enforceSingleActiveTab($tabs, $tabContent, target), 40);
    }

    injectTabCss();
    $(document).ready(injectTabCss);
    $(document).on("click.selvi_tabs shown.bs.tab.selvi_tabs", ".form-tabs-list .nav-link", onTabActivate);
    $(document).on("page-change", () => setTimeout(reconcileForm, 80));
})();
