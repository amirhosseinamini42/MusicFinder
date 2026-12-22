const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const html = fs.readFileSync("frontend/index.html", "utf8");
const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)];
let parsedScripts = 0;

for (let index = 0; index < scripts.length; index += 1) {
    if (/\bsrc\s*=/.test(scripts[index][1])) continue;
    new vm.Script(scripts[index][2], { filename: `musicfinder-inline-${index}.js` });
    parsedScripts += 1;
}

assert.match(html, /class="quickAccessDesktop"[\s\S]*?goTo\('searchSection'\)[\s\S]*?goTo\('forYou'\)[\s\S]*?goTo\('artists'\)[\s\S]*?goTo\('albums'\)/);
assert.match(html, /id="quickAccessDesktopToggle"[\s\S]*?toggleDesktopQuickAccess\(\)/);
assert.match(html, /id="quickAccessToggle"[\s\S]*?<path d="M9 18V5l12-2v13"/);
assert.match(html, /function toggleQuickAccess\(force\)/);
assert.match(html, /function toggleDesktopQuickAccess\(force\)/);
assert.match(html, /function initQuickAccessScrollMorph\(\)/);
assert.match(html, /document\.addEventListener\("scrollend"/);
assert.match(html, /setTimeout\(\(\) => \{[\s\S]*?setCollapsed\(false\);[\s\S]*?\}, idleDelay\)/);
assert.match(html, /const idleDelay = 520/);
assert.match(html, /mfQuickAccessAttachLenis = lenis =>/);
assert.match(html, /lenis\.on\("scroll", onScroll\)/);
assert.match(html, /if \(typeof window\.mfQuickAccessAttachLenis === "function"\) window\.mfQuickAccessAttachLenis\(window\.mfLenis\)/);
assert.match(html, /const bigScreenQuery = window\.matchMedia\("\(min-width:701px\) and not \(\(pointer:coarse\) and \(orientation:landscape\) and \(max-height:520px\)\)"\)/);
assert.match(html, /if \(!bigScreenQuery\.matches\) \{[\s\S]*?setCollapsed\(false\);[\s\S]*?return;/);
assert.match(html, /\.quickAccessMobile:not\(\.is-open\) \.quickAccessPanel \{ display:none; \}/);
assert.match(html, /right:12px; left:auto; width:42px; min-height:42px/);
assert.match(html, /panel\.hidden = !open/);
assert.match(html, /html\.mf-quickaccess-scrolling \.quickAccessDesktop/);
assert.match(html, /@keyframes mfQuickNoteFloat/);
assert.match(html, /mf-quickaccess-reduced-motion/);
assert.match(html, /backdrop-filter:blur\(24px\)/);
assert.match(html, /rgba\(255,226,190/);
assert.match(html, /@media \(pointer:coarse\) and \(orientation:landscape\) and \(max-height:520px\)/);
assert.doesNotMatch(html, /\.quickAccessPanel\[hidden\]\s*\{\s*display:grid\s*!important/);
assert.doesNotMatch(html, /mfPortraitGuide|mfPortraitGuideSeen|First-visit mobile orientation guide/);
assert.match(html, /onclick="quickAccessGo\('searchSection'\)"><svg/);
assert.match(html, /onclick="quickAccessGo\('forYou'\)"><svg/);
assert.match(html, /onclick="quickAccessGo\('artists'\)"><svg/);
assert.match(html, /onclick="quickAccessGo\('albums'\)"><svg/);
assert.doesNotMatch(html, /motion\.dev\/|gsap@|framer-motion/);

const behavior = html.match(/\(function initQuickAccessScrollMorph\(\) \{[\s\S]*?\n\}\)\(\);/);
assert.ok(behavior, "the scroll morph controller is present");
const classes = new Set();
const listeners = {};
const attributes = {};
const mobilePanel = { inert: false, setAttribute(name, value) { attributes[`panel:${name}`] = value; } };
const mobileToggle = { setAttribute(name, value) { attributes[`toggle:${name}`] = value; } };
const desktopPanel = { inert: false };
let lenisScrollListener = null;
let timerId = 0;
const timers = new Map();
const root = {
    classList: {
        add(name) { classes.add(name); },
        remove(name) { classes.delete(name); },
        toggle(name, force) { if (force) classes.add(name); else classes.delete(name); },
        contains(name) { return classes.has(name); }
    }
};
const document = {
    documentElement: root,
    onscrollend: null,
    addEventListener(name, callback) { listeners[`document:${name}`] = callback; },
    getElementById(id) {
        return id === "quickAccessPanel" ? mobilePanel : id === "quickAccessToggle" ? mobileToggle : id === "quickAccessDesktopPanel" ? desktopPanel : null;
    }
};
const window = {
    scrollY: 120,
    matchMedia() { return { matches: true, addEventListener() {} }; },
    addEventListener(name, callback) { listeners[`window:${name}`] = callback; },
    setTimeout(callback, delay) { const id = ++timerId; timers.set(id, { callback, delay }); return id; },
    clearTimeout(id) { timers.delete(id); }
};
vm.runInNewContext(behavior[0], {
    window,
    document,
    toggleQuickAccess() {},
    toggleDesktopQuickAccess() {}
});
assert.ok(classes.has("mf-quickaccess-scrolling"), "navigation collapses while the page is moving");
window.mfQuickAccessAttachLenis({ on(event, callback) { assert.equal(event, "scroll"); lenisScrollListener = callback; } });
assert.equal(typeof lenisScrollListener, "function", "Lenis scroll events are attached to the morph controller");
listeners["document:scrollend"]();
assert.ok(!classes.has("mf-quickaccess-scrolling"), "navigation expands after scrollend");
assert.equal(mobilePanel.inert, false, "expanded mobile navigation remains interactive");
window.scrollY = 260;
listeners["window:scroll"]();
assert.ok(classes.has("mf-quickaccess-scrolling"), "a new scroll collapses navigation again");
const idleTimer = [...timers.entries()].find(([, timer]) => timer.delay === 520);
assert.ok(idleTimer, "an idle fallback is scheduled even when native scrollend exists");
timers.delete(idleTimer[0]);
idleTimer[1].callback();
assert.ok(!classes.has("mf-quickaccess-scrolling"), "the idle fallback restores navigation away from the top");
window.scrollY = 480;
lenisScrollListener();
assert.ok(classes.has("mf-quickaccess-scrolling"), "Lenis scroll activity collapses navigation away from the top");
const lenisIdleTimer = [...timers.entries()].find(([, timer]) => timer.delay === 520);
assert.ok(lenisIdleTimer, "Lenis activity also schedules the idle fallback");
timers.delete(lenisIdleTimer[0]);
lenisIdleTimer[1].callback();
assert.ok(!classes.has("mf-quickaccess-scrolling"), "Lenis idle restores navigation away from the top");

const phoneListeners = {};
const phoneClasses = new Set();
const phoneRoot = { classList: {
    add(name) { phoneClasses.add(name); },
    remove(name) { phoneClasses.delete(name); },
    toggle(name, force) { if (force) phoneClasses.add(name); else phoneClasses.delete(name); },
    contains(name) { return phoneClasses.has(name); }
} };
const phoneTimers = new Map();
let phoneTimerId = 0;
const phoneWindow = {
    scrollY: 620,
    matchMedia() { return { matches: false, addEventListener() {} }; },
    addEventListener(name, callback) { phoneListeners[name] = callback; },
    setTimeout(callback, delay) { const id = ++phoneTimerId; phoneTimers.set(id, { callback, delay }); return id; },
    clearTimeout(id) { phoneTimers.delete(id); }
};
const phoneDocument = {
    documentElement: phoneRoot,
    addEventListener(name, callback) { phoneListeners[`document:${name}`] = callback; },
    getElementById() { return null; }
};
vm.runInNewContext(behavior[0], {
    window: phoneWindow,
    document: phoneDocument,
    toggleQuickAccess() {},
    toggleDesktopQuickAccess() {}
});
phoneListeners.scroll();
assert.ok(!phoneClasses.has("mf-quickaccess-scrolling"), "phone scrolling does not trigger the collapse morph");
assert.equal(phoneTimers.size, 0, "phone scrolling does not schedule morph idle timers");

console.log(`PASS: ${parsedScripts} inline scripts parse successfully.`);
console.log("PASS: big-screen-only morph, always-available mobile corner button, mobile popup open/close semantics, Lenis idle recovery, SVG navigation icons, reduced-motion and warm liquid-glass contracts.");
