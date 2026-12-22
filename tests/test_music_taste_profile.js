const fs = require("node:fs");
const assert = require("node:assert/strict");
const vm = require("node:vm");

const html = fs.readFileSync("frontend/index.html", "utf8");

assert.match(html, /id="musicPersonalityBox"/);
assert.match(html, /id="musicTasteProgressBar"/);
assert.match(html, /const MUSIC_TASTE_TARGET = 10/);
assert.match(html, /const MUSIC_TASTE_MILESTONES = \[5, 10\]/);
assert.match(html, /Listen to 10 different songs and MusicFinder will build your music profile/);
assert.match(html, /aria-valuemax="10"/);
assert.match(html, /data\.listens\[key\] =/);
assert.match(html, /tasteListenSession\.seconds >= 15/);
assert.match(html, /musicAudio\.addEventListener\("timeupdate"/);
assert.match(html, /controller\.addListener\("playback_update"/);
assert.match(html, /A track counts after at least 15 seconds of continuous playback/);
assert.match(html, /not a scientific personality assessment/);
assert.match(html, /id="musicTasteRepresentative"/);
assert.match(html, /latestListen/);

const clickHandler = html.match(/function registerTrackClick\(track\) \{[\s\S]*?\n\}/)?.[0] || "";
assert.ok(clickHandler, "track exploration handler must remain available");
assert.doesNotMatch(clickHandler, /recordQualifiedListen/, "clicks must not count as listens");
assert.match(clickHandler, /const isNewExploration = rememberTrack\(track\)/);
assert.match(clickHandler, /if \(isNewExploration && track\.artists\)/);

const rememberHandler = html.match(/function rememberTrack\(track\) \{[\s\S]*?\n\}/)?.[0] || "";
assert.ok(rememberHandler, "unique track exploration handler must remain available");
const clickData = { searches: [], artists: {}, tracks: {}, listens: {} };
const clickContext = vm.createContext({ getTasteData: () => clickData, saveTasteData: () => true, Date });
vm.runInContext(rememberHandler, clickContext);
const clickedTrack = { id: "click-track", name: "Clicked repeatedly", artists: [{ name: "Artist" }] };
assert.equal(clickContext.rememberTrack(clickedTrack), true, "first exploration is recorded");
assert.equal(clickContext.rememberTrack(clickedTrack), false, "repeated exploration is not counted again");
assert.equal(clickData.tracks["click-track"].clicks, 1, "repeated clicks cannot inflate a track's taste signal");
clickData.tracks["legacy-track"] = { id: "legacy-track", name: "Legacy", clicks: 47 };
clickContext.rememberTrack({ id: "legacy-track", name: "Legacy" });
assert.equal(clickData.tracks["legacy-track"].clicks, 1, "legacy inflated counters normalize on first touch");

const normalizeHandler = html.match(/function normalizeTasteExplorationData\(data\) \{[\s\S]*?\n\}/)?.[0] || "";
assert.ok(normalizeHandler, "legacy taste-counter migration must be available");
const legacyData = {
    tracks: {
        one: { id: "one", artist: "Artist One", clicks: 62 },
        two: { id: "two", artist: "Artist One", clicks: 17 },
    },
    artists: {
        artist1: { id: "artist1", name: "Artist One", clicks: 79 },
        artist2: { id: "artist2", name: "Artist Two", clicks: 9 },
    },
};
const migrationContext = vm.createContext({ saveTasteData: () => true });
vm.runInContext(normalizeHandler, migrationContext);
migrationContext.normalizeTasteExplorationData(legacyData);
assert.deepEqual([legacyData.tracks.one.clicks, legacyData.tracks.two.clicks], [1, 1]);
assert.equal(legacyData.artists.artist1.clicks, 2, "artist signals migrate to unique explored tracks, not raw clicks");
assert.equal(legacyData.artists.artist2.clicks, 1, "legacy standalone artist exploration is retained as one unique signal");

const clearHandler = html.match(/function clearTaste\(\) \{[\s\S]*?\n\}/)?.[0] || "";
assert.match(clearHandler, /localStorage\.removeItem\(TASTE_KEY\)/);
assert.match(clearHandler, /tasteListenSession =/);

// Exercise the real qualification logic without a browser or an audio device.
const logicStart = html.indexOf("const MUSIC_TASTE_TARGET = 10;");
const logicEnd = html.indexOf("function renderMusicPersonality()", logicStart);
assert.ok(logicStart >= 0 && logicEnd > logicStart, "listening logic must be extractable");
const data = { searches: [], artists: {}, tracks: {}, listens: {} };
const context = vm.createContext({
    getTasteData: () => data,
    saveTasteData: () => true,
    renderMusicPersonality: () => {},
    currentPlaybackSong: null,
    currentPlaybackProvider: "audius"
});
vm.runInContext(html.slice(logicStart, logicEnd), context);
const firstTrack = { id: "track-1", name: "One", artists: [{ id: "artist-1", name: "Artist One" }] };
context.currentPlaybackSong = firstTrack;
vm.runInContext("tasteTrackingEnabled = true; updateTasteListenProgress(0, true);", context);
for (let second = 1; second <= 14; second++) vm.runInContext(`updateTasteListenProgress(${second}, true);`, context);
assert.equal(Object.keys(data.listens).length, 0, "14 seconds must not qualify");
vm.runInContext("updateTasteListenProgress(15, true);", context);
assert.equal(Object.keys(data.listens).length, 1, "15 continuous seconds must qualify");
vm.runInContext("updateTasteListenProgress(16, true);", context);
assert.equal(Object.keys(data.listens).length, 1, "one track must only count once");

const secondTrack = { id: "track-2", name: "Two", artists: [{ id: "artist-2", name: "Artist Two" }] };
context.currentPlaybackSong = secondTrack;
vm.runInContext("updateTasteListenProgress(0, true); updateTasteListenProgress(20, true);", context);
assert.equal(Object.keys(data.listens).length, 1, "seeking forward must not qualify a track");
for (let second = 21; second <= 35; second++) vm.runInContext(`updateTasteListenProgress(${second}, true);`, context);
assert.equal(Object.keys(data.listens).length, 2, "a second track needs its own 15 seconds");

for (let index = 3; index <= 10; index++) {
    context.currentPlaybackSong = { id: `track-${index}`, name: `Track ${index}`, artists: [{ id: `artist-${index}`, name: `Artist ${index}` }] };
    vm.runInContext("updateTasteListenProgress(0, true);", context);
    for (let second = 1; second <= 15; second++) vm.runInContext(`updateTasteListenProgress(${second}, true);`, context);
}
assert.equal(Object.keys(data.listens).length, 10, "the profile unlocks after ten distinct qualified tracks");

const renderFunction = html.match(/function renderMusicPersonality\(\) \{[\s\S]*?\n\}/)?.[0] || "";
assert.ok(renderFunction, "music personality renderer must remain available");
const elements = new Map();
for (const id of ["musicTasteProgressLabel", "musicTasteProgressFill", "musicTasteProgressBar", "musicTasteMilestones", "musicPersonalityContent", "musicTasteRepresentative"]) {
    elements.set(id, { textContent: "", innerHTML: "", style: {}, attributes: {}, setAttribute(name, value) { this.attributes[name] = String(value); } });
}
context.document = { documentElement: { lang: "en" }, getElementById: id => elements.get(id) || null };
context.escapeHtml = value => String(value).replace(/[&<>"']/g, "");
context.encodeSafe = encodeURIComponent;
vm.runInContext(renderFunction, context);
Object.values(data.artists).forEach(artist => { artist.genres = ["indie rock"]; });
context.renderMusicPersonality();
assert.match(elements.get("musicPersonalityContent").innerHTML, /indie rock/);
assert.match(elements.get("musicTasteRepresentative").innerHTML, /Track 10/);
assert.match(elements.get("musicTasteRepresentative").innerHTML, /A track that represents your taste/);
assert.equal((elements.get("musicTasteRepresentative").innerHTML.match(/musicTasteRepresentative/g) || []).length, 1,
    "the profile shows one representative track, not a list of unrelated recommendations");
context.document.documentElement.lang = "fa";
context.renderMusicPersonality();
assert.match(elements.get("musicTasteRepresentative").innerHTML, /آهنگ نمایندهٔ سلیقه‌ات/);
assert.match(elements.get("musicPersonalityContent").innerHTML, /ارزیابی علمی شخصیت نیست/);

console.log("music taste profile contract: 19 checks passed");
