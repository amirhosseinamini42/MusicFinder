# MusicFinder — Phase 3 Search Audit and Behavior Contract

**Date:** 2026-12-22
**Status:** Complete — audit, implementation and regression verification passed.
**Scope:** Main MusicFinder search and standalone Podcasts search. No backend or production changes are included.

## 1. Repository safety checkpoint

- Active branch: `feature/podcasts-smart-player-20261217`.
- HEAD: `94e6b2424da4c873ec15e72c261cd3fcec951675`.
- The working tree already contains extensive modified, staged and untracked files. All are pre-existing and must be preserved.
- Registered worktrees include the main integration, owner-agent, podcast release, auth, production-release and upload worktrees. `MusicFinder-upload` is marked prunable because its gitdir target is missing; it is preserved for the later dedicated Git cleanup phase.
- No reset, clean, stash, checkout, stage, commit, push, merge, worktree removal or deployment was performed.
- Environment files were not opened.

## 2. Existing behavior audit

### Main MusicFinder search

- DOM contract: `#searchSection`, `#musicSearchForm`, `#searchInput`, `#musicSearchButton`, `#resultsSection`, `#searchStatus` and `#searchResults`.
- Search is submitted through one real form. Button click and Enter share the submit handler; the handler blurs the input, disables the button and toggles the existing three-dot button animation.
- Search requests call `GET /search?q=...`; the currently disabled lyrics-search path calls `GET /lyrics/search?q=...`.
- `performSearch()` uses `window.mfSearchSeq` so older responses cannot replace newer results. It records a query before the request completes, then renders success or an error state.
- Existing history is stored in `localStorage` under `musicFinderSearchHistory`; after sign-in the active key becomes `musicFinderSearchHistory_<user-sub>`. The first account-scoped history may be initialized from a legacy Google-sub key or the anonymous key. Sign-out returns to the anonymous key.
- Existing history is trimmed, case-insensitively deduplicated, newest-first and capped at 30 entries. It appears only in the separate Search History section, not beside the Search Bar.
- Selecting an existing history item sets the input and calls `performSearch()` directly, bypassing the form submit handler and its button loading state.
- `goTo('searchSection')` and `goTo('home')` focus the input after navigation. No focus/click listener opens a history dropdown.
- Focus styling currently applies a warm amber `:focus-within` halo. The three-dot animation is already present in both the button and result-loading markup; it must be preserved rather than recreated or duplicated.
- Search history is browser-local and is not synchronized to a server. The account-key behavior is a local browser namespace, not cross-device account synchronization.

### Podcasts search

- DOM contract: `#podcastSearch`, `#query`, `#searchButton`, `#contentSection`, `#resultsTitle`, `#resultCount`, `#results` and `#backToShows`.
- The page-local IIFE lives in `frontend/assets/js/pages/podcasts.js`; its private state is `lang`, `lastQuery` and `selectedPodcast`.
- Search validates a minimum two-character query and calls `GET /podcasts/search?q=...&limit=20`. Episode navigation calls `GET /podcasts/{id}/episodes?limit=50`.
- Loading, empty, error, retry and episode states already exist. `aria-busy` is set on the content section. Persian/English copy and RTL are driven by the shared `musicFinderLang` preference.
- Search and selected-podcast state are currently in memory only. There is no podcast search history, dropdown, clear-history action or persistent query list.
- The Podcasts page does not currently load the homepage authentication client and cannot safely infer the signed-in account namespace. Its history therefore remains a separate browser-local context.
- There is no request sequence guard. Two overlapping searches can resolve out of order and an older response can replace the newer result set. The same view-race concern applies when a search overlaps episode navigation.
- Mobile search controls are already covered by a 390px viewport smoke test; dropdown positioning, keyboard interaction and focus management are not yet covered.

## 3. Shared Recently Searched contract

### Context isolation and persistence

