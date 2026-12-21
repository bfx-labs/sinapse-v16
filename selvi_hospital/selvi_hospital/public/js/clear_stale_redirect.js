(function () {
    function clearKeys() {
        try {
            localStorage.removeItem("session_last_route");
            localStorage.removeItem("last_visited");
            Object.keys(localStorage).forEach((k) => {
                if (
                    k === "session_last_route" ||
                    k.startsWith("route_") ||
                    k.startsWith("frappe_route") ||
                    k.includes("last_visited")
                ) {
                    localStorage.removeItem(k);
                }
            });
        } catch (e) {}
        try {
            sessionStorage.clear();
        } catch (e) {}
    }

    clearKeys();

    try {
        if (window.location && window.location.pathname.startsWith("/login")) {
            const url = new URL(window.location.href);
            if (url.searchParams.has("redirect-to")) {
                url.searchParams.delete("redirect-to");
                const cleanUrl =
                    url.pathname +
                    (url.searchParams.toString() ? "?" + url.searchParams.toString() : "") +
                    url.hash;
                window.history.replaceState({}, document.title, cleanUrl);
            }
        }
    } catch (e) {}
})();
