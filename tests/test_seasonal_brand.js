const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const test = require("node:test");

const root = path.resolve(__dirname, "..");
const source = fs.readFileSync(path.join(root, "frontend/assets/js/core/seasonal-brand.js"), "utf8");

function loadBrand() {
    const images = [{ src: "/old.svg", getAttribute(name) { return name === "src" ? this.src : null; }, setAttribute(name, value) { if (name === "src") this.src = value; } }];
    const icons = [{ href: "/favicon.svg", getAttribute(name) { return name === "href" ? this.href : null; }, setAttribute(name, value) { if (name === "href") this.href = value; } }];
    const document = {
        hidden: false,
        querySelectorAll(selector) { return selector === "[data-mf-seasonal-logo]" ? images : selector === 'link[rel~="icon"]' ? icons : []; },
        addEventListener() {}
    };
    const window = { setTimeout() { return 1; } };
    vm.runInNewContext(source, { window, document, Date, Object });
    return { brand: window.MFSeasonalBrand, images, icons };
}

test("Santa hat logo remains active through January 2, 2027 in local time", () => {
    const { brand } = loadBrand();
    assert.equal(brand.logoUrlForDate(new Date(2027, 0, 2, 23, 59, 59)), "/assets/musicfinder-mark.svg");
});

test("navy scarf logo starts at local midnight on January 3, 2027", () => {
    const { brand } = loadBrand();
    assert.equal(brand.logoUrlForDate(new Date(2027, 0, 3, 0, 0, 0)), "/assets/musicfinder-mark-scarf.svg");
    assert.equal(brand.logoUrlForDate(new Date(2027, 0, 3, 12, 0, 0)), "/assets/musicfinder-mark-scarf.svg");
});

test("brand apply updates in-app marks and browser favicon together", () => {
    const { brand, images, icons } = loadBrand();
    brand.apply();
    assert.equal(images[0].src, brand.logoUrl());
    assert.equal(icons[0].href, brand.logoUrl());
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
});

test("shared SVG sprite includes the icons used by navigation and results", () => {
    const sprite = fs.readFileSync(path.join(root, "frontend/assets/icons.svg"), "utf8");
    for (const icon of ["menu", "music", "user", "disc", "podcast", "clock", "heart", "list", "info", "settings", "microphone", "pin", "search", "star", "check"]) {
        assert.ok(sprite.includes(`id="${icon}"`), `missing SVG symbol ${icon}`);
    }
});
