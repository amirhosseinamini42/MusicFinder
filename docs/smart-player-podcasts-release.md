# MusicFinder Podcasts + Smart Player release

## Release base

- Branch: `release/podcasts-smart-player-clean-20261217`
- Base: `release/unified-smart-playback-20261130` (`d7351a4`), the most recently deployed Smart Player Preview branch.
- The branch is intentionally isolated from unrelated local authentication, admin-dashboard, and Supabase migration changes in the dirty workspace.

## Podcasts

- Apple iTunes Search API discovers shows without an API key.
- Apple Lookup resolves a selected collection ID to its publisher RSS URL.
- RSS fetches validate HTTPS, DNS public-address resolution, redirect targets, response content type, a 10 MiB response cap, timeout, and safe XML parsing (`defusedxml`).
- The frontend lists shows, loads publisher RSS episodes, and exposes one custom MusicFinder player for validated HTTPS audio enclosures.
- The follow-up release adds an attachment download endpoint with safe redirects and byte-range forwarding for iOS/browser downloads.
- API routes: `GET /podcasts/search`, `GET /podcasts/{collection_id}/episodes`, and `GET /podcasts/{collection_id}/episodes/download`.

## Smart Player

- Audius is attempted first. Its public read API works without a key; an optional server-side key is attached only when configured.
- Internet Archive remains the second source and accepts only explicitly supported Creative Commons / CC0 licenses.
- If neither source yields a playable match, the frontend requests an exact Spotify track match from `GET /spotify/match` and uses Spotify's official Embed API. If an exact track ID cannot be verified, it displays a Spotify search link instead of guessing.
- Spotify client credentials stay server-side and are cached until shortly before expiry. No API key or token is sent to the browser.
- Audius attribution is shown only for validated `audius.co` track URLs; Internet Archive attribution retains its source and license links.

## Production deployment and verification — complete

- Production branch: `release/podcasts-smart-player-clean-20261217`.
- Production commit: `f18b06b7f658affdc247da2a3003d4cfabf80ac6`.
- API deployment: `dpl_FkVE3jyopcoSV4tdwzZnefYfrd3W` (`musicfinder-api.vercel.app`).
- Web deployment: `dpl_24SAcqcpAN9zbJCgDd2Um4zUF99E` (`musicfinder-web.vercel.app`).
- Both production deployments reached `READY`; API was deployed before web so the frontend never pointed at a missing Podcasts route.
- Full Python suite: 205 passed. Inline JavaScript syntax checks passed for the homepage and Podcasts page; `frontend/vercel.json` parsed successfully; `git diff --check` passed.
- Podcasts production UI: `/podcasts` loaded, search for `technology` returned 20 shows, the first show loaded 50 episodes, and 50 native audio controls rendered.
- Podcast playback: a real episode played for over three seconds, emitted `playing`, had no media error, and was paused cleanly.
- RSS production API: real Apple Lookup + publisher feeds returned episode metadata. A popular feed initially exceeded the original 2 MiB cap; the cap was raised to 10 MiB and the production feed tests then succeeded.
- Audius: production resolver returned `Ambient Snow` by `Blop`; the stream endpoint redirected to its media node and honored a byte-range request with `206 Partial Content` and `audio/mpeg`.
- Internet Archive: a canonical-title match returned a CC BY 4.0 item with its license and stream URL; the MP3 endpoint honored a byte-range request with `206 Partial Content` and `audio/mpeg`.
- Spotify: production matcher returned an exact `Blinding Lights` / `The Weeknd` track ID. The homepage opened the Spotify embed, loaded its controls, and the Play control changed to Pause without a visible error.
- The Podcasts navigation link was confirmed in the homepage menu and points to `/podcasts`.
- Preview deployments are protected by Vercel SSO, so browser verification was completed against the public Production aliases instead.

No known release-blocking issue remains for the tested Podcasts and Smart Player flows. Some Internet Archive items will correctly return no match when their metadata, exact title/creator, duration, or license does not meet the resolver's strict checks.

## Christmas + Updates follow-up — Production deployment and verification complete

- Working branch: `release/podcasts-smart-player-clean-20261217`.
- Final Web commit: `6dffd5b068ff63afcb236a7d08d37a6ac21c8fa7`.
- API Production deployment: `dpl_GGF39AEbwwjhjSUt8Xyie11ukyDD` (`READY`).
- Web Production deployment: `dpl_4Pp1baXZbN7B5AwC1RiFQqBKkq6x` (`READY`).
- Restored the Updates API and page, menu entry, unread indicator, Admin Panel update editor, and owner-only maintenance controls. The existing Supabase tables and migration are already present; migration 005 was not re-run.
- Replaced the Podcasts native audio controls with one custom player dock, added attachment downloads with `Content-Disposition`, `Accept-Ranges`, and redirect validation, and aligned the search form with the homepage search components.
- Added the shared Christmas color theme and snowfall to Home, Podcasts, Updates, Admin Panel and sign-in surfaces. Font families are unchanged.
- Added three disabled-by-default For You slots for `christmas-1.mp3`, `christmas-2.mp3`, and `christmas-3.mp3`; the user will supply the files later.
- Local checks: 219 Python tests passed; Updates UI contract passed; Christmas/Podcasts UI contract passed; inline JavaScript syntax checks passed for all four pages; Vercel JSON validation passed; `git diff --check` passed.
- Production browser checks: five Updates cards, 20 Podcast search results, 50 episodes, one custom player, zero native audio controls, actual playback to 12.29 seconds, matching Home/Podcasts search dimensions, three disabled Christmas slots, and the Admin sign-in card all verified.
- Mobile emulation: 390×844, no horizontal overflow; player dock 362px wide with 14px side gutters.
- API and Web Preview builds reached `READY`; Browser Use confirmed the Preview site is protected by Vercel SSO, so no attempt was made to bypass it. Public browser smoke tests were completed against Production after rollout.
- The first attachment request exposed a 404 caused by the download route using a different RSS limit than the UI. The route now reuses the exact cached episode and matches the frontend's `limit=50`.
- The corrected download endpoint returned HTTP `206`, `audio/mpeg`, `Content-Disposition: attachment`, `Accept-Ranges: bytes`, and exactly 1,024 bytes for a bounded range request. The same test passed with an iPhone Safari User-Agent.
- The Preview environment is protected by Vercel SSO. A dedicated API Preview alias is configured for the branch; no attempt was made to bypass authentication.
- A physical iPhone/Safari Save-to-Files flow and authenticated Admin operations were not tested. The user still needs to upload the three Christmas MP3 files.
- After release completion, remind the user to discuss their separate Christmas Day surprise idea.
