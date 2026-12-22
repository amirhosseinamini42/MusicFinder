const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const home = fs.readFileSync("frontend/index.html", "utf8");
const api = fs.readFileSync("main.py", "utf8");
for (const [index, match] of [...home.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)].entries()) {
  if (/\bsrc\s*=/.test(match[1])) continue;
  new vm.Script(match[2], { filename: `musicfinder-inline-${index}.js` });
}
assert.match(home, /id="searchInput"/);
assert.match(home, /if \(id === "searchSection" \|\| id === "home"\)[\s\S]*?input\.focus\(\{ preventScroll: true \}\)/);
assert.match(home, /const isLocalDevelopment = currentHost === "localhost" \|\| currentHost === "127\.0\.0\.1"/);
assert.match(home, /"http:\/\/127\.0\.0\.1:8000"/);
assert.match(home, /function scoreSearchResult\(track, rawQuery\)/);
assert.match(home, /\.sort\(\(a, b\) => scoreSearchResult\(b, query\) - scoreSearchResult\(a, query\)\)/);
assert.match(home, /id="mfPlSearch"/);
assert.match(home, /id="mfPlTarget"/);
assert.match(home, /data-mf="pladdsearch"/);
assert.match(home, /window\.mfAddToPlaylist = function \(track\)/);
assert.match(home, /async function loadForYouRecommendations\(artists, exploredTracks, recentSearches = \[\]\)/);
assert.match(api, /"limit": 50/);
const normalize = home.match(/function normalizeText\(text\) \{[\s\S]*?\n\}/);
const score = home.match(/function scoreSearchResult\(track, rawQuery\) \{[\s\S]*?\n\}/);
assert.ok(normalize && score);
const context = vm.createContext({});
vm.runInContext(`${normalize[0]}\n${score[0]}\nglobalThis.score = scoreSearchResult;`, context);
const exact = context.score({ name: "Blinding Lights", artists: [{ name: "The Weeknd" }], album: { name: "After Hours" }, popularity: 90 }, "Blinding Lights The Weeknd");
const partial = context.score({ name: "Save Your Tears", artists: [{ name: "The Weeknd" }], album: { name: "After Hours" }, popularity: 95 }, "Blinding Lights The Weeknd");
assert.ok(exact > partial);
console.log("Current discovery/search/recommendation contract: PASS");
