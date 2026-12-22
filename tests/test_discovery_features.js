const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const home = fs.readFileSync("frontend/index.html", "utf8");
const api = fs.readFileSync("main.py", "utf8");

// Every inline script must remain parseable after the discovery UI changes.
for (const [index, match] of [...home.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)].entries()) {
    if (/\bsrc\s*=/.test(match[1])) continue;
    new vm.Script(match[2], { filename: `musicfinder-inline-${index}.js` });
}

assert.match(home, /if \(id === "searchSection"\)[\s\S]*?input\.focus\(\{ preventScroll: true \}\)/,
    "opening Search from the menu focuses the actual search field");
assert.match(home, /const isLocalDevelopment = currentHost === "localhost" \|\| currentHost === "127\.0\.0\.1"/,
    "local browser testing calls the local backend instead of Production");
assert.match(home, /\?\s*"http:\/\/127\.0\.0\.1:8000"/,
    "localhost API base points to the local FastAPI server");
assert.match(api, /"limit": 25/, "backend returns enough candidates for relevance ranking");
assert.match(home, /function scoreSearchResult\(track, rawQuery\)/);
assert.match(home, /\.sort\(\(a, b\) => scoreSearchResult\(b, query\) - scoreSearchResult\(a, query\)\)/);

const normalize = home.match(/function normalizeText\(text\) \{[\s\S]*?\n\}/);
const score = home.match(/function scoreSearchResult\(track, rawQuery\) \{[\s\S]*?\n\}/);
assert.ok(normalize && score, "search normalization and scoring helpers exist");
const scoringContext = vm.createContext({});
vm.runInContext(`${normalize[0]}\n${score[0]}\nglobalThis.score = scoreSearchResult;`, scoringContext);
const exact = scoringContext.score({ name: "Blinding Lights", artists: [{ name: "The Weeknd" }], album: { name: "After Hours" }, popularity: 90 }, "Blinding Lights The Weeknd");
const partial = scoringContext.score({ name: "Save Your Tears", artists: [{ name: "The Weeknd" }], album: { name: "After Hours" }, popularity: 95 }, "Blinding Lights The Weeknd");
assert.ok(exact > partial, "exact title + artist match ranks above a broad artist-only match");

assert.match(home, /id="mfPlSearch"/, "Playlists has its own track search field");
assert.match(home, /id="mfPlTarget"/, "Playlists search lets the user choose a destination playlist");
assert.match(home, /data-mf="pladdsearch"/, "playlist search results have an add action");
assert.match(home, /data-mf="pladd-open"/, "each playlist can open its add-songs flow");
assert.match(home, /window\.mfAddToPlaylist = function \(track\)/, "For You can reuse the playlist picker");

assert.match(home, /async function loadForYouRecommendations\(artists, exploredTracks, recentSearches = \[\]\)/);
assert.match(home, /let queries = seeds\.slice\(0, 3\)\.map\(artist => artist\.name\)/, "recommendations search the independent catalog using known artists");
assert.match(home, /recentSearches\.slice\(0, 2\)/, "recent searches can seed recommendations before a taste profile exists");

const recommendationFn = home.match(/async function loadForYouRecommendations\(artists, exploredTracks, recentSearches = \[\]\) \{[\s\S]*?\n\}/);
assert.ok(recommendationFn, "recommendation loader exists");
const recommended = { id: "recommended-1", name: "A New Track", artists: [{ name: "An Artist" }], popularity: 80 };
const seen = { id: "already-seen", name: "Already Explored", artists: [{ name: "An Artist" }], popularity: 99 };
const recommendationContext = vm.createContext({
    API_BASE: "https://api.example",
    encodeURIComponent,
    getTasteData: () => ({ artists: { artist1: { id: "artist1", genres: ["alternative rock"] } }, tracks: {} }),
    saveTasteData: () => {},
    fetch: async url => {
        assert.match(url, /\/search\?/);
        return { ok: true, json: async () => ({ tracks: { items: [seen, recommended] } }) };
    },
    console: { warn() {} }
});
vm.runInContext(`${recommendationFn[0]}\nglobalThis.load = loadForYouRecommendations;`, recommendationContext);
(async () => {
    const results = await recommendationContext.load([{ id: "artist1", name: "An Artist", genres: ["alternative rock"] }], [seen], []);
    assert.deepEqual(JSON.parse(JSON.stringify(results.map(track => track.id))), ["recommended-1"],
        "recommendations exclude tracks already explored");
    console.log("discovery features regression checks: PASS");
})().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
