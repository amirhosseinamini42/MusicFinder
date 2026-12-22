const fs = require("node:fs");
const assert = require("node:assert/strict");

const html = fs.readFileSync("frontend/index.html", "utf8");

// Favorites search and sorting share one responsive, dark-glass toolbar.
assert.match(html, /class="searchBox mfCreate mfFavoritesToolbar"/);
assert.match(html, /id="mfFavQ"[^>]*aria-label="Search favorites"/);
assert.match(html, /id="mfFavQ"[^>]*data-taria="favSearch"/);
assert.match(html, /id="mfFavClear"[^>]*data-t="favClear"/);
assert.match(html, /id="mfFavCount"[^>]*aria-live="polite"/);
assert.match(html, /class="mfFavSearchIcon"/);
assert.match(html, /class="mfFavSortControl"/);
assert.match(html, /id="mfFavSort" aria-label="Sort favorites"/);
assert.match(html, /value="recent" data-t="sRecent"/);
assert.match(html, /\.mfFavoritesToolbar:focus-within/);
assert.match(html, /\.mfFavClear\[hidden\]/);
assert.match(html, /\.mfFavSortControl select[\s\S]*?appearance:none/);
assert.match(html, /html\[dir="rtl"\] \.mfFavSortControl/);
assert.match(html, /#favorites \.mfFavoritesToolbar[\s\S]*?@media \(prefers-reduced-motion:reduce\)/);

// The dynamically-created Favorites section uses the same component contract.
assert.match(html, /mfFavoritesToolbar[\s\S]*?id="mfFavSort" aria-label="Sort favorites"/);
assert.doesNotMatch(html, /id="mfFavSort" style="background:rgba\(255,255,255/);

console.log("favorites toolbar contract: 12 checks passed");
