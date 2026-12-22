const fs = require("node:fs");
const assert = require("node:assert/strict");

const html = fs.readFileSync("frontend/index.html", "utf8");

// Search is a real form: Enter and the button share one submit path.
assert.match(html, /<form class="searchBox" id="musicSearchForm" role="search">/);
assert.match(html, /enterkeyhint="search"/);
assert.match(html, /musicSearchForm\.addEventListener\("submit"/);
assert.match(html, /input\.blur\(\)/);
assert.match(html, /button\.classList\.add\("is-loading"\)/);
assert.match(html, /\.searchBtn\.is-loading \.searchBtnDots/);
assert.match(html, /resultsSection\.style\.display = "none"/);
assert.match(html, /resultsSection\.style\.display = "block";\s*scrollToPageSection\(resultsSection, 104\)/);
assert.match(html, /window\.performLyricsSearch = async function \(query\)[\s\S]*?resultsSection\.style\.display = "none"/);

// Quick Access exists only in the navbar, not duplicated in the menu drawer.
assert.match(html, /class="quickAccessDesktop"/);
assert.match(html, /id="quickAccessMobile"/);
assert.doesNotMatch(html, /class="quickAccessMenu"/);
assert.match(html, /transition:width \.52s cubic-bezier\(\.22,1,\.36,1\)/);

// Artist library repairs missing artwork using catalog search results.
assert.match(html, /function hydrateArtistImages\(artists\)/);
assert.match(html, /match\?\.images\?\.\[0\]\?\.url/);
assert.match(html, /loading="lazy"[\s\S]*?decoding="async"/);

// Spotify mini-player buttons use the official Embed controller, not the idle audio element.
assert.match(html, /https:\/\/open\.spotify\.com\/embed\/iframe-api\/v1/);
assert.match(html, /spotifyEmbedController\.resume\(\)/);
assert.match(html, /spotifyEmbedController\.pause\(\)/);
assert.match(html, /spotifyEmbedController\?\.seek\(0\)/);
assert.match(html, /controller\.addListener\("playback_update"/);assert.match(html, /const positionMs = Number\(event\.data\.position\)/);
assert.match(html, /const durationMs = Number\(event\.data\.duration\)/);
assert.match(html, /playerCurrentTime\.textContent = formatPlayerTime\(positionMs \/ 1000\)/);
assert.match(html, /playerDuration\.textContent = formatPlayerTime\(durationMs \/ 1000\)/);
assert.match(html, /playerMiniFill\.style\.width = `\$\{progress\}%`/);

console.log("search/player UI contract: 25 checks passed");
