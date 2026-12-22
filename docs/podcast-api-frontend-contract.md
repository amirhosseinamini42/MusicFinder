# MusicFinder Podcasts — API / Frontend Contract

Last updated: 2026-12-17

## Provider architecture

- Podcast search metadata comes from Apple's public iTunes Search API: `https://itunes.apple.com/search`.
- The browser must call MusicFinder's backend only. It must not call Apple directly; this keeps provider behavior, validation, and rate handling in one place.
- Apple search does not provide a complete episode catalog. Episode listings are obtained from each podcast's RSS feed through the backend episode route.
- No Apple API key is required for the public search endpoint. Do not introduce Listen Notes credentials or branding into this integration.

## Current backend route — podcast shows

`GET /podcasts/search?q=<query>&limit=20`

- `q`: required search text; trim whitespace and enforce a sensible maximum length.
- `limit`: optional integer, default `20`, bounded to `1..50`.
- Backend upstream request: `GET https://itunes.apple.com/search` with `term`, `media=podcast`, `entity=podcast`, and `limit` query parameters.
- Apply an upstream timeout; return safe error messages and do not log full upstream payloads unnecessarily.

## Current normalized response

The user's current `podcasts.py` returns this shape:

```json
{
  "query": "science",
  "count": 1,
  "results": [
    {
      "id": 123456,
      "title": "Example Podcast",
      "artist": "Example Creator",
      "description": null,
      "image": "https://example.com/artwork.jpg",
      "feed_url": "https://example.com/feed.xml",
      "apple_url": "https://podcasts.apple.com/...",
      "genre": "Science",
      "episode_count": 42
    }
  ]
}
```

The frontend accepts `count` and maps the Apple-derived fields above. Optional metadata may be null. Validate provider URLs as HTTPS in the backend before returning them; frontend URL checks are defense in depth, not a replacement for backend validation.

## Episode route — implemented

`GET /podcasts/{collection_id}/episodes?limit=50`

- The browser supplies only Apple's numeric collection ID; it cannot supply an arbitrary feed URL.
- Backend resolves the collection ID through Apple's Lookup API and obtains `feedUrl` from that response.
- Feed URLs and every redirect target must use HTTPS and resolve only to globally routable addresses. Redirects are manual and limited to three hops.
- Feed requests use bounded timeouts, an 8-request upstream concurrency limit, a 10 MiB response cap, content-type checks, and a 100-episode parser cap. The larger bounded cap accommodates established publishers with large historical RSS catalogs.
- RSS is parsed with `defusedxml`; DTD/entity expansion is rejected.
- Audio enclosure URLs are returned only when they use HTTPS and resolve to public addresses. The frontend checks HTTPS again before rendering a player.
- The response contains `podcast`, `count`, and `episodes`; each episode has `id`, `title`, `description`, `published_at`, `audio_url`, `image`, and `duration_seconds`.
- Search and episode responses are cached in-process for five minutes. This is intentionally a small performance cache, not persistent storage.

## Episode download route — implemented

`GET /podcasts/{collection_id}/episodes/download?episode_id=<episode-id>`

- The browser sends the Apple collection ID and an episode ID already returned by the RSS route. It never submits an arbitrary audio URL.
- The download route accepts the same episode-list limit (the frontend uses `50`) and first reuses the exact cached episode object returned to the browser on a warm API instance. If no cache entry is available, it resolves the feed again using the same limit before matching the episode ID.
- The backend resolves the cached/validated RSS episode, validates its HTTPS audio URL again, and manually validates every redirect target against the public-address policy.
- The upstream audio is streamed to the browser as an attachment; it is not buffered in memory. `Content-Disposition` supplies a safe filename and `Content-Type` is restricted to audio or generic binary media.
- A single `Range` header is validated and forwarded upstream. `206`, `Content-Range`, `Content-Length`, and `Accept-Ranges` are forwarded where supplied so browsers can resume or request byte ranges.
- The route rejects malformed/multiple ranges (`416`), unsafe redirects, unexpected content types, upstream errors, and timeouts with safe error codes.
- The attachment response is designed for the iOS Safari download flow. A bounded request using an iPhone Safari User-Agent returned `206`, `audio/mpeg`, and `Content-Disposition: attachment`; the full Save-to-Files flow on a physical iPhone has not yet been independently verified.

Do not accept arbitrary feed URLs from the browser without server-side validation. Prefer resolving the feed URL from a trusted Apple podcast ID or a backend-side allowlisted lookup.

## Frontend behavior

- Search submits on Enter or button click; do not send a request on every keystroke.
- Current page calls `/podcasts/search` with `q` and `limit`, then calls the episode route when a show is selected.
- Podcast search uses the same `.searchBox` and `.searchBtn` components as the homepage.
- Episode cards show publisher metadata, a Play button and a Download link. There is one hidden media element and one custom MusicFinder player dock; native browser audio controls are not rendered, so no duplicate player appears below an episode.
- The custom player supports play/pause, progress seeking, elapsed/duration display, and downloading the current episode.
- The page does not persist provider metadata.
- The Episodes control is available for shows with a validated RSS feed.

## Error behavior

- `400`: invalid query or invalid limit.
- `502` / `504`: Apple/RSS upstream failure, invalid response/feed, unsafe feed destination, or timeout.
- `413`: RSS response exceeded the configured size cap.
- `416`: invalid or unsupported byte range.
- Error bodies must not contain secrets or raw upstream diagnostics.

## Change control

- Production deployment was explicitly authorized and completed on 2026-12-17. API and web deployment IDs and live smoke-test results are recorded in `docs/smart-player-podcasts-release.md`.
- Preserve existing uncommitted changes and backups.
- Never expose secrets in frontend assets, URLs, logs, or Git.
