# NOT-AN-AI — Product UX audit

**Target:** NOT-AN-AI local research workspace (`index.html`). **Users:** people who need local calculations, offline text utilities, conversation history and cited Wikipedia research. **Goal:** make the next action obvious while explaining when information leaves the device. **Platform:** responsive web; dependency-free HTML/CSS/JavaScript. **Preserved:** Research workspace, conversation history/search, Summarize, Keywords, Outline, Statistics, Research, Command guide, Export chat, Settings, Updates, local text/Markdown import, saved drafts, offline-only mode, 20,000-character limit, source links and existing error/recovery behavior.

## 1. Top five friction points (ranked)

1. **Composer competed with utilities.** Import, draft controls and privacy options crowded the primary prompt. Fix: visually prioritize composer + Send, demote utilities, keep offline-only adjacent to submit.
2. **Toolbar lacked hierarchy.** Equal-weight commands crowded mobile widths. Fix: horizontally scroll common tools, emphasize Research, retain advanced actions in Command guide.
3. **History navigation lacked distinction.** New, search and active conversation needed clearer hierarchy. Fix: primary New conversation, separated search, active tint + border + existing `aria-current`.
4. **Progress and errors were easy to miss.** Fix: reserve status height, announce progress, preserve failed draft, put detailed errors in transcript and provide retry guidance.
5. **Mobile and keyboard affordances were weak.** Fix: responsive header/sidebar, larger targets, visible focus, skip link and reduced-motion support.

## 2. Visual upgrade specification

**Aesthetic:** calm technical research desk: ink-blue canvas, restrained blue action color, layered panels, source-oriented message cards. Not a generic social chat look.

**Typography:** Inter/system sans-serif, 1.55 body line-height, clear editorial headings; small uppercase metadata only for role/mode.

**Spacing:** 4px base scale (4, 8, 12, 16, 20, 24, 32, 40px); 980px content max; 280px sidebar; 16–18px message padding; 18px composer radius.

**Palette:** dark `#0b1220` background, `#121d2d` panel, `#18263a` raised panel, `#f2f6fc` foreground, `#b7c4d6` muted, `#8bc5ff` accent, `#34465d` border. Light `#f3f6fa` background, white panel, `#172337` foreground, `#46566d` muted, `#155d96` accent, `#c7d2df` border. Focus: `#ffd166` dark, `#8a4b00` light. Pale accent buttons use dark ink `#071626`. Rendered contrast still needs measurement.

## 3. Component and token state matrix

| Component | Default | Hover | Focus | Active | Disabled | Empty | Loading | Error / recovery |
|---|---|---|---|---|---|---|---|---|
| Primary button | Accent fill, dark text, 44px+ | Raised/border emphasis | 3px ring | Brief press | Reduced opacity | N/A | Disabled during request | Transcript error + restore draft |
| Secondary button | Panel + border | Raised panel | Visible ring | Brief press | Reduced opacity | N/A | Disabled if conflicting | Status explains recovery |
| Conversation item | Muted text | Raised panel | Visible ring | Accent tint + `aria-current` | N/A | Welcome state | History status | History error in status |
| Search | Panel + border | Border emphasis | Ring | Text selection | N/A | Search placeholder | “Searching…” | “No matches” / actionable error |
| Composer | Transparent in bordered panel | N/A | Parent focus-within ring | Enter submits; Shift+Enter newline | Disabled while busy | Prompt placeholder | Send disabled, `aria-busy` | Preserve draft and explain retry |
| Toolbar | Scrollable row | Raised panel | Visible ring | Research primary | N/A | N/A | Guarded while busy | Command validation status |
| Import/drop zone | Dashed border | Accent on drag | File input focus | Drag tint | N/A | File picker guidance | Read locally before insertion | Explain file type/size and recovery |
| Dialog | Raised, labelled heading | Button hover | Native modal + ring | Native open state | Approve hidden until candidate | N/A | Live progress | Explain failure and safe next step |
| Status region | Reserved muted line | N/A | N/A | N/A | N/A | Blank | Progress text | Human-readable error |

Tokens: `--bg`, `--panel`, `--panel-raised`, `--fg`, `--muted`, `--accent`, `--accent-strong`, `--line`, `--focus`, `--content`, `--space-*`.

## 4. WCAG 2.2 checklist

