# MusicFinder — Phase 1 Architecture Audit

**Date:** 2026-12-22
**Status:** Complete for the first Podcasts-page extraction.
**Scope:** Dependency audit, focused regression tests, one controlled page-script extraction, and local verification. No runtime configuration or deployment file was changed.

## Repository safety

- Branch: `feature/podcasts-smart-player-20261217`
- HEAD: `94e6b2424da4c873ec15e72c261cd3fcec951675`
- The worktree contains pre-existing modified, added and untracked files. All were preserved.
- Registered worktrees were rechecked. `MusicFinder-upload` remains marked `prunable`; it was not touched.
- `git diff --check` completed with exit code 0. Git emitted only the existing LF-to-CRLF warnings for `frontend/admin.html` and `frontend/index.html`.
- No environment files were opened or inspected.
- Branch and HEAD remained unchanged; no staging, commit, push, merge or deployment was performed.

## Backend dependency map

### Application composition

`main.py` is the FastAPI composition root. It creates `app`, configures CORS and maintenance middleware, then mounts routers from `admin.py`, `admin_ai/api.py`, `admin_ai/dashboard_api.py`, `library.py`, `podcasts.py`, and `updates.py`. It also directly owns search, lyrics, playback resolution, artist/album and provider-related routes. Tests import `main.app` directly, so the module path and app object are compatibility contracts.

### Feature and shared-module relationships

```text
main.py
├── admin.py ── auth_google.py / auth_supabase.py / library.py / mf_policy.py
├── admin_ai/api.py ── admin.py / library.py / admin_ai adapters + providers / agent_core
├── admin_ai/dashboard_api.py ── admin.py / admin_ai/api.py / admin_ai/tools.py
├── library.py
├── podcasts.py
└── updates.py ── admin.py / auth_supabase.py / mf_policy.py

admin_ai/core/* ── compatibility re-exports ──> agent_core/core/*
```

The import scan also exposed a sensitive identity/shared-error dependency chain across `library.py`, `auth_google.py`, and `auth_supabase.py`. These modules must not be split or relocated as a first extraction. `admin.py` is also a shared service dependency, not an isolated admin-page module. The `admin_ai/core` re-export layer is intentional compatibility behavior and must remain intact.

### API boundaries

- `podcasts.py` owns the `/podcasts` router and currently exposes only `GET /podcasts/search` and `GET /podcasts/{collection_id}/episodes`.
- Podcast discovery and RSS parsing are implemented inside this module. The module owns its bounded process-local cache, upstream concurrency semaphore, DNS checks and RSS parsing helpers.
- `main.py` mounts `podcasts.router` directly. Existing API tests import both `main` and `podcasts`, clear the module caches and construct `TestClient(main.app)`.
- `library.py` owns `/library` favorites and playlist routes. These are song/playlist contracts and are not podcast-favorite storage.
- `updates.py` depends on shared admin/auth behavior and should not be selected as an isolated first extraction.

## Frontend dependency map

### Main MusicFinder page

- `frontend/index.html` is approximately 298 KB in the current worktree and contains 9 inline script blocks, 7 external script references, 27 localStorage method occurrences, 22 fetch calls and 34 event-listener registrations by source scan.
- Existing JS contract tests read and parse inline scripts from this HTML. Extracting any main-page script would require preserving those contracts or updating the tests in the same change.
- The main page shares authentication, search, playback, navigation, localization and persistence concerns. It is not a safe first extraction target.

### Podcasts page

- `frontend/podcasts.html` is approximately 15.8 KB and contains one inline IIFE plus no external JavaScript file references.
- The IIFE keeps its implementation state private (`lang`, `lastQuery`, `selectedPodcast`) and its helpers inside the closure. It uses page-local DOM IDs, `fetch`, `URL`, `localStorage` for the shared language preference, and the browser `storage` event.
- It calls only the two podcast API routes: `/podcasts/search` and `/podcasts/{id}/episodes`.
- No inline HTML event-handler attributes were identified in the inspected page. Form submission, episode selection, retry and language synchronization are bound from the IIFE.
- The page is served through the existing `/podcasts` and `/podcasts/` rewrites in `frontend/vercel.json`. Those routes and the deployment root must remain unchanged.
- Dedicated browser regression coverage is in `tests/test_podcasts_ui.py`; `tests/test_podcasts_api.py` continues to cover the backend API.

## First extraction decision

