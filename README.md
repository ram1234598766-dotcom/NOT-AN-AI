# NOT-AN-AI 12
A local, model-free research workspace. Python 3.10+. Core features use the standard library; optional Chrome research requires Playwright and installed Google Chrome.
## Run
```sh
python agent.py
python -m unittest -v
```
Open http://127.0.0.1:8080. Use python3 if needed.
## Features
- Local bounded arithmetic and help; no eval() or pretrained model.
- Wikipedia research with ranked passages, citations and 24-hour SQLite cache.
- Multiple local conversations, automatically titled from their first question.
- V11 messages are copied into the default conversation on first migration; original table retained. Back up agent.db before upgrading. Older repository history.sqlite3 is not automatically migrated.
- Responsive sidebar, dark/light mode, keyboard submission, source links and restored conversation history.
- Only localhost binding. Unanswered ordinary questions automatically try visible Chrome/Google when available, then Wikipedia; local answers and explicit offline mode stay local.

## Automatic Chrome research

Unanswered ordinary questions try Google in visible Chrome automatically, without a command. Install the optional dependency:

```sh
python -m pip install playwright
```

Install Google Chrome separately. The adapter uses the installed Chrome channel; Chromium alone is not sufficient. If Chrome is missing, blocked, or yields no sources, the agent tries Wikipedia. Search snippets are unverified excerpts, not generated answers. The question is sent to external providers; use `/offline` to prevent network research. Third-party page visits are disabled by default. Browser launch and search may delay responses; headless environments may need to use the fallback.

## GitHub updates
The UI checks the configured GitHub main branch on startup and offers an Updates dialog. Review the candidate SHA and diff summary before explicitly approving. The updater requires a clean checkout, exact candidate SHA, expected origin, fast-forward history and Python syntax checks. It does not execute the full test suite before applying. Restart the server after applying. A ZIP download without Git metadata cannot use the updater; clone the repository instead. Manual commands:
```sh
python updater.py --help
```
## Limitations
Research uses optional Chrome search with Wikipedia fallback; no original generative reasoning or autonomous self-improvement. Search depends on internet availability and retrieved passages can be inaccurate or incomplete. Delete endpoint exists but no delete button is exposed yet. The updater performs syntax checks, not a full test suite. GitHub Actions runs unit tests and compilation on pushes and pull requests; check the Actions tab for actual results.


## Offline text tools
Use `/summarize`, `/keywords`, or `/outline` followed by pasted text (up to 20,000 characters). These explicit commands never call Wikipedia. Summaries select up to three original sentences using word-frequency scoring; outlines list opening words rather than inventing headings. Text is still stored in local conversation history. The tools do not upload files or use OCR.

## Local conversation search
Search saved user and assistant messages from the sidebar. Matching is a case-insensitive literal substring for ordinary ASCII text, capped at 30 recent messages. Search runs against the local SQLite database and does not call Wikipedia.

## Release verification

Run from the repository root before publishing:

```sh
python -m compileall -q .
python -m unittest discover -v
```

For browser integration checks, install Playwright and Chromium, start the static server for the mocked UI tests, and run the browser suite in another terminal:

```sh
python -m pip install playwright
python -m playwright install chromium
python -m http.server 8765 --bind 127.0.0.1
# Separate terminal:
python -m unittest -v test_browser
```

The live-backend browser test starts its own Python server with a temporary SQLite database. Confirm all GitHub Actions checks pass on the exact release commit, and back up existing local data before upgrading. These checks do not replace manual review.


## HTTP request validation

The local API accepts JSON object bodies up to 100,000 bytes. It rejects unsupported transfer encoding, malformed content lengths, incomplete bodies, invalid JSON and oversized payloads before dispatching an operation. Clients receive a stable machine-readable `code` alongside the human-readable `error`; oversized requests use HTTP 413. Unexpected request failures are logged server-side and return a sanitized HTTP 500 response without exposing internal exception details. The server remains bound to loopback by default.

## Application configuration

Settings are read from environment variables at startup and validated before the database or HTTP server is opened:

| Variable | Default | Accepted values |
| --- | --- | --- |
| `NOT_AN_AI_DB` | `agent.db` beside `agent.py` | Filesystem path |
| `NOT_AN_AI_PORT` | `8080` | Integer 0–65535; 0 selects an available port |
| `NOT_AN_AI_MAX_REQUEST_BYTES` | `100000` | Integer 1–1000000 |
| `NOT_AN_AI_RESEARCH_TIMEOUT` | `10` | Integer 1–60 seconds |
| `NOT_AN_AI_LOG_LEVEL` | `INFO` | DEBUG, INFO, WARNING, ERROR or CRITICAL |

