# Phase 1 baseline audit

Date: 2026-12-28

## Scope
Inspected repository root, README.md and beginning of agent.py on main. This is a repository baseline audit, not a complete security or runtime review.

## Observed structure
- agent.py: HTTP server, SQLite initialization, history search, Wikipedia research and imports for feature handlers.
- engine.py: core response and ranking entry points.
- knowledge.py, planner.py, web_search.py: separate feature modules.
- document_tools.py, document_diagnostics.py, text_tools.py, text_diff.py, text_replace.py, report_export.py: focused tools.
- update_api.py and updater.py: update functionality.
- index.html: browser interface.
- test_api.py, test_engine.py, test_history_search.py and feature-specific unit tests.
- .github/workflows: CI configuration directory.

## Findings
1. agent.py combines server, persistence, retrieval and orchestration concerns. Extract interfaces incrementally, preserving public behavior.
2. SQLite schema is initialized directly in db(). Introduce explicit schema versioning before changing tables.
3. Feature modules already exist; retain them rather than replacing the architecture wholesale.
4. Existing standard-library approach supports offline installation; new dependencies require explicit justification.
5. README documents Python 3.10+, so proposed 3.12+ upgrade must not be assumed.
6. Browser behavior needs actual interaction testing in addition to syntax checks.

## Phase 1 backlog
- [x] Save development roadmap.
- [x] Inspect root inventory and server entry point.
- [x] Run full unit suite and record baseline (GitHub Actions).
- [x] Add browser interaction smoke tests.
- [x] Define typed response and tool contracts.
- [x] Extract database initialization with migration tests.
- [x] Add configuration validation and structured errors (implementation and regression tests verified in CI).
- [x] Verify existing database migration and rollback behavior (regression tests verified in CI).
- [x] Document reproducible test and release commands.

## Validation
No local checkout or test execution was performed in this audit. Run:
```sh
python -m unittest discover -v
python -m compileall -q .
```
Browser tests require a real browser runtime and a temporary database.

## Follow-up implementation
- Integrated ordered registry dispatch for local handlers and explicit web/planner tools.
- Added offline-mode regression tests that mock all online handlers.
- Changed default conversation creation to atomic INSERT OR IGNORE, preventing duplicate legacy migration under concurrent startup.
- Added a four-thread SQLite initialization regression test.
- Existing HTTP API and tool handler signatures retained.

## Earlier validation
- Latest Python, browser syntax and browser interaction CI passed on commit a50884f.
- Mocked browser interaction tests passed; live backend/browser integration coverage is being added.
- The registry is a static internal registry, not a third-party plugin loader.

## Browser interaction baseline

- Added Chromium smoke tests for offline submission, message reuse, draft persistence, history search, settings and command guide.
- Tests use a static HTTP server and mocked API responses; they do not verify backend/browser integration.
- CI installs Playwright and Chromium separately from the standard-library Python workflow.
- Verified previous Python and browser syntax checks passed on commit 008a219.
- Browser interaction CI passed on commit a50884f.

Local browser test commands:
```sh
python -m pip install playwright
python -m playwright install chromium
python -m http.server 8765 --bind 127.0.0.1
# In another terminal:
python -m unittest -v test_browser
```

## Browser CI correction

The first browser interaction run exposed a strict locator error: the mock returned two conversation buttons. Updated the locator to wait for the first button and registered cleanup immediately after starting Playwright and Chromium, so a setup failure cannot leave a running event loop. Added coverage for creating a conversation and inserting a toolbar command. The corrected run passed on commit a50884f.

## Live backend integration

Added a Chromium test that starts the actual Python HTTP server with an isolated temporary SQLite database, submits an offline calculation, reloads the page and verifies that the response persists. Unlike the earlier smoke tests, this test does not mock the API. Verified in CI on commit 166f332.

## Server configuration validation

- The HTTP port is now validated before opening the database or starting the server.
- Valid ports are 0 through 65535; 0 requests an operating-system-selected port.
- Regression tests cover boundary values and invalid inputs. Verified in CI on commit 166f332.

## Atomic migration rollback

Schema initialization now acquires a write transaction when needed and uses a savepoint for nested caller transactions. Added regression tests for failed legacy imports, schema/version rollback and caller-controlled rollback. Verified in CI on commit 166f332.

## Structured HTTP errors

API validation and routing errors now include a stable `code` alongside the existing human-readable `error` field. Regression tests verify status codes and backward-compatible messages. Verified in CI on commit 166f332.

## Current verification and remaining Phase 1 work

Commit 166f332 passed all three GitHub Actions workflows: Python checks, Browser JavaScript syntax and Browser interactions. The latter includes mocked interface tests and a real HTTP server backed by an isolated temporary SQLite database.

Reproducible release verification commands are documented in README.md. The baseline checklist is complete, but Phase 1 remains open against the roadmap definition of completion: existing command compatibility, clean installation, and continued database usability need broader release-level verification. No complete security review has been performed.

## Centralized configuration and server lifecycle

- Added `config.py` with validated environment-backed settings for database path, loopback HTTP port, maximum request size, research timeout and log level.
- `agent.py` now loads settings once at startup, uses the configured database/request/research limits, and logs HTTP access locally.
- Server startup uses a context manager. Ctrl+C exits the serving loop, closes the socket and waits for active request threads (`daemon_threads=False`).
- Added `test_config.py` for defaults, environment overrides and invalid values.
- README documents supported settings and lifecycle behavior.
- These latest commits have not yet returned GitHub Actions results; do not treat this work as CI-verified until all workflows pass on the exact commit.


