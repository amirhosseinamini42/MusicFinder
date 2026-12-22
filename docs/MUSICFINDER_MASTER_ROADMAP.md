# MusicFinder — Master Roadmap and Handoff

**Last updated:** 2026-12-22
**Purpose:** Single source of truth for the planned MusicFinder work and the exact point where the previous work session stopped.

## 1. Product and working principles

The goal is to improve MusicFinder as an existing product: professional visual design, reliable features, maintainable code, and a clean project structure. This is an incremental upgrade, not a rewrite.

Rules that apply to every stage:

1. Do not rebuild the project from scratch.
2. Work in small, verifiable stages. Finish and test the current stage before moving to the next.
3. Keep unrelated features untouched when fixing a specific area.
4. Preserve shared and critical dependencies. Do not split authentication, playback state, routing, provider contracts, or other shared services into duplicate implementations.
5. Inspect imports, references, runtime behavior, deployment configuration and tests before moving or deleting files.
6. Never delete backups or historical worktrees just because they look old. Preserve recovery material unless its provenance and lack of use are established.
7. Keep Persian and English UI text, errors, tooltips and accessibility labels in sync.
8. No paid services or subscriptions. Figma and Context7 may be used where available. Do not use paid Testifly or Mobbin features; use free test tooling and public design references instead.
9. No production changes, deployment, release, push, merge or commit without the user's separate explicit authorization.
10. Do not expose secrets in logs, reports, manifests or source control. Do not open or modify environment files as part of routine cleanup.

## 2. Tools and cost constraints

- **Chat On Steroids:** local project access, PowerShell, file inspection and test execution.
- **Figma:** design exploration and Design System work, subject to actual file access.
- **Context7:** current library/framework documentation.
- **Testifly:** paid; excluded.
- **Mobbin:** paid; excluded.
- **Testing alternatives:** existing Python/JavaScript tests, browser devtools, Playwright if already available or installable without paid service, and manual responsive checks.

Do not ask the user to buy or upgrade Testifly or Mobbin.

## 3. Complete product worklist

The following 18 requested improvements remain in scope. Their implementation status must be checked against the current source before marking any item complete.

1. Remove the decorative Christmas dots at the top of the homepage.
2. Replace emoji used as icons in Podcasts and elsewhere with consistent real SVG/site icons. No emoji as UI icons or design substitutes anywhere on the site.
3. Fix Search focus styling (including outline, box-shadow, selection and focus states); restore the three-dot loading animation and show results correctly after search.
4. Reduce excessive Christmas styling and balance the visual identity.
5. Remove the Christmas Songs section and restore Recommend.
6. Unify and soften page backgrounds and ambient lighting; avoid disconnected, artificial-looking glow effects.
7. Change Christmas Theme to Winter/Snowy Theme. After 2027-01-02, automatically replace the Santa hat on the M logo with a navy scarf that fits the logo shape. This must be date-driven, not a manual toggle.
8. In Podcasts, remove the halo around Back to MusicFinder and use a shape consistent with the site's controls (similar to Admin Panel).
9. Fix podcast selection so a clicked podcast is persisted and appears in Discover.
10. Add fully functional Favorite Podcasts and Recently Searched. Recently Searched must appear when the user clicks or focuses the Search Bar, both on the main MusicFinder site and on the Podcasts page. Keep the two search contexts correctly scoped (music searches on the main site, podcast searches on Podcasts), persist recent queries reliably, and support selecting a previous query to run it again. Include appropriate empty, loading and error states, keyboard interaction, and Persian/English text. Avoid showing stale or cross-context results.
11. Fix the flash/flicker of an incomplete section during keyboard-shortcut navigation between sections.
12. Redesign Favorite Songs filter to match the current visual system and responsive behavior.
13. Restore the exact previous Find an Issue / Report an Issue capability using Git history. Keep all new UI and messages bilingual.
14. Redesign the menu: clear item layout, dedicated icons, and a more visible/clickable profile with a subtle background shape. Preserve menu behavior.
15. Reduce the dominance of brown and establish a calm, balanced palette aligned with the music identity.
16. Restore Quick Access from previous Git commits, not by guessing or recreating from memory.
17. Ensure responsive behavior across phones, tablets, laptops and larger displays; test all significant changes at multiple viewport sizes.
18. Redesign Your Music Taste: repeated clicks on one track must not inflate taste signals; show genres, a short playful/psychological-style description without claiming diagnosis, and one representative track. Do not show the analysis until at least 10 tracks have actually been listened to on the site.

