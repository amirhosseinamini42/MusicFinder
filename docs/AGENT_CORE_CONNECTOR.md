# Agent Core desktop connector

The Agent Core desktop app can authenticate an administrator using the existing
Supabase Auth configuration and the same `current_admin` role check used by the
MusicFinder admin panel. The desktop does not receive the Supabase service-role
key. It keeps only the short-lived user access token in memory and sends it as a
Bearer token on each request.

## Read-only API surface

The desktop connector uses the existing authenticated admin endpoints:

- `GET /admin/stats` — aggregate catalogue metrics.
- `GET /admin/tracks?q=&status=&limit=&offset=` — bounded search by title, artist or album.

Track responses reuse the existing safe metadata projection. Storage object
paths and signed file URLs are not returned. Every request re-verifies the
Supabase user and checks that the account still has an active `owner` or
`admin` row in `mf_admins`.

These routes are read-only. They do not create, update, publish, unpublish, or
delete tracks. The desktop agent has a separate local-code editing workflow;
that does not grant permission to change live MusicFinder data.

## Deployment and account requirements

All endpoints used by the desktop connector already exist in the live API; no
backend deployment or database migration is required. Track-detail lookup
uses bounded pagination over the existing list endpoint and searches the
latest 1,000 catalogue rows when the track is not already in the search cache.

The signed-in user must be an active `owner` or `admin` in `mf_admins`. The
server-side `ADMIN_AI_ENABLED` flag is not required for these direct read-only
data tools; it still controls the separate server-hosted AI chat endpoint.
