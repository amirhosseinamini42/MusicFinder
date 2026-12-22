(function (window, document) {
    "use strict";

    // Seasonal decoration must never replace the MusicFinder brand asset or favicon.
    function isWinterHoliday(date) {
        const month = date.getMonth();
        const day = date.getDate();
        return (month === 11 && day >= 1) || (month === 0 && day === 1);
    }

    function apply() {
        const active = isWinterHoliday(new Date());
        document.documentElement.classList.toggle("mfSantaHatSeason", active);
        document.querySelectorAll(".logoInitial").forEach(initial => {
            initial.setAttribute("data-seasonal-decoration", active ? "santa-hat" : "none");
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

    window.MFSeasonalBrand = Object.freeze({ apply, isWinterHoliday });
    apply();
    document.addEventListener("visibilitychange", () => { if (!document.hidden) apply(); });
    scheduleNextLocalMidnight();
})(window, document);
