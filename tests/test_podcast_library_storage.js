const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");

const values = new Map();
const context = {
    window: {},
    URL,
    localStorage: {
        getItem: key => values.has(key) ? values.get(key) : null,
        setItem: (key, value) => values.set(key, String(value)),
        removeItem: key => values.delete(key)
    }
};
vm.runInNewContext(fs.readFileSync("frontend/assets/js/core/podcast-library.js", "utf8"), context);
const library = context.window.MFPodcastLibrary;

const science = {id:123,title:"Science Hour",artist:"Example",image:"https://images.example/cover.jpg",genre:"Science",episode_count:12,apple_url:"https://podcasts.apple.com/show/id123"};
assert.equal(library.toggleFavorite(science).favorite, true);
assert.equal(library.toggleFavorite({...science,title:"Updated title"}).favorite, false);
assert.deepEqual(Array.from(library.readFavorites()), []);
library.toggleFavorite(science);
library.toggleFavorite({id:456,title:"History Lab",artist:"Host",image:"http://unsafe.example/image.jpg"});
assert.deepEqual(Array.from(library.readFavorites()).map(item=>item.id), [456,123]);
assert.equal(library.readFavorites()[0].image, "");

library.saveQuery("science hour");
assert.equal(library.saveSelection(science,"science hour"), true);
assert.equal(library.readDiscover().query, "science hour");
assert.equal(library.readDiscover().selected.id, 123);
library.saveQuery("history lab");
assert.equal(library.readDiscover().selected, null);
library.saveSelection(science,"science hour");
assert.equal(library.readDiscover().selected.id, 123);

console.log("podcast library storage: favorites, validation, persistence and discover selection passed");