## 4. Project organization and architecture work

### Completed initial organization

- Audited the active Git branch, HEAD, worktrees, tracked/untracked changes, deployment configuration, major entry points and important import relationships.
- Moved 13 loose root-level backup/log/patch/diagnostic artifacts without deleting them. Their original paths, destinations, sizes and SHA-256 hashes are recorded in:
  `MusicFinder-Backups/Root-Cleanup-2026-12-22/ROOT-CLEANUP-MANIFEST.csv`
- Historical source copies are under `MusicFinder-Backups/Root-Cleanup-2026-12-22/snapshots/`.
- Detached test backup is under `.../tests/`.
- Patch artifact is under `.../patches/`.
- Diagnostic artifact is under `.../diagnostics/`.
- Local runtime logs are under `logs/local-2026-12-17/`.
- Updated `.gitignore` for local caches, logs, backup archives and linked worktrees.
- No environment files were opened, moved or modified.
- Verified all 13 archived files against their SHA-256 manifest entries.

### Architecture findings

- `main.py` is approximately 1,195 lines and combines application setup with multiple API features, including search, lyrics, playback resolution, artist and album routes. Several tests import it directly.
- `admin.py` is shared beyond the admin page; `updates.py`, `admin_ai/api.py`, `admin_ai/dashboard_api.py` and `admin_ai/tools.py` depend on its authentication, owner checks or REST helpers.
- `library.py` provides shared error, identity and database behavior used by `admin.py`, `auth_google.py` and authentication tests.
- `admin_ai/core/*.py` re-exports `agent_core.core.*` for backward compatibility. Preserve both import paths during transitions.
- `frontend/index.html` is approximately 8,000 lines and contains multiple inline style/script blocks. Existing JavaScript contract tests extract inline scripts from it.
- `frontend/agent-dashboard.js` is approximately 694 KB and appears to be a generated/bundled React output. Locate its source project before attempting to split or regenerate it.
- `frontend/vercel.json` controls active frontend routes, including `/podcasts`, `/updates` and `/adminpanel`. Preserve these routes and the frontend deployment root.
- Registered worktrees and separate project folders must not be manually renamed or deleted. See `docs/PROJECT_STRUCTURE.md` for the audited list and details.

### Next architecture stage — not yet started

Modularize the backend and frontend incrementally, one feature boundary at a time:

1. Build a more detailed import/reference and runtime dependency map for the feature selected for extraction.
2. Identify shared contracts, state, DOM hooks, API routes and deployment assumptions.
3. Add or confirm focused regression tests before moving implementation code.
4. Extract implementation into a coherent module while keeping stable compatibility imports/entry points.
5. Update imports, build/runtime references and tests in the same controlled change.
6. Run focused tests, the full suite, frontend syntax/contract checks and relevant browser/responsive checks.
7. Only then mark the extraction complete and choose the next feature.

Do not perform a mass move of `main.py`, `admin.py`, `library.py`, `index.html` or the dashboard bundle. The target structure in `docs/PROJECT_STRUCTURE.md` is a direction, not a claim that those folders/modules already exist.

## 5. Ordered delivery plan — preparation before visual redesign

The sequence below is deliberate: first establish a safe baseline and understand the architecture, then recover lost capabilities, then complete functional behavior and shared interaction patterns, and only after that carry out the visual redesign. Do not start a later phase while the current phase has unresolved failures.

### Phase 0 — Baseline, inventory and risk control

