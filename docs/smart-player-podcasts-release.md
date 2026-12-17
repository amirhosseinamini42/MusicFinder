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

## Verification still required before Production

- Run the full Python suite and frontend contract/syntax checks.
- Deploy API and web Preview from this branch; validate the real RSS fetch there because the local DNS resolver maps public feed hosts to non-public `198.18.0.x` addresses and the SSRF guard correctly blocks them.
- Verify a real Spotify exact match and embedded playback in the Preview browser; the local workspace does not contain production Spotify credentials.
- Verify a real Audius/Internet Archive fallback and test the mobile player controls.
- Only after all Preview smoke tests pass should this branch be promoted to Production.
