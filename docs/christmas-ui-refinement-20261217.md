# Christmas UI refinement — 2026-12-17

## Scope

- Add a temporary Admin → Upload card for the three seasonal MP3 slots.
- Store the files in the existing private `mf-audio` bucket; do not put audio files in the frontend bundle.
- Verify MP3 signatures and file sizes on the API before exposing playback URLs.
- Remove each completed slot from the temporary card; remove the whole card when all three are complete.
- Move Recommend into its own section immediately below For You.
- Add the Santa hat to the first `M` in the MusicFinder navbar wordmark and a small seasonal accent to the main player.
- Make the enhanced snow, garland, and seasonal background active from December 1 through January 1 (inclusive), without changing fonts.

## API

- `GET /admin/christmas-slots`
- `POST /admin/christmas-slots/{slot}/upload-url`
- `GET /tracks/christmas`

The three storage keys are fixed server-side. Admin upload links are short-lived. The public route only signs objects that pass server-side MP3 signature and size checks, and it returns short-lived playback URLs. No database migration is required.

## Frontend

- Admin upload card appears only while one or more slots are empty. A completed slot disappears after server verification; the card disappears when all three slots are complete.
- For You retrieves the seasonal track URLs from the API and continues using MusicFinder's existing player.
- Recommend is now a separate section after For You, including the no-history state.
- `holiday.js` toggles the seasonal class based on the browser's local date. `holiday.css` uses that class for the extra snowfall, lights, hat, and player accent.
- Fonts remain unchanged.

## Verification

- Full Python suite: 221 passed.
- Christmas + Podcasts UI contract: passed.
- Inline JavaScript parse check: Home 8 scripts, Admin 2, Podcasts 1, Updates 1; all parsed.
- `node --check frontend/holiday.js`: passed.
- `python -m compileall -q admin.py main.py`: passed.
- `git diff --check`: passed.

## External inspiration and limitation

The implementation uses a restrained pine / velvet-red / champagne-gold palette, warm bokeh, small garland lights, and minimal player ornamentation. Public Pinterest-oriented search results included Pine & Gold holiday layouts and dark emerald / velvet-red / gold holiday website concepts.

Composio's Instagram hashtag-search tool was discovered, but execution was blocked because the Instant wallet had no credits. No Instagram posts were accessed and no Composio credits were spent.

## Production release

- Commit: `3f2e2428df21dfeb3e34abebaf173e003ec4e766` (`feat: refine Christmas For You and admin uploads`).
- API Production deployment: `dpl_DxbviUsZU6B2DyjSZUyqAefushEB` — READY.
- Web Production deployment: `dpl_EkwgTaFw5YXTWa9cEytm38bCh6ou` — READY.
- Production aliases were assigned to `musicfinder-api.vercel.app` and `musicfinder-web.vercel.app`.
- Public smoke checks returned HTTP 200 for Home, Podcasts, Updates, Admin, holiday.css, holiday.js, and `/tracks/christmas`.
- Unauthenticated `GET /admin/christmas-slots` correctly returned HTTP 401.
- The public Christmas tracks endpoint currently returns an empty list until the owner uploads the three MP3 files.
- Vercel runtime error scan for the first hour after release found no runtime errors in either project.

The code is live in Production. The physical Admin upload flow still needs a signed-in owner session and the three real audio files for end-to-end playback verification.
