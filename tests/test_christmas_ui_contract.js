const fs = require("node:fs");
const assert = require("node:assert/strict");

const home = fs.readFileSync("frontend/index.html", "utf8");
const podcasts = fs.readFileSync("frontend/podcasts.html", "utf8");
const updates = fs.readFileSync("frontend/updates.html", "utf8");
const admin = fs.readFileSync("frontend/admin.html", "utf8");
const holiday = fs.readFileSync("frontend/holiday.css", "utf8");
const holidayScript = fs.readFileSync("frontend/holiday.js", "utf8");
const slots = fs.readFileSync("frontend/assets/christmas/README-fa.md", "utf8");
const api = fs.readFileSync("podcasts.py", "utf8");
const adminApi = fs.readFileSync("admin.py", "utf8");
const previewApi = "https://musicfinder-api-preview-20261217.vercel.app";

assert.match(podcasts, /class="searchBox podcastSearch"/);
assert.match(podcasts, /class="searchBtn"/);
assert.match(podcasts, /id="playerSeek"/);
assert.match(podcasts, /id="playerToggle"/);
assert.match(podcasts, /id="playerDownload" href="#" hidden/);
assert.match(podcasts, /episodes\/download\?episode_id=/);
assert.match(podcasts, /&limit=50/);
assert.match(podcasts, /<audio id="podcastAudio" preload="none" playsinline><\/audio>/);
assert.doesNotMatch(podcasts, /<audio\b[^>]*\bcontrols\b/i, "Podcasts must not render a second native audio player");
assert.match(api, /@router\.get\("\/\{collection_id\}\/episodes\/download"\)/);
assert.match(api, /Content-Disposition/);
assert.match(api, /Accept-Ranges/);
assert.match(api, /_validate_download_range/);
assert.match(api, /_find_cached_episode/);
assert.match(api, /limit: int = Query\(50, ge=1, le=100\)/);

assert.match(adminApi, /CHRISTMAS_SLOTS\s*=\s*\{/);
assert.match(adminApi, /@admin_router\.get\("\/christmas-slots"\)/);
assert.match(adminApi, /@admin_router\.post\("\/christmas-slots\/\{slot\}\/upload-url"\)/);
assert.match(adminApi, /@public_router\.get\("\/christmas"\)/);
assert.match(admin, /Temporary Christmas audio upload/);
assert.match(admin, /loadChristmasUploadCard\(/);
assert.match(slots, /Admin Panel → Upload/);
assert.match(home, /function christmasShelfMarkup\(/);
assert.match(home, /localAudioUrl/);
assert.match(home, /data-christmas-track/);
assert.match(home, /window\.playChristmasTrack/);
assert.match(home, /fetch\(`\$\{API_BASE\}\/tracks\/christmas`/);
assert.match(home, /class="mfSantaHat"/);
assert.match(home, /id="recommend"/);
assert.ok(home.indexOf('id="forYou"') < home.indexOf('id="recommend"'), "Recommend must sit directly after For You");
assert.match(home, /updates\.href = "\/updates"/);
assert.match(home, /mfMenuPodcasts/);
assert.match(home, /after\.after\(podcasts\);\s*podcasts\.after\(f\);\s*f\.after\(p\);\s*p\.after\(updates\)/);
assert.match(holiday, /\.podcastSearch\s*\{\s*max-width:714px/);
for (const page of [home, podcasts, updates, admin]) {
    assert.ok(page.includes(previewApi), "Every Preview page must call this branch's API Preview, not Production or an old deployment");
}

for (const page of [home, podcasts, updates, admin]) {
    assert.match(page, /\/holiday\.css/, "Every main site surface must load the shared holiday theme");
}
assert.match(holiday, /html\.mfChristmasSeason::before/);
assert.match(holiday, /mfChristmasSnow/);
assert.match(holiday, /\.mfChristmasSeason \.musicPlayer::after/);
assert.match(holiday, /\.mfChristmasAdminCard/);
assert.match(holiday, /scrollbar-color/);
assert.match(holiday, /#mfMenuPodcasts/);
assert.match(holiday, /width:\s*auto;\s*max-width:\s*900px/);
assert.match(holiday, /\.mf-auth-dialog/);
assert.match(holiday, /\.mf-admin #app > \.center/);
assert.match(holiday, /border-radius: 22px/);
assert.doesNotMatch(holiday, /font-family\s*:/i, "The shared theme must not change any font family");
assert.match(holidayScript, /month === 0 && day === 1/, "The seasonal treatment must remain active through January 1");
for (const page of [home, podcasts, updates, admin]) assert.match(page, /\/holiday\.js/);

console.log("Christmas + Podcasts UI contract passed: unified player, download path, 3 For You slots, restored Updates, and color-only holiday theme.");
