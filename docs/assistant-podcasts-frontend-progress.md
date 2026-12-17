# MusicFinder Podcasts — Assistant Work Log

Last updated: 2026-12-17

## Scope

This document tracks the Podcasts implementation in the isolated release worktree. The user originally authored the Apple Search and RSS routes in the root workspace; that original dirty workspace remains untouched. The release worktree contains a reviewed copy plus the additive attachment-download route and tests.

## Provider decision

- Podcast metadata search: Apple iTunes Search API (`https://itunes.apple.com/search`), which does not require an API key for public search.
- Episode discovery/details: use the podcast's RSS feed (`feedUrl`); do not assume Apple's search endpoint returns a complete episode catalog.
- Do not use the earlier Listen Notes-specific sample, branding, or `LISTEN_API_KEY` contract for this Apple-based implementation.

## Assistant work completed in this pass

- Removed Listen Notes attribution/logo and replaced it with Apple iTunes Search attribution text.
- Updated the frontend request to send `q` and `limit` to the current backend route, without the unsupported `type` parameter.
- Updated result rendering to consume the user's Apple fields: `title`, `artist`, `image`, `apple_url`, `genre`, and `episode_count`; response count reads `count`.
- Added HTTPS URL validation in the browser as defense in depth.
- Added per-show episode retrieval from RSS and enabled the Episodes view for each show with a valid feed.
- Aligned API base selection with the existing logic in `frontend/index.html`, including its Preview deployment behavior.
- Replaced the stale Listen Notes API contract document with an Apple Search + RSS contract, including SSRF safeguards for the future RSS fetcher.
- Validation: inline JavaScript syntax check passed; `git diff --check` passed.
- Implemented the RSS episode endpoint in `podcasts.py` using Apple Lookup by collection ID, not a browser-supplied feed URL.
- Added HTTPS/public-address validation, redirect revalidation, timeout/concurrency limits, 10 MiB response cap, content-type checks, and `defusedxml` parsing.
- Added five-minute in-process caching for search and episode responses and normalized RSS episode metadata/audio enclosures.
- Added `httpx` and `defusedxml` to `requirements.txt`.
- Rebuilt the Podcasts page with the same search components as Home, a single custom MusicFinder player dock, and Download actions; no native audio controls are rendered beneath episodes.
- Added a streaming attachment route for episode downloads with HTTPS/public-address checks, redirect validation, MIME validation, byte-range forwarding, and safe filenames.
- Added tests for download ranges, attachments, and private redirect rejection.
- Live Apple search was successful from the local API: `/podcasts/search?q=technology&limit=5` returned five normalized shows.
- Live Production RSS retrieval succeeded after the feed cap was increased to 10 MiB. The local DNS resolver still maps some public feed domains to non-public `198.18.0.x` addresses; the SSRF guard correctly blocks those locally and must not be weakened.
- Live Production Smart Player checks succeeded for Audius (`206 audio/mpeg`), Internet Archive CC BY 4.0 (`206 audio/mpeg`), and Spotify exact match + embed controls.
- Full Python suite for the Christmas follow-up: 218 passed. Updates and Christmas UI contract tests, inline JavaScript syntax checks for all four pages, Vercel JSON validation, and `git diff --check` all passed.
- Previous Podcasts + Smart Player Production deployment remains the base release. The Christmas/Updates follow-up is not yet deployed; see `docs/christmas-theme-release-plan.md` for release gates.

## Existing assistant-owned frontend work

- `frontend/podcasts.html` has a responsive search page, show cards, episode lists, one custom player dock, download links, loading/empty/error states, and Persian/English copy based on `localStorage.musicFinderLang`.
- `frontend/index.html` has a prominent Podcasts navigation entry, the restored Updates link and unread indicator, and three default Christmas track slots in For You.
- `frontend/holiday.css` provides the shared color-only Christmas theme and snowfall for all main site surfaces.
- `frontend/vercel.json` contains rewrites for `/podcasts`, `/updates`, and `/adminpanel`.
- `docs/podcast-api-frontend-contract.md` documents the current Apple Search + Lookup + RSS implementation.

## Known limitations (non-blocking)

1. Local RSS retrieval may be blocked by the local DNS resolver's synthetic `198.18.0.x` answers; Production RSS retrieval has been verified, and the SSRF guard must remain strict.
2. RSS feeds or media URLs that redirect to non-public addresses or use non-HTTPS audio are deliberately rejected.
3. The attachment route is designed for iOS Safari downloads, but an actual iPhone/Safari device-level download has not yet been confirmed.
4. Internet Archive results require an exact canonical title/creator, supported CC/CC0 license, and compatible duration; not every search term will have a playable result.

## Backend status (reviewed 2026-12-17)

- File: project-root `podcasts.py`, beside `main.py`.
- Contains `GET /search` calling Apple's iTunes Search API and `GET /{collection_id}/episodes` resolving RSS via Apple Lookup.
- Uses `httpx`, `defusedxml`, URL/DNS checks, redirect validation, request limits, response-size caps, and bounded caching.
- Router inclusion in `main.py` is confirmed at `app.include_router(podcasts_router)`.
- The first live local search test and the follow-up technology search returned podcast results.

## Release status

The previous Podcasts + Smart Player version is deployed to Production. The current Christmas/Updates follow-up is locally tested but has not yet been deployed. Continue only from `release/podcasts-smart-player-clean-20261217`; do not switch to the dirty root workspace branch for deployment.

## Change-control reminders

- Work only in `/MusicFinder`; do not touch `/agent-core-oss`.
- Preserve uncommitted changes and existing backups.
- Preserve the user's uncommitted changes and existing backups; never include `.env` or `.env.local` in a deployment bundle.
- No destructive Git operations. The clean release branch for this work is `release/podcasts-smart-player-clean-20261217`, based on the last known Smart Player Preview branch `release/unified-smart-playback-20261130`.
