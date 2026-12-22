const fs = require("node:fs");
const assert = require("node:assert/strict");

const html = fs.readFileSync("frontend/index.html", "utf8");
const forYouStart = html.indexOf('id="forYou"');
const recommendStart = html.indexOf('id="recommend"');
const tasteStart = html.indexOf('id="taste"');
assert.ok(forYouStart >= 0 && recommendStart > forYouStart && tasteStart > recommendStart,
    "Recommend must be restored as a standalone section between For You and Your Music Taste");
assert.match(html, /<h2 class="sectionTitle" data-t="recommendTitle">Recommend<\/h2>/);
assert.match(html, /id="forYouRecommendations"/);
assert.doesNotMatch(html, /mfChristmasShelf|CHRISTMAS_TRACKS|christmasShelfMarkup|id="christmasSongs"/,
    "the removed Christmas Songs shelf must not return with Recommend");

const renderForYou = html.match(/function renderForYou\(\) \{[\s\S]*?\n\}/)?.[0] || "";
assert.ok(renderForYou, "For You renderer must remain present");
assert.doesNotMatch(renderForYou, /id="forYouRecommendations"/,
    "recommendation cards must not be nested inside For You");
assert.match(renderForYou, /renderForYouRecommendationResults\(artists, tracks, recentSearches\)/);
assert.match(html, /recommendTitle:\s*\["Recommend",\s*"پیشنهادها"\]/);
assert.match(html, /recommendEmpty:/);

console.log("Recommend section contract: standalone bilingual Recommend restored; Christmas shelf remains absent");
