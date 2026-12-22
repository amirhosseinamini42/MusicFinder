(function (window, document) {
    "use strict";

    const HAT_LOGO = "/assets/musicfinder-mark.svg";
    const SCARF_LOGO = "/assets/musicfinder-mark-scarf.svg";
    const SCARF_START = new Date(2027, 0, 3, 0, 0, 0, 0);

    function logoUrlForDate(date) {
        const localDate = date instanceof Date ? date : new Date(date);
        return localDate.getTime() >= SCARF_START.getTime() ? SCARF_LOGO : HAT_LOGO;
    }

    function apply() {
        const logo = logoUrlForDate(new Date());
        document.querySelectorAll("[data-mf-seasonal-logo]").forEach(image => {
            if (image.getAttribute("src") !== logo) image.setAttribute("src", logo);
        });
        document.querySelectorAll('link[rel~="icon"]').forEach(link => {
            if (link.getAttribute("href") !== logo) link.setAttribute("href", logo);
        });
    }

    function scheduleNextLocalMidnight() {
        const now = new Date();
        const nextMidnight = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 0, 0, 1);
        window.setTimeout(() => {
            apply();
            scheduleNextLocalMidnight();
        }, Math.max(1000, nextMidnight.getTime() - now.getTime()));
    }

    window.MFSeasonalBrand = Object.freeze({ logoUrl: () => logoUrlForDate(new Date()), logoUrlForDate, apply });
    apply();
    document.addEventListener("visibilitychange", () => { if (!document.hidden) apply(); });
    scheduleNextLocalMidnight();
})(window, document);
