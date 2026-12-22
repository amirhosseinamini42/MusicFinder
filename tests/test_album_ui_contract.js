const fs = require("node:fs");
const assert = require("node:assert/strict");

const html = fs.readFileSync("frontend/index.html", "utf8");

assert.match(html, /function rememberAlbum\(album, render = true\)/);
assert.match(html, /function renderAlbumLibrary\(albums\)/);
assert.match(html, /window\.mfAlbumLibrary\.set\(String\(album\.id\), album\)/);
assert.match(html, /function showAlbumsSection\(\)/);
assert.match(html, /if \(track\.album\) rememberAlbum\(track\.album\)/);
assert.match(html, /class="detailsAlbumNameLink" type="button" onclick="showAlbumsSection\(\)"/);
assert.match(html, /function toggleDetailsAlbum\(albumId\)/);
assert.match(html, /onclick="toggleDetailsAlbum\('\$\{track\.album\.id\}'\)"/);
assert.match(html, /function openAlbum\(id\)/);

console.log("album UI contract: 9 checks passed");
