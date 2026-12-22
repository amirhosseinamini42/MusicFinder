const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");

const values = new Map();
const context = {
    window: {},
    localStorage: {
        getItem: key => values.has(key) ? values.get(key) : null,
        setItem: (key, value) => values.set(key, String(value)),
        removeItem: key => values.delete(key)
    }
};
vm.runInNewContext(fs.readFileSync("frontend/assets/js/core/recent-searches.js", "utf8"), context);

const history = context.window.MFRecentSearches;
assert.deepEqual(Array.from(history.add("music", "  Ambient Science  ", 3)), ["Ambient Science"]);
assert.deepEqual(Array.from(history.add("music", "ambient science", 3)), ["ambient science"]);
history.add("music", "Second Query", 3);
history.add("music", "Third Query", 3);
history.add("music", "Fourth Query", 3);
assert.deepEqual(Array.from(history.read("music", 3)), ["Fourth Query", "Third Query", "Second Query"]);
history.add("podcasts", "Podcast Search", 12);
assert.equal(history.clear("music"), true);
assert.deepEqual(Array.from(history.read("music", 30)), []);
assert.deepEqual(Array.from(history.read("podcasts", 12)), ["Podcast Search"]);
assert.deepEqual(Array.from(history.normalize([" A ", "a", "B", "", 2], 10)), ["A", "B"]);

console.log("recent search storage: isolation, trimming, dedupe, ordering and limits passed");
