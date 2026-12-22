const fs = require("node:fs");
const assert = require("node:assert/strict");

const home = fs.readFileSync("frontend/index.html", "utf8");
const admin = fs.readFileSync("frontend/admin.html", "utf8");
const updates = fs.readFileSync("frontend/updates.html", "utf8");
const holidayCss = fs.readFileSync("frontend/holiday.css", "utf8");
const routes = fs.readFileSync("frontend/vercel.json", "utf8");
const migration = fs.readFileSync("migrations/005_updates_and_maintenance.sql", "utf8");

assert.match(home, /updates\.id = "mfMenuUpdates"/);
assert.match(home, /updates\.href = "\/updates"/);
assert.match(home, /updates\.innerHTML = `[^`]*mfUpdatesUnreadDot/);
assert.doesNotMatch(home, /id="updatesSection"/);
assert.doesNotMatch(home, /function openUpdates/);
assert.match(updates, /<html lang="en" dir="ltr">/);
assert.match(updates, /musicFinderLang/);
assert.match(updates, /root\.lang=lang;root\.dir=lang==="fa"\?"rtl":"ltr"/);
assert.match(updates, /Back to MusicFinder/);
assert.match(updates, /بازگشت به MusicFinder/);
assert.match(updates, /href="\/adminpanel"/);
assert.match(updates, /\/admin\/me/);
assert.match(updates, /"\/read"/);
assert.match(routes, /"source": "\/updates"/);
assert.match(home, /mfUpdatesUnreadDot/);
assert.match(holidayCss, /\.menuItem\[href\]\s*\{[^}]*display:flex/);
assert.match(home, /\/updates\/maintenance/);
assert.match(home, /\/updates\/unread-count/);
assert.match(home, /mfMaintenanceOverlay/);
assert.match(admin, /\["updates", "Updates"\]/);
assert.match(admin, /\["maintenance", "Site maintenance"\]/);
assert.match(admin, /\["admins", "Administrators"\]/);
assert.doesNotMatch(admin, /\["agent", "Agent"\]/);
assert.doesNotMatch(admin, /viewAgentWorkspace/);
assert.match(admin, /const sectionMeta =/);
assert.match(admin, /async function viewUpdates\(/);
assert.match(admin, /async function viewMaintenance\(/);
assert.match(migration, /create table if not exists public\.mf_updates/);
assert.match(migration, /create table if not exists public\.mf_update_reads/);
assert.match(migration, /create table if not exists public\.mf_site_status/);

const scriptPattern = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
function parseInlineScripts(source, label) {
    let match, count = 0;
    while ((match = scriptPattern.exec(source))) {
        if (/\bsrc\s*=/.test(match[1])) continue;
        count += 1;
        assert.doesNotThrow(() => new Function(match[2]), `${label} inline script ${count} must parse`);
    }
    assert.ok(count > 0, `${label} must contain inline scripts`);
    scriptPattern.lastIndex = 0;
    return count;
}
const homeScripts = parseInlineScripts(home, "home page");
const adminScripts = parseInlineScripts(admin, "admin page");
const updatesScripts = parseInlineScripts(updates, "updates page");
console.log(`Updates UI contract passed; parsed ${homeScripts} home, ${adminScripts} admin, and ${updatesScripts} Updates inline scripts.`);