## Managed SQLite connections

- Added `storage.py` as the shared SQLite connection lifecycle boundary.
- Connections apply WAL and foreign-key settings and run versioned schema initialization.
- Context exit commits successful work, rolls back failed work and always closes the connection.
- `agent.py` now uses this boundary for request and research database access.
- Added `test_storage.py` for close, persistence and rollback behavior.
- CI status for the newest changes must be checked before calling this verified.


## API readiness and versioned routes

- Added database-backed `/api/health` and `/api/v1/health` readiness endpoints.
- Health responses disclose only service and database readiness; database failures return sanitized HTTP 503.
- Added `/api/v1/*` aliases while retaining existing `/api/*` routes.
- Added API tests for readiness, versioned conversation creation, requests and history retrieval.
- CI status must be checked on the latest commit before treating these tests as verified.


## Verified local database backups

- Added `backup.py` using SQLite's online backup API for consistent snapshots.
- Backup output is integrity-checked before an atomic destination replacement.
- Temporary artifacts and database connections are cleaned up on success and failure.
- Added tests for restore/readability, replacement, same-path rejection and missing paths.
- Backup remains explicit and local; no automatic scheduling or remote upload was introduced.

- Added `python backup.py backups/agent-backup.sqlite3` as an explicit local backup command using the validated configured database path.


## Safe database restore

- Added `restore.py` to restore a selected local backup to the configured database path.
- Restore validates SQLite integrity, required tables and schema version before replacement.
- Replacement is built in a temporary file in the destination directory and applied atomically.
- Existing database remains untouched when the source backup is invalid or incompatible.
- Restore refuses to proceed when destination WAL/SHM sidecars exist; application shutdown is required.
- Added `test_restore.py` for successful recovery, invalid backup preservation, future schema rejection, sidecar refusal and path validation.


## HTTP request validation extraction

- Added `http_validation.py` as a focused parser for bounded JSON request objects.
- Enforces Content-Length syntax and configured size limits before reading request data.
- Rejects Transfer-Encoding, incomplete bodies, invalid UTF-8/JSON and non-object payloads with stable error codes.
- Integrated the parser into the existing handler without changing public routes or response shape.
- Added isolated unit tests for accepted and rejected request forms.


## Bounded HTTP concurrency

- Added `bounded_server.py`, a ThreadingHTTPServer subclass with a bounded semaphore.
- Configurable maximum simultaneous handlers: 1–64, default 8.
- Excess connections receive a bounded HTTP 503 `server_busy` response and are closed.
- Server shutdown waits for active request threads.
- Integrated the bounded server into production startup and API test setup.
- Added tests for overload rejection, handler release and invalid limits.


## API routing extraction

- Added `api_routes.py` with a pure versioned-path normalization function.
- GET and POST handlers now share the same route normalization helper.
- Existing unversioned routes remain unchanged; `/api/v1/*` aliases map to existing implementations.
- Added unit tests for versioned, unversioned, unrelated and nested paths.


## Capability discovery manifest

- Added `capabilities.py` as an explicit, dependency-free list of currently implemented capability areas.
- Added `GET /api/capabilities` and its versioned alias through the existing route normalizer.
- Manifest entries expose stable IDs, categories, descriptions, offline/online mode and network requirements.
- Added API regression coverage for response shape, unique IDs and network metadata consistency.
- The manifest is documentation/discovery metadata, not a plugin loader or claim of pretrained generative reasoning.


## Validated tool execution contracts

- Strengthened `contracts.py` with strict tool ID, handler and network-policy validation.
- Registry stores a copy of each registration to prevent caller-side mutation of offline/network policy.
- Added bounded nonempty request validation and explicit unknown-tool errors.
- Offline policy is checked before a network handler can run.
- Structured tool results are validated for answer, sources, mode and source field types.
- Expanded `test_contracts.py` to cover malformed registrations, policy mutation, offline enforcement, request limits, unknown tools and invalid handler results.
- Registry remains an explicit internal execution primitive; capability discovery metadata is not automatically executable.


## Registry-backed tool execution

- Replaced direct sequential handler calls in `answer()` with the validated `ToolRegistry`.
- Registered the existing local handlers in their established precedence order: export, document tools, diagnostics, diff, replace, text tools, calculator/help, and local knowledge.
- Registered explicit web search, research planning and Wikipedia research as network tools.
- Kept the existing command syntax and offline response behavior; registry policy is checked before any network handler invocation.
- Normalized external source records at the orchestration boundary to the typed `title` / `url` / `text` contract.
- Added regression tests for registry wiring, forced command dispatch and offline local execution.
- GitHub Actions validation is pending for this integration commit; do not treat it as verified until all workflows pass.


## Runtime tool discovery endpoint

- Added a read-only registry metadata method that returns tool IDs and network policy without exposing handler callables.
- Added `GET /api/tools` and `GET /api/v1/tools` backed by the actual runtime dispatcher registry.
- Added API tests for response shape, offline/online policy and handler non-disclosure.
- Documented the distinction between descriptive capability areas and registered executable tools.
- CI status is pending for this addition.

## Runtime registry hardening — 2026-12-28

- Tightened response validation so each registered handler must return exactly `answer`, `sources` and `mode`; unexpected top-level fields are rejected instead of silently passing through.
- Added a regression case for unexpected response fields.
- Expanded API discovery coverage to assert the complete registered tool order and the exact three online tools. The endpoint continues to omit callable handlers.
- The registry remains a static internal allow-list; the capability manifest is descriptive and is not treated as an executable plugin inventory.
- Validation status for this batch is pending GitHub Actions.
