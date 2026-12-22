# MusicFinder — Phase 0 Baseline Report

**Date:** 2026-12-22
**Scope:** Read-only baseline and source inventory. No application code was changed.

## Repository safety snapshot

- Repository: `C:\Users\Amir Hossein\OneDrive\Desktop\MusicFinder`
- Branch: `feature/podcasts-smart-player-20261217`
- HEAD: `94e6b2424da4c873ec15e72c261cd3fcec951675`
- The working tree already contains numerous modified, added and untracked files. They were preserved. No reset, clean, stash, stage, commit, push, merge or deployment was performed.
- Registered worktrees were inspected. `MusicFinder-upload` is still reported as prunable because its gitdir target is missing; it was not touched.
- Environment files were not opened or inspected.

## Baseline tests and tools

| Check | Result |
|---|---|
| `python -m pytest -q` | **218 passed** in 18.62s |
| `node --test` over all `tests/*.js` | **9 passed, 0 failed** |
| `git diff --check` | Exit code 0; only existing LF-to-CRLF working-copy warnings for `frontend/admin.html` and `frontend/index.html` |
| Python | 3.13.14 |
| Node.js | v24.21.0 |
| npm CLI | 11.19.0 via `npm.cmd`; PowerShell blocks the `npm.ps1` shim under the current execution policy |
| Python Playwright | Installed |
| Playwright Chromium binary | Present |
| Node Playwright / Puppeteer packages | Not installed |

No browser-driven visual or responsive test was run in this baseline. The availability check only confirms that Python Playwright and its Chromium executable are present.

## Current feature inventory

Statuses below reflect source inspection and the baseline tests only. Anything requiring visual judgment or live browser interaction remains explicitly unverified.

| # | Requested item | Baseline status | Evidence / notes |
|---:|---|---|---|
| 1 | Remove decorative Christmas dots | Not yet verified | No explicit Christmas marker was found in the active homepage source search. The visual origin of the dots still needs browser inspection. |
| 2 | Replace emoji UI icons with real icons | Broken / partial | Emoji remain in dynamic UI strings, including search-history and result headings. The shared icon system is not consistently used. |
| 3 | Search focus, loading dots and results | Partial | Main search has a three-dot loading state and submit handler. Existing search history is a separate section; there is no click/focus dropdown. Focus appearance has not been browser-verified. Podcasts also has no recent-search dropdown. |
| 4 | Reduce excessive Christmas styling | Not yet verified | No explicit Christmas theme identifier was found. Warm amber/brown treatments remain; visual balance needs browser review. |
| 5 | Remove Christmas Songs and restore Recommend | Partial / not yet verified | A working-looking `For You` recommendation flow exists in source. No explicit `Christmas Songs` label was found. Whether `For You` is the intended restored Recommend experience needs historical comparison. |
| 6 | Unify and soften backgrounds / lighting | Needs work | Homepage layers three dynamic radial gradients, a blurred `#backgroundArt` layer and a dark overlay. Podcasts defines separate brown radial backgrounds. Runtime visual impact has not been measured. |
| 7 | Winter/Snowy theme and date-driven logo scarf | Missing in inspected source | Homepage logo uses a static `/favicon-192x192.png` image. No date-driven Santa-hat-to-scarf transition was found. |
| 8 | Refine Podcasts back control | Partial | Current control is a simple text link. No explicit halo rule was found, but the requested site-matched button shape is not implemented in the inspected markup. |
| 9 | Persist selected podcast in Discover | Missing | Selecting a show only assigns the in-memory `selectedPodcast` variable and loads episodes. No persistence or Discover restoration path was found in the page. |
| 10 | Favorite Podcasts and Recently Searched in both contexts | Missing / partial | Main-site searches persist in local storage (up to 30) and appear in a separate Search History section. They do not appear in a Search Bar dropdown. Podcasts has neither favorites nor recent-search persistence; its selected show is in-memory only. |
| 11 | Fix keyboard-navigation flicker | Not yet verified | Navigation and keyboard handlers exist, but no reproducible browser test for the reported flicker was run. |
| 12 | Redesign Favorite Songs filter | Partial | Search/sort toolbar exists and its contract test passes. Final visual and cross-viewport verification remains outstanding. |
| 13 | Restore Find an Issue / Report an Issue | Partial | A bilingual Report an issue email-composer link exists in About. Its exact behavior has not yet been compared with the last known-good Git version. |
| 14 | Redesign menu and profile control | Partial / needs work | Drawer items are primarily text-only stacked controls. No dedicated per-item icon system or visible profile control inside the drawer was found; authentication currently mounts in the navbar's `authArea`. |
| 15 | Reduce brown dominance | Not yet verified | Homepage base background is dark blue-black, but warm amber accents and brown-toned overlays remain; Podcasts uses a brown base and brown radial gradients. Needs visual review. |
| 16 | Restore Quick Access | Present in current source | Desktop and mobile Quick Access markup and navigation helpers exist. The two Quick Access JavaScript contract tests passed as part of the 9-test JS suite. Historical parity still needs a separate review if required. |
| 17 | Responsive behavior across devices | Partial / not yet verified | Responsive CSS/media queries exist. No actual browser viewport matrix has been run yet. |
| 18 | Correct Your Music Taste behavior | Partial | Qualified listens are deduplicated by track and require 15 seconds of continuous playback; clicks alone do not qualify. The profile unlock target is 15 tracks, genres and a playful non-diagnostic description are present, but the current matching area displays up to three tracks rather than one representative track. |

