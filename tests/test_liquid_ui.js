const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const home = fs.readFileSync("frontend/index.html", "utf8");
const admin = fs.readFileSync("frontend/admin.html", "utf8");
const authCss = fs.readFileSync("frontend/auth.css", "utf8");
const themeCss = fs.readFileSync("frontend/assets/css/theme.css", "utf8");
for (const [name, html] of [["home", home], ["admin", admin]]) {
  assert.match(html, /\/assets\/css\/theme\.css/);
  assert.match(html, /\/assets\/js\/core\/seasonal-brand\.js/);
  for (const [index, match] of [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)].entries()) {
    if (/\bsrc\s*=/.test(match[1])) continue;
    new vm.Script(match[2], { filename: `${name}-inline-${index}.js` });
  }
}
assert.match(home, /id="playerFullContent"|id="fullPlayer"/);
assert.match(home, /function showPlaybackUnavailable\(song\)/);
assert.match(home, /function playPreviewFromModal\(\)/);
assert.match(home, /function loadPlayerSong\(song, autoPlay = false\)/);
assert.match(home, /id="playerStop"/);
assert.match(home, /id="playerNext"/);
assert.match(home, /safe-area-inset-bottom/);
assert.match(admin, /class="mf-review-player"/);
assert.match(admin, /id="rvSeek"/);
assert.match(authCss, /scrollbar-color/);
assert.match(authCss, /linear-gradient\(110deg,rgba\(214,138,58/);
assert.match(themeCss, /prefers-reduced-motion/);
assert.doesNotMatch(home, /vendor\/liquid-glass|applyLiquidGlass|data-glass-interactive/);
console.log("Current player/layout/theme contract: PASS");
