const fs = require("node:fs");
const assert = require("node:assert/strict");

const home = fs.readFileSync("frontend/index.html", "utf8");
const podcasts = fs.readFileSync("frontend/podcasts.html", "utf8");
const updates = fs.readFileSync("frontend/updates.html", "utf8");
const admin = fs.readFileSync("frontend/admin.html", "utf8");
const theme = fs.readFileSync("frontend/assets/css/theme.css", "utf8");
const seasonal = fs.readFileSync("frontend/assets/js/core/seasonal-brand.js", "utf8");
const podcastPage = fs.readFileSync("frontend/assets/js/pages/podcasts.js", "utf8");
const podcastLibrary = fs.readFileSync("frontend/assets/js/core/podcast-library.js", "utf8");
const recentSearches = fs.readFileSync("frontend/assets/js/core/recent-searches.js", "utf8");
const api = fs.readFileSync("podcasts.py", "utf8");

for (const [name, page] of Object.entries({ home, podcasts, updates, admin })) {
  assert.match(page, /\/assets\/css\/theme\.css/, `${name} loads the shared theme`);
  assert.match(page, /\/assets\/js\/core\/seasonal-brand\.js/, `${name} loads the shared seasonal brand`);
}
assert.match(podcasts, /id="podcastRecentSearches"/);
assert.match(podcasts, /id="showFavorites"/);
assert.match(podcastPage, /class="audioPlayer"/);
assert.match(podcasts, /\/assets\/js\/pages\/podcasts\.js/);
assert.match(podcastPage, /renderFavorites/);
assert.match(podcastPage, /saveSelection/);
assert.match(podcastPage, /MFRecentSearches/);
assert.match(podcastLibrary, /toggleFavorite/);
assert.match(recentSearches, /localStorage/);
assert.match(api, /@router\.get\("\/{collection_id}\/episodes\/download"\)/);
assert.match(theme, /prefers-reduced-motion/);
assert.match(seasonal, /isWinterHoliday/);
assert.doesNotMatch(seasonal, /setAttribute\("src"/);
assert.match(home, /class="logoInitial">M<\/span>/);
assert.match(theme, /winter-street\.svg/);
assert.match(home, /id="mfMenuPodcasts"/);
console.log("Current seasonal + Podcasts UI contract: PASS");