The server remains loopback-only. HTTP access and unexpected failures are logged locally as structured JSON records. Ctrl+C closes the listening socket and waits for active request threads before process exit. Configuration is loaded once per process; restart after changing environment variables.


## SQLite connection lifecycle

SQLite access is managed by `storage.open_database`. Connections are initialized consistently with WAL and foreign-key enforcement, committed on successful context exit, rolled back on exceptions, and always closed. This prevents request and research paths from retaining idle database connections. The schema migration layer remains responsible for atomic versioned initialization.


## Health and API versioning

The readiness endpoint is available at `GET /api/health` and `GET /api/v1/health`. It performs a lightweight local SQLite query and returns only service/database readiness state; it does not disclose filesystem paths, environment values or database contents. A database failure returns HTTP 503 with a stable error code.

Existing `/api/*` routes remain supported. The equivalent `/api/v1/*` route prefix is also accepted for current API operations, allowing clients to adopt a versioned URL without breaking older clients. Unsupported API versions remain not found.


## Verified SQLite backups

The `backup.backup_database(source_path, destination_path)` helper uses SQLite's online backup API to create a consistent snapshot, including when the source database is active. It checks the copied database with `PRAGMA integrity_check`, writes to a temporary file in the destination directory, and atomically replaces the destination only after verification. It refuses identical source/destination paths and reports missing source or destination directories. Backups are opt-in and are not uploaded or scheduled automatically.

Example from Python:

```python
from backup import backup_database

backup_database("agent.db", "backups/agent-backup.sqlite3")
```


The command-line equivalent uses the configured database path:

```sh
python backup.py backups/agent-backup.sqlite3
```

Create the destination directory first. The command prints the verified backup path and exits with an error if the source or destination cannot be safely processed.


## Restore a local database backup

**Stop the application before restoring.** Restore refuses to proceed if the destination has SQLite WAL/SHM sidecar files, which can indicate an open or incompletely closed database.

```sh
python restore.py backups/agent-backup.sqlite3
```

The restore utility checks SQLite integrity, required application tables, and schema compatibility. It builds a temporary replacement in the destination directory and only replaces the configured database after the restored copy passes validation. Invalid backups leave the existing database untouched. The operation is local and does not upload database contents.


## Restore a local database backup

**Stop the application before restoring.** Restore refuses to proceed if the destination has SQLite WAL/SHM sidecar files, which can indicate an open or incompletely closed database.

```sh
python restore.py backups/agent-backup.sqlite3
```

The restore utility checks SQLite integrity, required application tables, and schema compatibility. It builds a temporary replacement in the destination directory and only replaces the configured database after the restored copy passes validation. Invalid backups leave the existing database untouched. The operation is local and does not upload database contents.


## HTTP request validation

Incoming POST bodies are parsed by `http_validation.py`. The parser rejects unsupported transfer encodings, missing or malformed content lengths, empty/incomplete bodies, oversized requests, invalid JSON, and non-object JSON values. The configured byte limit is checked before reading the body. Errors preserve stable API error codes and HTTP statuses.


## Bounded HTTP concurrency

The local server limits simultaneous request handlers to protect memory and SQLite under bursts. The default is 8 concurrent requests; configure `NOT_AN_AI_MAX_CONCURRENT_REQUESTS` to an integer from 1 to 64. Excess connections receive HTTP 503 with the stable `server_busy` error code and can retry. Shutdown waits for active handlers.


## API routing structure

Versioned API aliases are normalized by the small `api_routes.py` module before existing handlers run. This keeps legacy `/api/*` routes and `/api/v1/*` aliases consistent while routing logic is separated incrementally. Route normalization has isolated unit tests.


## Capability discovery API

`GET /api/capabilities` returns a stable JSON manifest describing the assistant's implemented local and online capability areas. Each entry includes an ID, display name, category, concise description, execution mode and network requirement. The endpoint is descriptive discovery metadata; it does not dynamically load plugins, grant permissions, or imply generative-model capabilities. It is also available at `/api/v1/capabilities` through the versioned route alias.


## Tool execution contracts

The internal `ToolRegistry` is an explicit allow-list, not an automatic plugin loader. Registration validates tool IDs, callable handlers and exact boolean network policy, and copies the policy mapping so later caller changes cannot weaken it. Execution validates nonempty bounded text input, enforces offline mode before invoking network tools, and validates structured results (`answer`, `sources`, `mode`). Unknown tool IDs and malformed inputs/results fail explicitly. The registry is wired into the assistant's ordered command dispatcher. Existing local document, text, calculator/help and knowledge handlers run through the validated registry; explicit `/web`, `/plan` and `/research` commands use separately registered network tools. `/offline` is passed into registry execution so network handlers are rejected before invocation. Tool results are normalized to the documented source shape at this boundary. The capability manifest remains descriptive metadata and is not automatically executable.


