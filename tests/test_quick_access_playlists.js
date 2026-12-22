const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const html = fs.readFileSync("frontend/index.html", "utf8");
assert.match(html, /<section\b[^>]*\bid="playlists"/, "the playlists destination exists");
const expected = [
  [/class="quickAccessDesktop"[\s\S]*?onclick="goTo\('playlists'\)"[\s\S]*?<span>Playlists<\/span>/, "desktop primary Quick Access"],
  [/id="quickAccessDesktopPanel"[\s\S]*?onclick="quickAccessDesktopGo\('playlists'\)"[\s\S]*?<span>Playlists<\/span>/, "desktop expanded Quick Access"],
  [/id="quickAccessPanel"[\s\S]*?onclick="quickAccessGo\('playlists'\)"[\s\S]*?<span>Playlists<\/span>/, "mobile Quick Access"]
];
for (const [pattern, label] of expected) assert.match(html, pattern, `${label} contains Playlists`);
assert.equal((html.match(/<span>Playlists<\/span>/g) || []).length, 3, "exactly three Quick Access links are present");
assert.match(html, /id="mfMenuPl" onclick="goTo\('playlists'\)"/, "existing menu navigation remains present");
assert.match(html, /function quickAccessGo\(id\)\s*\{\s*toggleQuickAccess\(false\);\s*goTo\(id\);/);
assert.match(html, /function quickAccessDesktopGo\(id\)\s*\{\s*toggleDesktopQuickAccess\(false\);\s*goTo\(id\);/);
assert.match(html, /\.quickAccessPanel\s*\{[\s\S]*?grid-template-columns:1fr 1fr/);
assert.match(html, /\.quickAccessDesktopPanel\s*\{[\s\S]*?grid-template-columns:1fr 1fr/);
const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)];
let parsed = 0;
for (let i = 0; i < scripts.length; i += 1) {
  if (/\bsrc\s*=/.test(scripts[i][1])) continue;
  new vm.Script(scripts[i][2], { filename: `musicfinder-inline-${i}.js` });
  parsed += 1;
}
console.log("PASS: Playlists is wired into desktop primary, desktop popup, and mobile popup; existing menu entry retained.");
console.log("PASS: close-before-navigation helpers and responsive two-column popup layouts retained.");
console.log(`PASS: ${parsed} inline scripts parse successfully.`);