# Track covers and library cleanup — 2026-12-17

## Requested behavior

- Every newly uploaded MusicFinder track must include a cover image.
- The cover must be uploaded to the private `mf-covers` bucket and verified server-side before the track is finalized.
- Published track search already returns a short-lived signed cover URL in `album.images[0].url`; the existing MusicFinder result cards render that image. No public storage bucket or frontend-bundled image is needed.
- Keep all previously uploaded tracks. The user explicitly cancelled the deletion request.
- Add an explicit **Change audio** control in the Admin → Tracks → Edit dialog. Once the replacement is uploaded and verified by the server, it becomes the track's active audio and the previous stored audio is removed.

## Code changes in this worktree

- `admin.py`: `TrackCreate.cover` is now required. Finalization rejects a track that has no verified cover, even if an API caller attempts to skip the cover step.
- `frontend/admin.html`: the cover picker is marked required and the upload flow blocks submission without a cover. Retry messaging no longer offers a coverless completion path.
- `frontend/admin.html`: added a visible **Change audio** button. It opens the replacement file picker; the existing secure upload → server verification → finalize flow swaps the active audio only after successful verification. A failed replacement leaves the current audio untouched. Published tracks must be unpublished first.
- `tests/test_admin_permissions.py`: coverless track creation is rejected before database writes or signed upload URLs; finalization and retry tests now exercise the required-cover flow.

## Validation

- `python -m pytest -q`: 221 passed.
- `node --check` passed for all five standalone frontend JavaScript files.
- Both inline JavaScript blocks in `frontend/admin.html` passed `node --check`.
- `python -m compileall -q admin.py main.py auth_google.py auth_supabase.py library.py mf_policy.py podcasts.py updates.py`: passed.
- `git diff --check`: passed.

## Not yet completed

- Existing uploaded tracks were not deleted; they remain untouched as requested.

## Release record

- Commit: `7f5981ed267d93168adb4a314d6cc23d659e37c1` (`feat(admin): require track covers and add audio replacement`).
- Pushed to `release/podcasts-smart-player-clean-20261217`.
- Frontend Production deployment: `dpl_8z7mAvdwiA1f6siL5S6KX553okTR` — READY.
- API Production deployment: `dpl_2kt9XwkAQrRk5noaN3gtMEXBjyD4` — READY.
- Production smoke checks: frontend home/admin panel and API root returned HTTP 200; unauthenticated `/admin/tracks` returned HTTP 401 as expected.
- Deployed feature checks: admin HTML contains the required-cover label and **Change audio** control; API OpenAPI schema marks `TrackCreate.cover` as required.
- Vercel runtime error scan for the first five minutes after deployment found no errors in either project.
- The actual owner-authenticated audio replacement/upload flow still requires a manual browser test; it was not simulated with credentials.