1. Re-check the active branch, HEAD, working-tree changes and registered worktrees before every work session.
2. Read this roadmap and `docs/PROJECT_STRUCTURE.md`; preserve all existing user changes and recovery material.
3. Inventory the current behavior of all 18 requested items. Mark each as working, broken, missing, or not yet verified based on source inspection and reproducible tests.
4. Establish a test baseline: run the existing Python and JavaScript suites, record failures separately from regressions, and confirm which browser/responsive test tools are already available without paid services.
5. Identify deployment entry points, shared state, API contracts, localization mechanisms, storage boundaries and critical dependencies. Do not edit application code during this inventory.

**Phase 0 baseline completed on 2026-12-22.** The source-based 18-item inventory, repository snapshot, architecture boundaries, tool availability and exact test results are recorded in `docs/PHASE0_BASELINE_REPORT.md`. Results: Python **218 passed**; JavaScript **9 passed, 0 failed**; `git diff --check` exit code **0** (only existing line-ending warnings). No application code was changed. Items requiring visual/browser confirmation remain marked as unverified rather than being treated as complete.

### Phase 1 — Architecture and modularization plan

1. Build detailed import/reference and runtime dependency maps for the frontend and backend.
2. Map feature boundaries, shared contracts, DOM hooks, event listeners, API routes, persistence and deployment assumptions.
3. Select the smallest low-risk extraction candidate based on evidence, not preference. Search and Playback are candidates only; the audit must determine whether they are safe to separate.
4. Add or confirm focused regression tests before moving implementation code.
5. Extract one feature at a time behind stable compatibility imports/entry points; preserve shared authentication, playback state, routing and provider contracts.
6. Run focused tests, the full suite, frontend syntax/contract checks and relevant browser checks after each extraction.
7. Complete and document the architecture stage before starting unrelated feature work.

**Phase 1 completed — 2026-12-22:** Backend imports/routes and frontend page-level script/storage/API/event surfaces were mapped in `docs/PHASE1_ARCHITECTURE_REPORT.md`. The self-contained Podcasts page IIFE was extracted to `frontend/assets/js/pages/podcasts.js` only after focused browser tests passed against the original inline implementation. Final verification: Python **224 passed**; active JavaScript suite **9 passed, 0 failed**; extracted script syntax check passed; `git diff --check` exit code **0** (existing line-ending warnings only). Shared auth/library/admin modules, `main.py`, homepage scripts and the generated dashboard bundle remain untouched. No deployment, commit, push or merge was performed.

### Phase 2 — Recover missing/previously working capabilities

1. Inspect Git history and identify the last known-good implementation of Quick Access. Compare dependencies and restore it without guessing or overwriting unrelated work.
2. Inspect Git history and restore Find an Issue / Report an Issue from its last known-good implementation, including its original behavior and bilingual UI.
3. Add regression tests for both restored capabilities and verify them locally.

**Phase 2 completed — 2026-12-22:** Git history across available refs contained no matching commits for the exact Quick Access / Report an issue feature signatures. A preserved known-good snapshot was found at `MusicFinder-Backups/Pre-Spotify-Embed-Sync-20261217-002246/frontend_index.html`. The current `frontend/index.html` feature-specific slices (Quick Access markup/controller, Report translations/renderer/styles) are byte-for-byte identical to that snapshot, so the functionality was already present in the working tree; no risky whole-file restore was performed. Added `tests/test_about_report_issue_ui.py` and verified desktop/mobile Quick Access, bilingual About reporting and safe Gmail compose link behavior. Results: Python **227 passed**; focused Quick Access Node suite **3 passed**; `git diff --check` exit code **0** with existing line-ending warnings only. Details: `docs/PHASE2_RECOVERY_REPORT.md`. No production or Git history changes were made.

### Phase 3 — Search behavior and shared search experience

1. Audit the main-site Search Bar and the Podcasts Search Bar independently, including their current state, event handling, storage and result flows.
2. Define a consistent Recently Searched contract with separate contexts: music search history for the main site and podcast search history for Podcasts. Decide and document the persistence mechanism and privacy/clear-history behavior before implementation.
3. Implement the dropdown so Recently Searched appears when the user clicks or focuses either Search Bar, including when the field is empty. Selecting a history item must re-run that query in the correct context.
4. Add empty state, clear-history behavior, duplicate handling, sensible ordering/limits, keyboard navigation, focus/blur handling and bilingual labels. Do not mix music and podcast history.
5. Fix Search focus/outline/selection styling and restore the three-dot loading animation; verify that results appear correctly after search.
6. Test both search contexts for persistence across navigation/reload as appropriate, keyboard and pointer interaction, and mobile behavior.