- [x] Keyboard-visible skip link.
- [x] Semantic header, navigation, aside, main, form, labels and native dialogs retained.
- [x] Accessible names for prompt, history search, theme and mobile sidebar toggle retained.
- [x] Strong focus indicators on buttons, fields, links and selects.
- [x] Reduced-motion preference respected.
- [x] Live status and message `aria-busy` retained.
- [x] Active conversation uses `aria-current`.
- [ ] Measure rendered contrast for every theme/state; target 4.5:1 normal text and 3:1 large text/UI boundaries where applicable.
- [ ] Keyboard-only walkthrough of sidebar, dialogs, toolbar, import and composer.
- [ ] Screen-reader test (NVDA/Firefox or VoiceOver/Safari) for messages, search, errors and dialogs.
- [ ] Verify 200% zoom, 320 CSS-pixel reflow, target sizes and forced-colors.
- [ ] Verify local-service unavailable/recovery states and browser online/offline hints; confirm the latter is not presented as proof of internet reachability.

Checked items are code-level affordances, not certification. Manual and automated verification remains required.

## 5. Implementation plan

### Quick wins completed
- Added dark/light design tokens and consistent spacing.
- Reworked header, sidebar, active history, toolbar, message cards and composer hierarchy.
- Made Research the primary toolbar action without removing commands.
- Improved mobile wrapping, sidebar overlay, horizontal tool scrolling and touch sizing.
- Added skip navigation, focus rings and reduced-motion support.
- Added a searchable keyboard command palette (Ctrl+K / Cmd+K) with command selection and Escape dismissal.
- Added separate local-service readiness and browser network indicators; the network label explicitly avoids claiming public internet reachability.
- Preserved command semantics, content, limits, local storage and API behavior.

### Structural refactors
1. Extract inline CSS and split JavaScript into navigation, rendering, composer, settings and update modules.
2. Replace ad-hoc status strings with idle/loading/success/recoverable-error state model.
3. Add browser tests for mobile navigation, focus order, dialogs, draft restoration, offline-only and empty states.
4. Add screenshot regression for dark/light at desktop, tablet and 320px.
5. Run axe-equivalent checks and manually verify contrast/screen-reader behavior.

**Verification note:** this audit is based on source inspection. No live screenshot, screen-reader run, contrast measurement or formal WCAG audit was performed.
- Added a mobile conversation drawer with a backdrop, Escape dismissal, focus transfer/return and keyboard containment, background scroll lock, and desktop-resize cleanup.

- Research answers now render a collapsible evidence panel with validated links, hostnames, and short source excerpts. The UI explicitly avoids implying that provider excerpts are independently verified.

- Evidence panels now support client-side filtering by title/hostname and sorting by original order, title, or hostname, with a live visible-source count.

- Added a persistent saved-source library: research cards expose Save source; the toolbar opens a local library dialog with safe external links and removal controls. Saved entries use a versioned SQLite migration and validated HTTP(S) URLs.

- Saved-source reader: focused excerpt view, safe original-source link, editable local notes (4,000-character limit), and persisted read/unread progress.
- Saved-source library search: filters the already-loaded local list by title, URL/hostname, excerpt, personal note, or tags without additional requests; empty matches remain clearly hidden until the query is cleared.
- Saved-source tags: up to 12 normalized tags per item, edited in the reader and displayed in the library; tag updates are persisted in a dedicated SQLite table with cascading cleanup. Reading status and notes are editable without fetching or scraping external pages.


- Added a local Research collections dialog: create named collections, add/remove saved-source membership, inspect collection contents, delete collections, and export Markdown. The dialog uses the existing local API and SQLite store; browser-generated Markdown exports stay on the device.


- Collection detail now includes instant local filtering across source title, URL, notes, excerpts and tags, with a live match count. Filtering operates on the already-loaded collection and does not change membership or issue extra requests. The reader-close flow refreshes the saved-source list before reopening it so tag edits are reflected in the visible search index.


- Collection detail supports selecting source cards and applying a tag addition or removal in one scoped operation. Selection count and action availability are exposed in the UI; the API validates collection membership, unique IDs, a 100-source batch ceiling, tag length and the per-source 12-tag limit before committing all changes atomically.


- Added a direct collection PDF download backed by a dependency-free local PDF generator. It paginates selectable text, includes collection metadata and source URLs/tags/notes/excerpts, returns a real `application/pdf` attachment, and imposes explicit input/source limits. Built-in Helvetica uses WinAnsi; unsupported Unicode is replaced, and the Markdown export remains available for full-text preservation.


- Collection metadata can now be edited in-place from collection detail. The form preloads current values, validates through the existing API limits/unique-name rule, refreshes the local collection list after saving, and exposes an inline status message.

- Collection exports now expose independent include/exclude controls for reading notes, source excerpts, and tags. The same selections apply to Markdown and PDF, and the PDF endpoint defaults to including all three for backwards compatibility.

