# MusicFinder — Project Structure and Organization

Updated: 2026-12-22

## Current architecture

### Frontend (`frontend/`)

- `index.html`: main MusicFinder experience. It currently contains a large amount of inline UI logic and styling; do not split it in a blind bulk edit. The standalone Recommend section is separate from For You; Favorite Songs filtering and the listening-based Your Music Taste profile also remain in this page's inline feature logic.
- `admin.html`, `podcasts.html`, `updates.html`: separate page entry points.
- `assets/js/pages/podcasts.js`: page-local Podcasts discovery, episode and localization behavior, loaded by `podcasts.html`.
- `assets/js/core/recent-searches.js`: small shared browser-local storage helper used by the main MusicFinder and Podcasts search-history dropdowns; the two pages pass separate storage keys.
- `assets/js/core/podcast-library.js`: Podcasts-only browser-local persistence for Favorite Podcasts and the last selected Discover podcast/query; kept separate from search-history storage.
- `assets/js/core/seasonal-brand.js`: shared date-driven brand controller. It keeps the Santa-hat M mark through 2027-01-02 and switches to the navy-scarf mark from local midnight on 2027-01-03; it updates in-app logo images and the browser favicon.
- `assets/css/theme.css`: shared semantic Winter theme tokens and page-level visual overrides for Homepage, Podcasts, Updates and Admin. It is intentionally loaded after each page's legacy inline styles so the existing page structures and feature logic remain intact.
- `assets/icons.svg`: shared SVG symbol sprite for navigation, search, music, profile, podcast, favorites, status and utility icons.
- `assets/musicfinder-mark.svg`, `assets/musicfinder-mark-scarf.svg`: matching vector M marks for the two seasonal logo states.
- `agent-dashboard.js`: large standalone admin-agent dashboard bundle/source. Its internal feature boundaries need a dedicated dependency audit before modularization.
- `auth-client.js`, `auth-ui.js`, `auth.css`: authentication client and UI.
- `uploads-integration.js`: upload integration.
- `api/preview.js`: preview API route.
- `assets/`: images, shared CSS, JavaScript modules, the SVG icon sprite and seasonal brand assets.
- `vercel.json`: frontend rewrites; keep the frontend deployment root and route behavior intact during cleanup.

### Backend (root-level Python modules)

- `main.py`: current FastAPI application entry point and mounts the feature routers. It also still contains several API endpoints and shared provider logic.
- `admin.py`, `library.py`, `updates.py`, `podcasts.py`: feature/API modules imported directly by `main.py` and by one another.
- `auth_google.py`, `auth_supabase.py`, `mf_policy.py`: shared identity and policy modules.
- `playback_providers.py`: shared playback adapter contract.
- `admin_ai/`: MusicFinder-specific agent integration, adapters, provider implementations, validation and dashboard API.
- `agent_core/`: provider-independent agent engine. `admin_ai/core/*.py` contains backward-compatible re-exports from `agent_core`; these are intentional compatibility modules, not duplicate implementations.

The root-level backend modules are deployment/import entry points today. Moving them into a new package without updating deployment configuration, import paths, and tests would break the application. Keep them in place until a controlled router/service extraction is implemented and verified.

## Dependency findings from the audit

- `main.py` is about 1,195 lines and currently owns Spotify/Jamendo search, lyrics routes, Audius and Internet Archive matching, playback resolution, artist/album routes, and application middleware. It is a clear future extraction target, but it is also imported directly by several API tests.
- `admin.py` is not isolated to the admin page: `updates.py`, `admin_ai/api.py`, `admin_ai/dashboard_api.py` and `admin_ai/tools.py` depend on its authentication, owner checks or REST helpers.
- `library.py` provides shared error and identity/database behavior used by `admin.py`, `auth_google.py`, and authentication tests. It must not be split by page without preserving those contracts.
- `admin_ai/core/*.py` re-exports `agent_core.core.*` for backward compatibility. Tests still import through the compatibility path, so both paths must remain valid during any transition.
- `frontend/index.html` is roughly 8,000 lines and contains multiple inline style/script blocks. Existing JavaScript contract tests extract inline scripts from this file, so externalizing scripts requires updating and retaining those tests.
- `frontend/podcasts.html` retains its markup/styles and loads its page-local behavior from `frontend/assets/js/pages/podcasts.js`. The extracted IIFE retains its private state, DOM hooks, API paths and language preference contract; browser regression tests cover search, episode selection, localization, failure states and safe text rendering.
- `frontend/agent-dashboard.js` is roughly 694 KB and appears to be a bundled/minified React output. No obvious dashboard source/build project is present in the active frontend folder. Do not hand-split this generated bundle; locate or restore its source project first.
- The active frontend deployment rewrites live in `frontend/vercel.json`. Preserve `/podcasts`, `/updates`, and `/adminpanel` routing while reorganizing pages or assets.