1. Music search and podcast search are distinct contexts. A query submitted in one context must never appear in the other.
2. Preserve the existing MusicFinder history key and its account-scoped behavior to avoid losing current user data. Do not migrate or merge podcast queries into it.
3. Store Podcasts history under a new, versioned key: `musicFinderPodcastSearchHistoryV1`.
4. Both histories remain browser-local `localStorage` data. No query is sent to a new backend endpoint, and no search history is uploaded or synchronized across devices.
5. Queries are ordinary user-entered text. Do not store credentials, tokens, result payloads, listening data or other metadata in the history records.
6. If browser storage is blocked or full, search must continue to work; the dropdown should degrade to an empty/unavailable state without breaking the page.

### Data rules

- Trim leading/trailing whitespace; ignore blank submissions and invalid short podcast queries.
- Deduplicate case-insensitively while preserving the most recently submitted spelling and moving it to the top.
- Newest-first ordering.
- Preserve the main site's existing 30-record history cap. Show a compact maximum of 8 entries in its dropdown.
- Cap podcast history at 12 records and show all available records (maximum 12) in its dropdown.
- Record a valid submitted query when the request begins, including requests that later fail, matching current main-site behavior.
- Clear-history actions remove only the active context's key. Clearing Podcasts must not affect MusicFinder history and vice versa.
- No automatic expiry is introduced in this phase; users control deletion through the clear action.

### Dropdown and interaction rules

- Focus or click on either Search Bar opens its own dropdown even when the input is empty.
- When the input contains text, filter the visible history by a case-insensitive substring match; when empty, show the newest entries.
- An empty history shows a localized empty-state message rather than hiding the dropdown.
- Each history entry is a real button with accessible text; no emoji is used as an icon.
- Pointer selection must work even though the input loses focus during pointer interaction. Clicking an item fills the correct input and submits through the page's normal search path.
- Keyboard: ArrowDown/ArrowUp move the active option, Enter selects an active option (otherwise normal form submission remains intact), and Escape closes the dropdown and clears active-option state. Tab retains normal browser focus behavior.
- Clicking outside closes the dropdown. Focus changes between the input and dropdown must not close it before an option can be activated.
- Set and maintain `aria-expanded`, `aria-controls`, an appropriate listbox/option relationship, and a visible active state. Do not steal focus from the input during arrow-key navigation.
- The dropdown must remain within the viewport on phone, tablet and desktop widths. It must not cover the search submit control or create horizontal overflow.
- Persian and English labels, empty states, clear actions and accessible names must be provided. Direction follows the page's existing language contract.

### Request and loading behavior

- Keep the main MusicFinder latest-search-wins sequence guard.
- Add a latest-view-request guard to Podcasts so a stale search or episode response cannot overwrite a newer search/view.
- Reuse the existing three-dot animation and existing busy/loading states on the main site. Do not add a competing animation system.
- Keep current result rendering, API paths, error behavior and episode navigation contracts intact.
- Choosing a recent query must use the same submit/search path as a fresh query, including normal loading/disabled-button behavior.

## 4. Focus styling contract

- Retain a clearly visible keyboard focus indicator; do not remove outlines without an accessible replacement.
- Replace the overly warm/green-looking halo with a restrained, theme-consistent border/focus ring that is visually distinct from hover and idle states.
- Avoid text-selection artifacts when focusing or selecting a history item. Do not globally disable text selection; only adjust the search control's focus/selection styling where browser testing demonstrates a problem.
- Respect `:focus-visible` and `prefers-reduced-motion`.

## 5. Regression coverage required before completion

### Main MusicFinder

- Dropdown opens on focus and click with both empty and populated history.
- Empty state, filtering, newest-first order, case-insensitive dedupe, 30-item cap and clear action.
- Anonymous and account-scoped history continue to use their existing keys; switching auth context does not leak the active account's history into another context.
- Pointer selection and ArrowUp/ArrowDown/Enter/Escape behavior.
- Selecting a recent item goes through the form submit path and shows the existing loading dots.
- Search success, empty/error behavior and latest-search-wins remain intact.
- Focus-visible styling, Persian/English labels, RTL and mobile dropdown geometry.

### Podcasts

