# MusicFinder Christmas + Podcasts follow-up release

Updated: 2026-12-17

## Release base and safety

- Working branch: `release/podcasts-smart-player-clean-20261217`.
- Base Production commit: `f18b06b7f658affdc247da2a3003d4cfabf80ac6`.
- All edits in this task are isolated in the clean release worktree. The user's original dirty workspace and its uncommitted changes remain untouched.
- Baseline SHA256 values for the main files are stored in `docs/christmas-redesign-baseline-sha256.txt`.
- Supabase `mf_updates`, `mf_update_reads`, and `mf_site_status` tables already exist and migration `005_updates_and_maintenance.sql` is recorded as applied. Do not re-run it.
- No font-family declarations are added or changed by `frontend/holiday.css`.

## Restored Updates

- Restored `updates.py`, `frontend/updates.html`, the migration reference, and API/UI contract tests from the preserved workspace copy.
- Reconnected the router in `main.py`.
- Restored the Updates menu link, unread dot, public read state, bilingual feed, and owner maintenance controls.
- Restored Updates management in Admin Panel, including bilingual titles, summaries and details, draft/publish/schedule/archive actions.
- Restored the owner-only maintenance screen and API-level public maintenance gate. The maintenance flag is cached briefly to avoid a Supabase request on every API call.
- Existing published update entries are still in Supabase. Their public wording will be simplified before final release so visitors see product-level explanations rather than implementation details.

## Podcasts

- The search form uses the same `.searchBox` and `.searchBtn` components as the homepage.
- Episode cards now have one Play action and one Download action; there are no native `<audio controls>` bars under each episode.
- A single custom MusicFinder player dock handles play/pause, seeking, elapsed time, duration, and download of the current episode.
- `GET /podcasts/{collection_id}/episodes/download?episode_id=...` streams the selected publisher enclosure as an attachment. It validates the episode ID, HTTPS/public destination, every redirect, MIME type and single byte range. It forwards range metadata and does not buffer the full audio file in memory.
- The iOS Safari path is designed around an attachment response with a filename and byte-range support. A physical iPhone/Safari download still needs a device-level confirmation; do not claim that exact-device test has passed until it is performed.
- The Podcast menu entry is larger, highlighted, and positioned immediately after For You.

## Christmas theme

- Shared stylesheet: `frontend/holiday.css`.
- Palette: espresso brown, pine green, cranberry red, warm gold and snow white.
- Animated snow is layered above the page without intercepting clicks; reduced-motion preferences are respected.
- The shared theme covers the homepage, Podcasts, Updates, Admin Panel, and sign-in panel, including buttons, scrollbars, navigation and the MusicFinder wordmark.
- The `MusicFinder` wordmark is a single warm-brown/gold tone rather than a two-tone grey/brown treatment.
- Three default For You slots are reserved for:
  - `frontend/assets/christmas/christmas-1.mp3`
  - `frontend/assets/christmas/christmas-2.mp3`
  - `frontend/assets/christmas/christmas-3.mp3`
- Until each file exists, its card stays visible but its Play button is disabled. Once the MP3 is uploaded to the exact path and deployed, it uses the existing MusicFinder player. No placeholder or copyrighted audio is bundled.

## Local verification so far

- Python test suite: **218 passed**.
- `tests/test_updates_ui_contract.js`: passed.
- `tests/test_christmas_ui_contract.js`: passed.
- Inline JavaScript syntax checks passed for homepage, Podcasts, Updates and Admin Panel.
- `frontend/vercel.json` parses as valid JSON.
- `git diff --check` passes; only line-ending conversion warnings remain.

## Preview deployment

- API Preview deployment `dpl_J24vuYh8qQDjcf3sWpFkPeuAVGt7` reached `READY`; branch alias: `musicfinder-api-git-release-podcasts-smart-b56aba-music-finder.vercel.app`.
- Web Preview deployment `dpl_941FjzGAaQXuCSGxiaHjrVs3nHo9` reached `READY`; branch alias: `musicfinder-web-git-release-podcasts-smart-758078-music-finder.vercel.app`.
- The Preview browser check confirmed all four web paths redirect to the project's Vercel SSO gate. No attempt was made to bypass authentication. Runtime browser verification must therefore be completed against the public Production domain after the explicitly requested Production rollout.
- Frontend Preview API routing uses the dedicated alias `musicfinder-api-preview-20261217.vercel.app`, assigned specifically to API Preview deployment `dpl_4sj5DPsPbjyceGfkhx6aWwfiGUKF`. The branch alias is also attached to the Production deployment, so the frontend must not use that shared branch alias for Preview requests.

## Remaining release gates

1. Build API and Web Preview from this branch and confirm both deployments reach `READY`.
2. Verify public Updates, unread count and owner-only admin routes against the existing Supabase tables.
3. Verify Podcasts search, RSS episodes, one visible custom player, and attachment download headers including `Content-Disposition`, `Accept-Ranges` and `206` behavior.
4. Verify the shared theme and navigation in a real browser at desktop and mobile viewport sizes. Attempt an actual iPhone Safari download if a real iPhone session is available; otherwise clearly record that it remains unverified.
5. Verify the three For You cards appear by default and remain disabled until their MP3 files are uploaded.
6. Only after the Preview checks and regression suite pass, deploy API first and then Web to Production, and run Production smoke tests.
7. After this release is complete, remind the user to discuss their separate idea for a Christmas Day surprise.

## User-owned files and future additions

The original workspace copy of `podcasts.py` and all unrelated dirty files must remain untouched. This branch carries the release copy and additive changes. The user will supply the three Christmas audio files later; do not invent, download, or bundle them.