## Runtime tool discovery API

`GET /api/tools` (also `/api/v1/tools`) returns the statically registered runtime tool IDs and their offline/online network requirement. The endpoint exposes no handler objects, code, credentials or dynamic invocation surface. It complements `/api/capabilities`: the latter describes user-facing capability areas, while this endpoint reports the actual dispatcher registry.

## Runtime tool registry

The assistant dispatches through a static, explicit allow-list in `agent.py`. The registry validates tool names, request sizes, network policy and response shape before returning results. Online tools are blocked when a request uses `/offline`; explicit `/web`, `/research` and `/plan` commands select their corresponding registered handlers. This is internal routing, not arbitrary plugin loading or autonomous code execution.

- `GET /api/tools` (also `GET /api/v1/tools`) reports registered tool names and whether network access is required.
- Handler functions are never exposed in the discovery response.
- Tool results must contain exactly `answer`, `sources` and `mode`; source objects accept only `title`, `url` and `text` string fields.
- `GET /api/capabilities` is a separate descriptive feature manifest; it is not a promise that every listed item is a separately registered runtime tool.

## UI/UX audit

The responsive research workspace uses a calm technical-research visual system with dark/light tokens, a prioritized composer, active conversation styling, a scrollable tool strip, mobile navigation, visible keyboard focus, skip navigation and reduced-motion support. The design rationale, ranked friction points, component state matrix, WCAG 2.2 checklist and follow-up implementation plan are documented in [docs/ux-audit.md](docs/ux-audit.md). The checklist distinguishes source-level affordances from checks that still require rendered contrast, keyboard and screen-reader verification.

## Keyboard command palette

Press **Ctrl+K** (or **⌘K** on macOS) anywhere in the workspace to open the searchable Quick actions palette. Search for a command or workspace tool, select it to place its command prefix in the composer, and continue editing before sending. Escape closes the palette. This is a local UI interaction and does not submit a request by itself.

## Connection visibility

The header distinguishes **Local service** readiness (checked through the local SQLite-backed /api/health endpoint) from the browser's **Network** flag. The browser flag is only the browser's online/offline hint; it does not prove that a public website is reachable. Successful local API requests also restore the local-service indicator. This status display does not send conversation content.

## Mobile conversation navigation

On narrow screens, the conversation list opens as a slide-in drawer with a dimmed backdrop. Opening it moves focus to history search and keeps keyboard Tab navigation within the drawer; Escape, the backdrop, or choosing a conversation closes it. Focus returns to the menu toggle on Escape/backdrop dismissal. The page is prevented from scrolling behind the open drawer, and the drawer closes when the viewport returns to desktop width.


### Research evidence cards

Research replies group validated HTTP(S) references in a collapsible Sources panel. Each entry shows its title, host, and a short excerpt when supplied by the research provider. Users can filter the list by title or hostname and sort by original order, title, or website. Links open in a separate tab with `noopener noreferrer`; malformed URLs and unsupported schemes are omitted. The UI displays provider-supplied excerpts as evidence context, not as independently verified claims.


### Research provenance and citation trails

Research results expose descriptive coverage and provenance hints, including the query terms found in excerpts, distinct result domains, excerpt origins, and cautious domain/material-type labels. These are inspection aids, not quality scores or proof of source authority. The interface also identifies explicit HTTPS URLs and DOI identifiers visible in excerpts, explains whether a returned result matched by canonical URL or visible identifier, and shows a bounded set of matching-result details. At most eight visible references are shown per excerpt; the full detected count and omitted count remain available in source metadata and saved-source provenance. Multiple matching results are a retrieval-visibility count, not independent corroboration. None of these heuristics verifies bibliographic validity, claim support, peer review, primary-source status, or accuracy; inspect the linked material before relying on it.


## Saved research sources

Use **Save source** on a research result to keep its title, validated HTTP(S) URL, and excerpt in the local SQLite database. Open **Saved sources** in the workspace toolbar to revisit or remove saved entries. Duplicate URLs update the existing entry; the library is local to this installation and is not synchronized to a cloud service.


### Saved-source reading mode

The Saved sources library includes instant local search across saved titles, website URLs/hostnames, excerpts and personal notes, plus a focused reader for stored excerpts. Each saved item can hold up to 12 searchable tags (32 characters each), a private local note (up to 4,000 characters), and a read/unread state. Tags are normalized and stored in SQLite; saved-library search includes them. The reader links to the original HTTP(S) page for full content; it does not scrape pages, bypass site access controls, or claim that a provider excerpt is a complete document. Previous/Next controls and Left/Right shortcuts navigate the currently visible sorted/filtered sources, with an announced source position and disabled boundary controls. Notes and reading progress are stored in the local SQLite database. The library also provides tag and collection dropdown filters that compose with text search, plus sorting by newest, oldest, title, or recently read. A live result count and Clear filters action make empty matches recoverable; hiding a row clears its selection so bulk actions cannot unexpectedly include it when filters change. Select-visible controls and atomic bulk read/unread actions for up to 100 selected sources apply only to visible rows. Each source row displays its collection memberships; membership names are loaded with one grouped query rather than per-source requests.


