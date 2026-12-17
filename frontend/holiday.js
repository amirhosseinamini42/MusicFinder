/* Seasonal presentation window: December through January 1 (inclusive). */
(function () {
    "use strict";
    const now = new Date();
    const month = now.getMonth();
    const day = now.getDate();
    const active = (month === 11 && day >= 1) || (month === 0 && day === 1);
    document.documentElement.classList.toggle("mfChristmasSeason", active);
})();