- Dropdown opens on focus and click, including with an empty input; empty state is localized.
- Separate versioned key, persistence across reload, dedupe/order/12-item cap and clear action.
- No music-history contamination and no podcast-history leakage into the main site.
- Pointer and keyboard selection re-run the selected query through the normal podcast search function.
- Latest-view-request guard prevents stale search/episode results from replacing a newer view.
- Existing empty/error/retry/episode states and language preference remain intact.
- Desktop and mobile viewport geometry, keyboard and focus behavior.

## 6. Out of scope

- Podcast favorites and Discover selection persistence belong to Phase 4.
- Favorite Songs, keyboard-navigation flicker and Your Music Taste belong to Phase 5.
- Global visual redesign and theme work belong to Phase 6.
- No backend history API, account synchronization, production deployment or Git history operation is introduced here.

## 7. Audit conclusion

The main page already had a usable local history store but exposed it only in a separate page section; its dropdown and accessible keyboard interaction were missing. Podcasts had no history persistence and had a response-order race. The implementation preserves the established MusicFinder storage contract, adds an isolated Podcasts key, applies the same interaction contract on both pages, and adds explicit browser regression coverage before any visual redesign.

## 8. Implementation delivered

- Added `frontend/assets/js/core/recent-searches.js` with guarded localStorage read/add/clear operations, whitespace trimming, case-insensitive deduplication, newest-first ordering and configurable caps.
- Main MusicFinder keeps `musicFinderSearchHistory` and its existing signed-in account suffix/migration behavior. The existing Search History section remains available; the new dropdown shows up to 8 filtered entries while the underlying store retains up to 30.
- Podcasts now stores up to 12 entries in `musicFinderPodcastSearchHistoryV1`. This key is independent of music history and remains local to the browser profile because the standalone Podcasts page does not load the homepage auth client.
- Both dropdowns open on input focus/click even when empty, filter while typing, show localized empty/no-match messages, expose a clear action, support pointer selection and ArrowUp/ArrowDown/Enter/Escape, and keep focus on the input while navigating options.
- Selecting a MusicFinder history item now uses `requestSubmit()` so it follows the normal form loading/disabled-button path. Podcast history selection calls the normal podcast search function.
- The main page reuses its existing three-dot loading animation and existing `/search` / `/lyrics/search` behavior. Podcast endpoints remain unchanged.
- Added a Podcasts view-sequence guard so stale search or episode responses cannot overwrite a newer view.
- Adjusted the main Search Bar focus ring to a restrained cool-neutral treatment; preserved a visible focus indicator and reduced-motion behavior.
- Added `tests/test_recent_searches_ui.py` for browser behavior and `tests/test_recent_searches_storage.js` for storage isolation, dedupe, ordering and limits.

## 9. Final verification

- `python -m pytest -q` — **232 passed**.
- `node --test tests/*.js` — **10 passed, 0 failed**.
- `node --check frontend/assets/js/core/recent-searches.js` — passed.
- `node --check frontend/assets/js/pages/podcasts.js` — passed.
- `git diff --check` — exit code **0**. Git emitted only the pre-existing LF-to-CRLF warnings for `frontend/admin.html` and `frontend/index.html`.
- The new browser tests cover empty dropdowns, filtering, clear behavior, keyboard and pointer selection, music/podcast isolation, persistence after reload, Persian RTL, mobile dropdown geometry, focus styling, and out-of-order podcast search responses.
- Branch remains `feature/podcasts-smart-player-20261217`; HEAD remains `94e6b2424da4c873ec15e72c261cd3fcec951675`.
- The pre-existing modified/staged/untracked worktree was preserved. No reset, clean, stash, checkout, stage, commit, push, merge, worktree removal or deployment was performed.

## 10. Remaining boundaries

- History is browser-local, not cross-device synchronized. Main MusicFinder retains its existing account-namespaced localStorage behavior; Podcasts remains browser-profile scoped until a future authenticated shared-account contract is deliberately designed.
- Search history is plain browser localStorage. Users can clear each context independently; this phase does not add server-side retention, expiry or account export.
- Podcast favorites and Discover selection persistence remain Phase 4 work. Global visual redesign remains Phase 6 work.

**Phase 3 complete.** Phase 4 may begin only after the user authorizes it.
