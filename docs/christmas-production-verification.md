# Christmas / Podcasts follow-up — live verification notes

Updated: 2026-12-17

## Production version currently serving

- API Production deployment: `dpl_GGF39AEbwwjhjSUt8Xyie11ukyDD` from commit `1512b3f997593b0ebde7fb2c9d5c750b3875ead8`.
- Web Production deployment: `dpl_4xktHNejnXQkqKHgJETeaWJcvyd9` from commit `9238f37`.
- These are not yet the final follow-up builds. New local fixes described below must be committed and deployed.

## Live checks already completed

- Production API returns five published Updates entries, including the pinned winter theme note.
- Production Podcasts search returns 20 show results for the test query; the first show's RSS endpoint returns up to 50 episodes.
- Browser interaction confirmed one custom player, zero native `<audio controls>` bars, and an audio clock advancing to about four seconds before the player was paused.
- Chrome mobile emulation at 390×844 reported no horizontal overflow on the Podcasts page. The player dock fit between 14px side gutters.
- The homepage renders three Christmas slots in For You; their Play buttons are disabled until the user supplies the MP3 files.
- The MusicFinder wordmark uses one consistent warm-brown/gold color, and the snowfall pseudo-element animation is active.
- Preview deployments reached `READY`, but Vercel SSO blocked unauthenticated browser access. No attempt was made to bypass SSO.
- A dedicated API Preview alias `musicfinder-api-preview-20261217.vercel.app` now points to Preview deployment `dpl_4sj5DPsPbjyceGfkhx6aWwfiGUKF`. Frontend Preview pages use this dedicated alias rather than the branch alias, which is also attached to Production.

## Issues found and fixes pending deployment

1. **Podcast download returned 404.** The first download implementation re-read RSS with a different limit than the UI. The route now searches the exact cached episode first and falls back to the same `limit=50` used by the frontend. A regression test verifies the exact cached episode is reused. Deploy the new API commit and require a successful `206` response with `Content-Disposition` before considering download complete.
2. **Search bar did not visually match Home.** The first live comparison measured Podcasts at 65px high with a zero border radius versus Home at 67px and 22px. The shared holiday stylesheet now enforces the common 67px minimum height and 22px radius; the Podcasts-only 48px button override was removed.
3. **Admin sign-in area was too plain.** The admin login page uses a centered `.center` panel rather than the homepage auth modal. The shared theme now styles that panel with the same glassy pine/cranberry/brown treatment.
4. **Background still contained the old amber/grey gradients.** The shared theme now replaces the old background image with pine-green, cranberry-red and warm-gold gradients.
5. **Mobile player safe-area width.** The fixed player now uses left/right safe-area gutters with `width:auto` and `max-width:900px` instead of a fixed `calc()` width.

## Latest local verification

- Python: **219 passed**.
- Updates UI contract: passed.
- Christmas + Podcasts UI contract: passed.
- Inline JavaScript syntax: Home 8 scripts, Podcasts 1, Updates 1, Admin 2 — all passed.
- `git diff --check`: passed; Git only reports normal LF→CRLF working-copy warnings.
- API download fix is now live in Production: a bounded `Range: bytes=0-1023` request returned **206 Partial Content**, `Content-Type: audio/mpeg`, `Content-Disposition: attachment`, `Accept-Ranges: bytes`, `Content-Range: bytes 0-1023/21284673`, and exactly 1,024 downloaded bytes.

## Remaining release gates

1. Commit and push the pending dedicated Preview API alias mapping for all frontend pages.
2. Deploy Web Production from the latest commit.
4. Re-run Chrome desktop + 390×844 mobile checks for Home, Podcasts, Updates and Admin sign-in. Compare Home and Podcasts search bar computed dimensions/radius.
5. Confirm the Podcast player advances playback and exposes only the custom MusicFinder controls.
6. Confirm the Admin sign-in panel and authenticated Admin tabs after a normal authorized login, if an authorized session is available. Do not bypass login or Vercel SSO.
7. An actual physical iPhone/Safari download has not been tested; keep that limitation explicit until a real device test is available.
8. After the release is complete, remind the user to discuss their separate Christmas Day surprise idea.