## Architecture, contracts and storage boundaries

- **Backend entry point:** `main.py` creates the FastAPI app and mounts admin, public, agent, dashboard, library, podcasts and updates routers.
- **Frontend deployment routes:** `frontend/vercel.json` maps `/podcasts`, `/updates` and `/adminpanel` to their HTML entry points. Preserve the frontend deployment root and these rewrites.
- **Main-site search:** `/search` is called from `frontend/index.html`. Search history is stored in local storage under `musicFinderSearchHistory`, with account-scoped keys applied after authentication. Taste data is similarly stored under `musicFinderTasteV3` and account-scoped variants.
- **Podcasts:** `/podcasts/search` and `/podcasts/{collection_id}/episodes` are read-only API routes in `podcasts.py`. The page uses the shared `musicFinderLang` local-storage preference but currently keeps search and selection state only in memory.
- **Favorites and playlists:** existing `/library/favorites` and `/library/playlists` routes are implemented in `library.py`. These contracts concern songs/playlists and do not provide podcast favorites.
- **Localization:** the homepage uses its Persian dictionary and language setter; Podcasts has its own English/Persian `COPY` dictionary. Both read `musicFinderLang`.
- **Shared dependencies:** `main.py`, `admin.py`, `library.py`, auth modules, playback providers and the frontend inline-script contracts remain coupled. The existing compatibility re-exports under `admin_ai/core/` and `agent_core/` must be preserved.
- **Frontend test constraints:** `frontend/index.html` contains inline scripts parsed/exercised by contract tests. Any future extraction must preserve those contracts or update tests in the same controlled change.
- **Project layout:** no root `package.json` was found in the inspected listing. Node-based tests are run directly with Node's built-in test runner; Python Playwright is available for browser checks.

## Phase 0 conclusion

The baseline is established: the existing Python and JavaScript suites pass, repository state is recorded, the 18 requested items have initial source-based statuses, and the main deployment/storage/localization boundaries are identified. Several UI behaviors remain unverified until a controlled local browser pass. No application code was modified.

**Next phase:** Phase 1 — detailed frontend/backend dependency maps and selection of the smallest safe, test-backed modularization boundary. Do not begin feature redesign or visual changes before that architecture stage is complete.