- Saved research library now supports selecting visible search results and applying bulk read/unread status updates. The API validates unique source IDs and applies each batch in one SQLite transaction; failed batches do not partially update progress.

- Saved-source browsing includes a tag filter populated from the current local library. Filtering composes with text search, and bulk selection applies only to currently visible results. Saved-source API responses also include collection membership names, retrieved in one grouped query rather than per-row lookups.


- Saved-source library adds a collection-membership filter and explicit sorting by newest, oldest, title, or most recently read. Collection and tag filters compose with text search; bulk selection remains scoped to visible rows, and sorting reorders existing DOM nodes without reloading or mutating saved records.

- The saved-source reader now provides Previous/Next navigation over the currently visible, filtered and sorted library rows. Position is announced as “Source n of total”; boundary buttons are disabled, and Left/Right arrow shortcuts work only while the reader is open and focus is outside editable controls.

- Saved-source filters now announce visible/total result counts and provide a one-action clear-filters control. When a filter hides a source, its bulk-selection checkbox is cleared so a later broader filter cannot silently re-include it in a bulk update. The select-visible action and selection count stay scoped to the current visible result set.
- Added a reading-status filter (All / Read / Unread) that composes with text, tag and collection filters. Clear filters resets every filter, and hidden rows remain excluded from bulk selection.
- Reader navigation now protects pending note/tag edits: Previous and Next are disabled while the current reader content differs from the saved record, with an inline explanation. Saving locally restores navigation; this prevents accidental loss when moving through a filtered reading sequence.

- Reader close protection now complements navigation protection: the Close control is disabled while notes or tags are dirty, and the dialog intercepts Escape with a save-first explanation. This avoids silently discarding pending reader edits through either navigation or dismissal.

- Reading-progress changes now persist pending notes and tags together with the read/unread state. The reader rehydrates its fields from the refreshed saved-source record and compares source identifiers consistently across numeric/string API representations.


## 6. Phase 2 implementation update — 28 December 2026

- Added a dedicated 320–420 CSS-pixel reflow layer: composer actions stack, dialogs stay inside the viewport, source filters wrap, and message cards use the available width.
- Added Windows forced-colors support using system color tokens for keyboard focus, control boundaries and links.
- Added browser regression coverage for 320px page-level horizontal overflow and keyboard focus visibility in forced-colors mode.
- The research toolbar intentionally remains horizontally scrollable; this is contained within the toolbar and is not page-level overflow.
- Verification is pending on the commit containing these changes. The 320px check does not certify all viewport sizes, and forced-colors emulation does not replace a manual Windows High Contrast walkthrough.


## Request failure recovery — 28 December 2026

- Failed requests preserve the submitted text in the composer.
- A dedicated retry action resubmits the original text and restores the offline-only selection captured at submission time.
- Retry is hidden on a new submission and after success; the user can instead edit the preserved draft and submit a new request.
- Added a browser regression test that injects one temporary 503 response, retries, and verifies identical request text/mode and cleared busy state.
- Verification is pending for the final commit containing this workflow.


- Conversation navigation now distinguishes an empty history from a failed history request; failed loads expose an explicit retry action. Search with no matches explains how to recover by changing or clearing the query. A browser regression test covers the no-match state.


- Conversation switching now preserves non-empty composer text in a per-conversation local draft and restores the destination conversation's draft. Successful submission clears that conversation's saved draft; failed requests retain the draft for recovery. Browser coverage verifies switching in both directions.


## Browser regression integrity — 28 December 2026

- Moved the narrow-screen and failed-request recovery tests into the browser test class, before the unittest entry point, so CI discovery can actually execute them.
- The live calculator test now checks the HTTP status and exact JSON answer before checking rendered and persisted output. Failure diagnostics include the server response and browser errors.
- The temporary live server now shuts down before its temporary database directory is removed.
- These changes restore missing regression coverage and improve diagnosis; they do not establish the cause of the earlier calculator failure or certify the interface. Final CI and manual accessibility walkthroughs remain outstanding.


## Active conversation startup recovery — 28 December 2026

- The browser CI failure was isolated to the post-reload assertion: the calculator API returned 56 and the first rendering passed, but startup skipped loading the already-active conversation.
- Initial hydration now explicitly loads the active conversation and its saved draft without overwriting that draft with an empty composer.
- The Send button remains disabled during initial history hydration, avoiding submission against a partially loaded conversation.
- Added a browser regression for restoring both persisted history and an unsent draft. Existing live calculator persistence test remains unchanged.
- CI and manual accessibility verification remain required before Phase 2 can be marked complete.