**Phase 3 completed — 2026-12-22:** Audited both search flows and documented the behavior contract in `docs/PHASE3_SEARCH_AUDIT_AND_CONTRACT.md`. Added the shared storage helper `frontend/assets/js/core/recent-searches.js`; retained the existing MusicFinder history key and account-scoped behavior; added isolated Podcasts history under `musicFinderPodcastSearchHistoryV1`. Both search bars now open a filtered Recently Searched dropdown on focus/click, including an empty-state dropdown, with localized copy, clear actions, pointer selection, ArrowUp/ArrowDown/Enter/Escape handling and accessible active-option state. The MusicFinder Search History section remains intact. The existing three-dot loading animation and search API paths were preserved; recent-item selection uses the normal submit path. Podcasts now guards against stale search/episode responses replacing a newer view. Focus styling was adjusted to a restrained cool-neutral focus ring. Added browser and storage regression tests. Verification: Python **232 passed**; JavaScript **10 passed, 0 failed**; both new JS files pass `node --check`; `git diff --check` exit code **0** (only existing LF-to-CRLF warnings for `frontend/admin.html` and `frontend/index.html`). No backend, production or Git-history changes were made. Branch and HEAD remained unchanged.

### Phase 4 — Podcast functionality

1. Fix podcast selection so a clicked podcast is persisted and appears in Discover.
2. Implement Favorite Podcasts with real persistence and working add/remove/filter behavior.
3. Verify Recently Searched on Podcasts as part of the shared search phase; do not create a second, conflicting history implementation here.
4. Add focused API/UI tests and verify navigation, reload and empty/error states.

**Phase 4 completed — 2026-12-22:** Added `frontend/assets/js/core/podcast-library.js` as the isolated local persistence layer. Selecting a podcast to open its episodes now saves the podcast metadata and the Discover query under `musicFinderPodcastDiscoverV1`; after reload the page reruns that query and restores the selected show into Discover, including when it is absent from the fresh API result list. The selected card is visibly marked. Added Favorite Podcasts with a separate `musicFinderFavoritePodcastsV1` store, add/remove controls, live count, Favorites filter, reload persistence and return-to-Favorites behavior after opening episodes. Favorites are capped at 100 records; podcast IDs and stored HTTPS URLs are validated. The two stores remain browser-local and separate from Recently Searched. Existing Apple search/RSS API contracts and backend routes were not changed. Verification: Python **234 passed**; JavaScript **11 passed, 0 failed**; both podcast JS modules pass `node --check`; `git diff --check` exit code **0** (only existing LF-to-CRLF warnings for `frontend/admin.html` and `frontend/index.html`). Full details: `docs/PHASE4_PODCAST_FUNCTIONALITY_REPORT.md`. No backend migration, production change, Git history operation, commit, push, merge or deployment was performed.

### Phase 5 — Core interaction and content correctness

1. Fix keyboard-shortcut navigation flicker between sections.
2. Redesign Your Music Taste logic: repeated clicks on one track must not inflate signals; require at least 10 genuinely listened-to tracks; show genres, one representative track and a playful, non-diagnostic description.
3. Redesign Favorite Songs filter to match the current visual system and work responsively.
4. Verify that Recommend is restored and Christmas Songs is removed, without changing unrelated recommendation behavior.

