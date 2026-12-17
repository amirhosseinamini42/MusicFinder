# MusicFinder Podcasts + Smart Player release

## Release base

- Branch: `release/podcasts-smart-player-clean-20261217`
- Base: `release/unified-smart-playback-20261130` (`d7351a4`), the most recently deployed Smart Player Preview branch.
- The branch is intentionally isolated from unrelated local authentication, admin-dashboard, and Supabase migration changes in the dirty workspace.

## Podcasts

- Apple iTunes Search API discovers shows without an API key.
- Apple Lookup resolves a selected collection ID to its publisher RSS URL.
- RSS fetches validate HTTPS, DNS public-address resolution, redirect targets, response content type, a 10 MiB response cap, timeout, and safe XML parsing (`defusedxml`).
- The frontend lists shows, loads publisher RSS episodes, and exposes native audio controls only for validated HTTPS audio enclosures.
- API routes: `GET /podcasts/search` and `GET /podcasts/{collection_id}/episodes`.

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