**Selected and completed: extracted the page-local Podcasts IIFE from `frontend/podcasts.html` into a dedicated static JavaScript file, while retaining the HTML page and all current DOM/API contracts.**

Why this is the lowest-risk candidate:

1. It is a single page-local closure with no imports from the main MusicFinder application.
2. It has a small, explicit DOM surface and only two API endpoints.
3. It does not own shared authentication, global playback state, application routing, or provider adapters.
4. The current backend router is already a feature module, so moving its implementation would create more risk than value.
5. Main-page scripts, shared auth modules, `main.py`, `admin.py`, `library.py`, and the generated dashboard bundle have materially wider dependency surfaces.

Destination: `frontend/assets/js/pages/podcasts.js`. The existing `/podcasts` rewrites, page entry point, styles, markup IDs, API paths, localization key (`musicFinderLang`) and runtime behavior were retained. The external script is loaded at the end of the page, preserving the previous DOM-ready timing.

## Required regression tests before extraction

Add focused, free-tool tests before changing the script location:

1. **Page wiring:** the HTML loads the intended local JS file; the current form, input, results, title, count, busy-state and back-button hooks remain present.
2. **Search contract:** submit trims and validates the query, calls the exact `/podcasts/search` route, enters loading/busy state, renders results, and restores the submit control after success or failure.
3. **Episode contract:** selecting a show calls the exact episode route, renders episode metadata/audio safely, and the back-to-shows action re-runs the previous query.
4. **Localization contract:** `musicFinderLang` controls `lang`, `dir`, translated labels and placeholder; storage changes update the page.
5. **Safety contract:** text and URLs remain escaped/validated; external links retain safe target attributes; browser-provided feed URLs are never accepted.
6. **Failure/empty states:** short query, no results, API failure, missing episodes and retry behavior remain functional.
7. **Browser smoke test:** use installed Python Playwright/Chromium with mocked API responses; verify desktop and narrow mobile layout, form submit, selecting a show, returning to results, and Persian RTL.
8. Run the complete Python and JavaScript suites and `git diff --check` after extraction.

The tests were written against the original inline implementation and passed before extraction. The same tests passed after extraction. Recently Searched, favorites, and visual redesign were intentionally not included; those belong to later roadmap phases.

## Verification results

- Before extraction: `python -m pytest -q tests/test_podcasts_ui.py` — **5 passed** against the original inline implementation.
- After extraction: focused Podcasts UI/API tests — **15 passed** (6 browser UI tests and 9 API tests).
- Full Python suite: `python -m pytest -q` — **224 passed**.
- JavaScript syntax: `node --check frontend/assets/js/pages/podcasts.js` — **passed**.
- Active JavaScript suite: `node --test tests/*.js` — **9 passed, 0 failed**.
- `git diff --check` — exit code **0**, with only the previously observed line-ending warnings.
- A broad `node --test` from the repository root is not a valid project-suite command: it discovers archival scripts under `MF-Hub/Backups/` and `MusicFinder-Backups/`, producing 10 unrelated historical failures (missing archived `vitest` dependencies, scripts requiring command-line arguments, and an old Quick Access snapshot assertion). The correct active suite is `node --test tests/*.js`.

## Not selected / deferred

- `main.py` search/playback extraction: too many direct tests and provider/state dependencies for a first move.
- `admin.py`, `library.py`, and auth modules: shared authorization, identity and error contracts; avoid splitting them until their dependency cycle and contracts are explicitly redesigned and tested.
- `admin_ai/core/*`: compatibility re-exports; preserve both import paths.
- `frontend/index.html`: large inline application surface with contract tests and shared state.
- `frontend/agent-dashboard.js`: generated/bundled-looking 694 KB artifact; locate its true source/build project before any modularization.
- `updates.py`: depends on shared admin/auth behavior and is not an isolated feature boundary.

## Phase 1 exit criteria

- [x] Repository state rechecked and preserved.
- [x] Backend import and route map captured.
- [x] Frontend script, storage, API and event surfaces mapped at page level.
- [x] First low-risk extraction candidate selected with rationale.
- [x] Focused Podcasts page regression tests added and passing before extraction.
- [x] Podcasts page script extracted without changing the tested runtime behavior.
- [x] Focused tests, full-suite, active JavaScript suite, syntax and diff checks pass; architecture docs updated with final paths.

**Phase 1 first extraction complete.** The next phase is Phase 2 — compare Quick Access and Find an Issue / Report an Issue against their last known-good Git history. Do not start search-history feature implementation or visual redesign before that recovery phase is complete.