## Research collections

Use **Collections** beside Saved sources to group saved research into named local collections. Create a collection with an optional description, add saved sources, remove individual memberships, or delete a collection. Collection membership and metadata are stored in SQLite; deleting a collection or saved source removes its memberships through foreign-key cascades. Export a collection as Markdown from the browser. The export includes the collection description and each saved source's title, URL, and available note or excerpt. Export is generated locally in the browser and is not uploaded.


## Collection search

Inside a research collection, use **Search this collection** to filter its loaded sources instantly by title, URL, personal note, excerpt, or saved tags. The visible-match count updates as you type. Filtering is performed in the browser against the collection already loaded from the local SQLite-backed API; it does not issue additional requests or change collection membership.


## Bulk tag management

Open a collection, select its source cards, enter a tag, and choose **Add tag** or **Remove tag** to apply it to the selected sources together. The operation is scoped to membership in the open collection, supports up to 100 selected sources per request, and is validated and committed atomically in local SQLite. Each source retains the existing limit of 12 tags (32 characters per tag); invalid selections or additions that would exceed the limit are rejected without partial updates.


### Collection PDF download

Collection detail also offers a direct **Download collection PDF** action. The local Python service builds a paginated PDF from the collection's saved title, description, source URLs, tags, notes and excerpts; the browser downloads the resulting `application/pdf` attachment. The generator uses only Python's standard library and built-in Helvetica fonts, so no external service or package is required. Text is selectable. Characters outside the PDF's WinAnsi font encoding are replaced with `?`; use the Markdown export when preserving full Unicode text is essential. Exports are capped at 200 sources per collection.

## Saved research library

The saved-source dialog supports local text search, tag and collection filters, reading-status filtering (All / Read / Unread), and sorting by saved date, title, or recent reading activity. Filters compose; Clear filters resets them together. Bulk read/unread actions apply only to selected visible rows, and rows hidden by a filter are automatically deselected.
The reader protects unsaved notes and tag edits: Previous/Next navigation is temporarily disabled while edits are pending, and becomes available again after a successful local save.
The reader also prevents accidental closure while edits are pending: its close control is disabled and Escape is intercepted until the user saves their changes.

The reader's reading-progress action also saves any pending note and tag edits in the same update, so changing read/unread status cannot silently discard those edits. Reader navigation resolves source IDs consistently even when API responses serialize identifiers as strings.


## Small-screen and high-contrast accessibility

The workspace includes a compact 320–420 CSS-pixel layout: the composer stacks its controls, dialogs fit within the viewport, and source filters wrap rather than forcing page-level horizontal scrolling. Horizontal scrolling remains intentionally scoped to the research toolbar. Windows forced-colors mode receives explicit system-color focus outlines and control boundaries. The browser suite includes a 320px reflow check and a forced-colors keyboard-focus check; these automated checks do not replace manual screen-reader or contrast testing.


## Request recovery

When a request fails, the workspace preserves the original draft and exposes a **Retry last request** action. Retrying restores the original offline-only choice as well as the text, so the retry does not silently change the request's privacy/network mode. A successful retry clears the recovery action. Users can also edit the preserved draft and submit it as a new request.


Conversation history now shows a helpful empty state when there are no conversations, a retry action if the local history request fails, and a more descriptive no-match message for history search. These states are rendered locally and do not alter stored conversations.


## Conversation draft protection

Composer text is saved locally to the current conversation when switching conversations, then that conversation's saved draft is restored when returning. A successful request clears that conversation's saved draft; a failed request keeps the text available for retry or editing. Drafts remain in this browser's local storage and are not synchronized.

### Citation reference context

When a research excerpt visibly contains an HTTPS URL or DOI, the citation trail also shows a short, bounded sentence context copied from that same excerpt. Long sentences are clipped to a maximum of 280 characters while keeping the citation visible. This helps readers understand how the excerpt presents the reference; it does not verify the cited work, establish that it supports the surrounding claim, or show that the source author consulted it. Context is not fetched from the linked destination. When a current search result matches, the trail also labels whether the match came from the canonical URL or a visible identifier such as a DOI in the result metadata or excerpt; this is a mechanical match explanation, not a relevance or support assessment.
Citation cards may report how many distinct current search-result URLs visibly contain a cited URL or complete DOI, plus up to five domains. Duplicate URLs are counted once. These are retrieval matches, not independent corroboration or proof of claim support.