**Phase 5 completed — 2026-12-22:** Fixed section-navigation flicker by revealing a destination section's motion-reveal descendants before programmatic scroll begins; keyboard activation through the menu now follows the same safe path. No dedicated global keyboard-shortcut handler exists in the current homepage source, so no new keybindings were invented. Your Music Taste now requires **10 distinct tracks**, each with **15 seconds of continuous active playback**; seeking gaps are not credited. Track and artist exploration counters are deduplicated, with a one-time normalization of legacy inflated click counters. Genre metadata is retained/refreshed from artist profiles, and the profile displays one latest-qualified representative track with explicitly playful, non-diagnostic copy. Favorite Songs search now covers title, artist and album, normalizes case/diacritics, uses locale-aware sorting, and includes a clear action, live result count, localized no-match state and responsive layout. Restored the standalone bilingual **Recommend** section from known-good commit `3f2e242` while keeping it separate from For You; the Christmas Songs shelf was not restored and remains absent. Verification: Python **237 passed**; JavaScript **12 passed, 0 failed**; browser interaction tests **3 passed**; `git diff --check` exit code **0** (only existing LF-to-CRLF warnings for `frontend/admin.html` and `frontend/index.html`). Full details: `docs/PHASE5_CORE_INTERACTION_REPORT.md`. No backend, production or Git-history changes were made.

### Phase 6 — Visual system and theme

1. **6.0 Visual Audit — complete.** Audited the active local Homepage, Podcasts, Updates and Admin source, shared navigation/search/player surfaces, responsive breakpoints and RTL/LTR behavior. Compared the deployed pages separately; production is on a different release line and is stale relative to the active local branch.
2. **6.1 Design Tokens — complete.** Created the Figma Winter visual reference and a 21-variable semantic token collection; added the shared implementation in `frontend/assets/css/theme.css`.
3. **6.2 Winter/Snowy Theme — complete.** Replaced the old warm rain/grain layer with subtle CSS snowfall and cool ambient lighting. Added date-driven Santa-hat / navy-scarf M logo assets and `frontend/assets/js/core/seasonal-brand.js`; the transition occurs at local midnight on 2027-01-03.
4. **6.3 Navigation — complete.** Added a dedicated Profile entry to the menu, clearer account-control affordance, consistent menu spacing/focus states and a winter scrollbar. Existing navigation/auth behavior is preserved.
5. **6.4 Icon System — complete.** Added the shared `frontend/assets/icons.svg` sprite and replaced UI emoji/glyph icons with reusable SVG symbols across Homepage, Podcasts, Updates and Admin.
6. **6.5 Page Consistency — complete.** Aligned Homepage, Podcasts, Updates and Admin shared surfaces, buttons, search, cards, player and status treatments. Admin layout and business behavior were not redesigned.
7. **6.6 Responsive QA — complete.** Browser-tested phone (390px), tablet (768px), laptop (1365px) and desktop (1440px) layouts, including Persian RTL and English LTR. The Phone Harness emulator profiles had no browser app installed, so native-device validation remains unavailable.

**Phase 6 completed — 2026-12-22:** The Figma file `MusicFinder — Winter Visual System` contains editable desktop/mobile artboards and the semantic token collection. The implementation adds `assets/css/theme.css`, `assets/icons.svg`, two M logo variants and `assets/js/core/seasonal-brand.js`; aligns shared controls and page surfaces; removes the animated rain canvas; adds the local-date logo transition; and introduces a visible Profile menu entry. Existing page structure, Quick Access, search, playback, Favorites, Podcasts persistence, Admin workflows, backend routes and API contracts remain intact. Full details, audit evidence, tool/deployment status and remaining boundaries are in `docs/PHASE6_VISUAL_SYSTEM_REPORT.md`. Verification: Python **243 passed**; JavaScript **18 passed, 0 failed**; responsive theme browser suite **6 passed**; `git diff --check` exit code **0** (existing line-ending warnings only). No production deployment, commit, push or merge was performed.

### Phase 7 — Full verification and release readiness (no deployment)

