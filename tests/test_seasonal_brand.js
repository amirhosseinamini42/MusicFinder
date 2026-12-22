const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const test = require("node:test");

const root = path.resolve(__dirname, "..");
const source = fs.readFileSync(path.join(root, "frontend/assets/js/core/seasonal-brand.js"), "utf8");

function loadBrand() {
    const classes = new Set();
    const initial = [{ attributes: {}, setAttribute(name, value) { this.attributes[name] = value; } }];
    const images = [{ src: "/favicon-192x192.png", setAttribute(name, value) { if (name === "src") this.src = value; } }];
    const icons = [{ href: "/favicon.svg", setAttribute(name, value) { if (name === "href") this.href = value; } }];
    const document = {
        hidden: false,
        documentElement: { classList: { toggle(name, active) { if (active) classes.add(name); else classes.delete(name); } } },
        querySelectorAll(selector) {
            if (selector === ".logoInitial") return initial;
            if (selector === "[data-mf-seasonal-logo]") return images;
            if (selector === 'link[rel~="icon"]') return icons;
            return [];
        },
        addEventListener() {}
    };
    const window = { setTimeout() { return 1; } };
    class FixedDate extends Date {
        constructor(...args) { super(...(args.length ? args : [2026, 11, 22, 12, 0, 0])); }
    }
    vm.runInNewContext(source, { window, document, Date: FixedDate, Object });
    return { brand: window.MFSeasonalBrand, classes, initial, images, icons };
}

test("the seasonal Santa hat is limited to the winter holiday window", () => {
    const { brand } = loadBrand();
    assert.equal(brand.isWinterHoliday(new Date(2026, 11, 22, 12)), true);
    assert.equal(brand.isWinterHoliday(new Date(2027, 0, 1, 23, 59, 59)), true);
    assert.equal(brand.isWinterHoliday(new Date(2027, 0, 2, 0, 0, 0)), false);
});

test("brand apply decorates only the M and never replaces the logo or favicon", () => {
    const { brand, classes, initial, images, icons } = loadBrand();
    brand.apply();
    assert.equal(classes.has("mfSantaHatSeason"), true);
    assert.equal(initial[0].attributes["data-seasonal-decoration"], "santa-hat");
    assert.equal(Object.keys(initial[0].attributes).length, 1);
    assert.equal(images[0].src, "/favicon-192x192.png");
    assert.equal(icons[0].href, "/favicon.svg");
});

test("all primary pages load the shared winter tokens and seasonal brand controller", () => {
    for (const page of ["index.html", "podcasts.html", "updates.html", "admin.html"]) {
        const html = fs.readFileSync(path.join(root, "frontend", page), "utf8");
        assert.match(html, /\/assets\/css\/theme\.css/);
        assert.match(html, /\/assets\/js\/core\/seasonal-brand\.js/);
    }
});

test("shared winter theme exposes the semantic palette and reduced-motion fallback", () => {
    const css = fs.readFileSync(path.join(root, "frontend/assets/css/theme.css"), "utf8");
    for (const token of ["--mf-color-bg-canvas", "--mf-color-bg-surface", "--mf-color-bg-elevated", "--mf-color-text-primary", "--mf-color-accent-primary", "--mf-color-border-subtle"]) {
        assert.ok(css.includes(token), `missing design token ${token}`);
    }
    assert.match(css, /prefers-reduced-motion:\s*reduce/);
    assert.match(css, /#17110d/);
    assert.match(css, /winter-street\.svg/);
    assert.match(css, /\.logoInitial::before/);
});

test("all primary pages keep the original vinyl logo asset and place the hat on the M", () => {
    for (const page of ["index.html", "podcasts.html", "updates.html", "admin.html"]) {
        const html = fs.readFileSync(path.join(root, "frontend", page), "utf8");
        assert.match(html, /src="\/favicon-192x192\.png"/);
        assert.match(html, /class="logoInitial">M<\/span>/);
        assert.doesNotMatch(html, /data-mf-seasonal-logo/);
    }
});

test("shared SVG sprite includes the icons used by navigation and results", () => {
    const sprite = fs.readFileSync(path.join(root, "frontend/assets/icons.svg"), "utf8");
    for (const icon of ["menu", "music", "user", "disc", "podcast", "clock", "heart", "list", "info", "settings", "microphone", "pin", "search", "star", "check"]) {
        assert.ok(sprite.includes(`id="${icon}"`), `missing SVG symbol ${icon}`);
    }
});