These dependencies explain why the first cleanup moved only detached backups and old logs. The next code-organization work should extract one feature at a time behind stable imports, starting with a dependency map and focused regression tests for the playback/search routes. It should not be a mass file move.

### Supporting directories

- `tests/`: Python API/security/browser tests and JavaScript UI/storage contract tests. `test_winter_theme_ui.py` covers the shared theme at phone, tablet and laptop widths in LTR/RTL; `test_seasonal_brand.js` covers the local-date logo boundary, page wiring, semantic tokens and SVG sprite.
- `migrations/`: ordered database migration SQL. Do not rename or reorder migrations.
- `docs/`: setup notes, API contracts, progress reports and this architecture document.
- `MusicFinder-Backups/`: historical source snapshots and recovery artifacts. Preserve; never treat as disposable cache.
- `logs/`: local runtime logs, not application source.

## Worktrees and neighboring projects

The following directories are registered Git worktrees or separate project material. They must not be renamed, moved, or deleted as part of ordinary folder cleanup:

- `.worktree-main-integration/`
- `.worktree-owner-agent-20261118/`
- `.worktree-podcasts-release-clean/`
- `.worktree-podcasts-smart-player/`
- `MusicFinder-auth-final/`
- `MusicFinder-auth-test/`
- `MusicFinder-production-release/`
- `MusicFinder-upload/`
- `MF_Og/` (registered linked worktree)
- `MF-Hub/` (separate Agent-Core project material)

`.deploy-worktree-lyrics-disabled/` is an unregistered deployment snapshot. It is preserved pending a separate check of its provenance and whether any external deployment workflow still uses it. `.vercel/` is local deployment metadata and is ignored by Git.

## Safe organization performed

Loose root-level historical copies were moved, not deleted, into `MusicFinder-Backups/Root-Cleanup-2026-12-22/`:

- `snapshots/`: old source and security backup copies.
- `tests/`: an old test backup copy.
- `patches/`: a standalone patch artifact.
- `diagnostics/`: a saved command-output artifact.
- `ROOT-CLEANUP-MANIFEST.csv`: original path, destination, byte size and SHA-256 for each moved file.

Local backend/frontend logs were moved into `logs/local-2026-12-17/`. All moved files are retained byte-for-byte and have SHA-256 entries in the manifest where applicable.

`.gitignore` now excludes local caches, logs, backup archives and linked worktrees so they cannot accidentally be staged as application source. No environment file was opened, moved, or modified.

## Target modular structure (planned, not yet applied)

The next architecture refactor should be incremental and test-driven:

```text
MusicFinder/
├── main.py                    # stable deployment entry point
├── backend/                   # introduced gradually behind compatibility imports
│   ├── api/                   # route composition and versioned routers
│   ├── features/              # admin, library, podcasts, updates, playback
│   ├── auth/                  # identity adapters and session policy
│   ├── services/              # external provider integrations
│   └── shared/                # errors, policy, common contracts
├── admin_ai/                  # application-specific agent integration
├── agent_core/                # provider-independent agent engine
├── frontend/
│   ├── pages/                 # future page-specific modules, introduced gradually
│   ├── assets/
│   │   ├── css/
│   │   ├── js/
│   │   │   ├── core/
│   │   │   ├── features/
│   │   │   └── pages/
│   │   └── images/
│   └── api/
├── migrations/
├── tests/
├── docs/
├── logs/                      # local only, ignored
└── MusicFinder-Backups/       # recovery material, ignored
```

This is a target, not a claim that the folders already exist. Before each extraction, map imports, DOM contracts, event listeners, deployment paths and test fixtures. Keep shared authentication, playback state, routing, provider contracts and other cross-feature services centralized rather than copying them into feature folders.

## Rules for future cleanup

1. Never delete a backup solely because its name looks old.
2. Never move a registered Git worktree manually.
3. Keep secrets and environment files out of logs, manifests and source control.
4. Preserve stable deployment entry points until their replacement is verified.
5. After every extraction, run the focused tests, the full test suite, import checks and frontend syntax/contract checks.
6. No production deployment, push, merge or release without explicit authorization.