1. **Complete.** Full Python and JavaScript suites and feature-specific regression tests passed.
2. **Complete within available browser coverage.** Playwright tests covered phone, tablet, laptop and desktop layouts; search, Podcasts search, menu, Favorites, persistence and RTL/LTR behaviors were exercised.
3. **Complete within automated coverage.** Language, accessible labels, keyboard navigation, focus, loading, empty and error states are covered by the existing UI contracts and browser tests.
4. **Complete within local smoke coverage.** Homepage, Podcasts, Updates and Admin each returned HTTP 200 in headless Chromium, with no uncaught page errors or horizontal overflow at 1365 × 900. Existing route rewrites were verified.
5. **Complete.** Evidence and remaining boundaries are documented in `docs/PHASE7_RELEASE_READINESS_REPORT.md`. Native physical-device testing and production publishing remain outside the completed actions.

**Phase 7 verification completed — 2026-12-22:** Python **243 passed** in 169.42 seconds; JavaScript **18 passed, 0 failed**; `pip check` found no broken requirements; direct Playwright smoke checks returned HTTP 200 and zero page errors for all four primary pages; the responsive Winter theme suite passed **6 tests**. Working-tree `git diff --check` exits 0. `git diff --cached --check` still reports extra blank lines at EOF in two already-staged files (`frontend/auth-ui.js`, `tests/test_auth_supabase.py`); they were left untouched to preserve the user's staged changes. No commit, push, merge, deploy, reset, clean, stash or worktree removal was performed.

Do not skip phases for convenience. The sequence can change only when concrete dependency or test evidence shows that another order is safer; document the reason before changing it. All 18 product requests remain in scope.

## 6. Exact handoff — Phase 7 completed on 2026-12-22

### Repository state at handoff

- Repository root: `C:\Users\Amir Hossein\OneDrive\Desktop\MusicFinder`
- Active branch: `feature/podcasts-smart-player-20261217`
- HEAD: `94e6b2424da4c873ec15e72c261cd3fcec951675`
- No commit, push, merge, deployment or release was performed.
- Production was not changed.
- The working tree already contained many modified, added and untracked files before this cleanup. These pre-existing changes were not reset or overwritten. Always re-run `git status --short --branch` before the next edit.
- Phase 6 implementation report: `docs/PHASE6_VISUAL_SYSTEM_REPORT.md`.
- Phase 7 verification report: `docs/PHASE7_RELEASE_READINESS_REPORT.md`.
- 13 detached backup/log/patch/diagnostic files were moved into the archive/log folders described above.

### Verification results

- `python -m pytest -q`: **243 passed in 169.42 seconds**.
- `python -m pytest -q tests/test_winter_theme_ui.py`: **6 passed**.
- `node --test tests/*.js`: **18 passed, 0 failed**.
- `python -m pip check`: **No broken requirements found**.
- Direct Playwright smoke check: Homepage, Podcasts, Updates and Admin all returned HTTP 200, with zero uncaught page errors and no horizontal overflow at 1365 × 900.
- `git diff --check`: exit code 0. Git printed only LF-to-CRLF working-copy warnings for `frontend/admin.html` and `frontend/index.html`.
- `git diff --cached --check`: extra blank lines at EOF in two pre-existing staged files; left untouched to preserve staged work.
- SHA-256 verification for all 13 moved files: **PASS**.
- Git branch and HEAD remained unchanged.
- No environment files were changed.

### First actions next session

1. Reconnect/check Chat On Steroids and verify the repository path.
2. Run `git status --short --branch`, `git rev-parse HEAD`, `git branch --show-current`, and `git worktree list --porcelain`. Do not assume the handoff state is unchanged.
3. Read this roadmap, `docs/PROJECT_STRUCTURE.md` and `docs/PHASE6_VISUAL_SYSTEM_REPORT.md` before editing.
4. Preserve every pre-existing modification and untracked file. Do not reset, clean, stash, overwrite or delete anything without inspecting its ownership and getting authorization where needed.
5. Phases 0–7 are complete for the current local scope. The next activity is a separate Git/branch/worktree consolidation and release decision, which must be planned with the user before execution. No branch, worktree or Git history changes are authorized by this completion. Production deployment, commit, push, merge or release still requires separate explicit authorization.

## 7. Completion reporting

When a stage is finished, report what changed, the exact tests run and their results, remaining risks, and the next stage. Never claim a test, connection, restore or production action succeeded unless it was actually executed and verified.
