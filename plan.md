# **NOT-AN-AI — Comprehensive development plan**

## Implementation status — 30 December 2026

This plan is actively being executed against the existing repository. Status below reflects committed work, not aspirational capabilities.

| Phase | Status | Current evidence / gate |
| --- | --- | --- |
| 1. Foundation and reliability | **Complete — 28 December 2026** | Python checks, browser JavaScript syntax, and browser interaction workflows all passed on the same commit (`273d0aa6f9919db4c3c6529a666158da4d418d6e`). The complete automated CI gate is green. |
| 2. Professional interface | **In progress — formal phase started 28 December 2026** | Existing responsive research workspace, source library, collections, exports, composable filters, reader navigation, keyboard interactions and unsaved-edit protection form the baseline. Phase 2 now focuses on completing the accessibility and responsive acceptance audit, then improving conversation workflows and interface state consistency. |
| 3–10 | **Not started as formal phases** | Existing features may overlap with later goals; they do not count as phase completion until their acceptance criteria and benchmarks are implemented. |

### Phase 1 completion checklist

- [x] Preserve the existing Python and SQLite architecture; avoid a destructive rewrite.
- [x] Add validated startup configuration and bounded request handling.
- [x] Add stable machine-readable API error codes with sanitized failure responses.
- [x] Make schema initialization and migrations transactional, with rollback tests.
- [x] Add a static tool registry and enforce tool execution contracts.
- [x] Add local health reporting and browser-to-backend persistence coverage.
- [x] Document clean-install, unit-test, browser-test and release-verification commands.
- [x] Obtain green Python, browser syntax and browser interaction CI checks on the same final Phase 1 commit (`273d0aa6f9919db4c3c6529a666158da4d418d6e`).
- [x] Re-run the full automated test gates after the reader-navigation regression fix; all three CI workflows completed successfully on that commit.

**Phase 1 exit result:** complete. Phase 2 is formally active. Continue preserving model-free operation, local-first storage, loopback-only defaults, explicit approval for external actions, and Python 3.10+ compatibility.

---

## **1. Project vision**

Build **NOT-AN-AI** into a powerful, privacy-conscious, model-free personal computing assistant that combines rule-based reasoning, classical machine learning, information retrieval, deterministic programming, and intelligent workflow orchestration.

The goal is not simply to create another chatbot. It is to build a complete assistant capable of:

- Natural-language interaction
- Internet research and source verification
- Document analysis and knowledge management
- Mathematical and logical problem-solving
- Task planning and execution
- Programming assistance
- Persistent memory
- Local automation
- Extensible tools and plugins
- Continuous improvement with user approval

### **Core design principles**

- **No pretrained generative AI model**
- Local-first processing
- Transparent decision-making
- Modular architecture
- User-controlled permissions
- Deterministic execution where possible
- Classical ML only where genuinely beneficial
- Offline functionality
- Extensible without rebuilding the core
- Explicit safety and resource limits

A system without generative models cannot fully reproduce ChatGPT or Claude's open-ended language generation, but it can become exceptionally capable in retrieval, computation, research, automation, and structured reasoning.

# **2. Target system architecture**

Proposed modular architecture. The existing Python agent and browser interface form the starting point.

## **Recommended technology stack**

| Layer                    | Technology                                                    |
| ------------------------ | ------------------------------------------------------------- |
| Core agent               | Python 3.12+                                                  |
| Backend                  | FastAPI or existing Python server, evaluated during migration |
| Frontend                 | TypeScript + React or progressive vanilla JavaScript          |
| Desktop                  | Tauri                                                         |
| Database                 | SQLite                                                        |
| Full-text retrieval      | SQLite FTS5                                                   |
| Classical ML             | scikit-learn                                                  |
| Numerical computation    | NumPy, SciPy                                                  |
| Document parsing         | PyMuPDF, python-docx, standard-library parsers                |
| Browser automation       | Playwright, with permission controls                          |
| Testing                  | pytest, Playwright                                            |
| CI/CD                    | GitHub Actions                                                |
| Packaging                | Docker and local desktop installers                           |
| Optional synchronization | Cloudflare Workers and D1                                     |

Cloud synchronization should remain optional so the local-first privacy model is not weakened.

# **3. Development roadmap**

01

**Foundation and reliability**

Repository audit, testing, architecture

02

**Professional interface**

Responsive UI, accessibility, desktop shell

03

**Language understanding**

Intent classification, entity extraction, rules

04

**Research engine**

Search, crawling, ranking, citations

05

**Knowledge and memory**

Documents, indexing, persistent memory

06

**Reasoning engine**

Logic, planning, mathematics, verification

07

**Tools and automation**

Plugins, permissions, task workflows

08

**Advanced classical ML**

Ranking, classification, clustering

09

**Desktop and synchronization**

Packaging, optional encrypted backup

10

**Quality and optimization**

Benchmarks, security, performance

# **4. Phase 1 — Rebuild the foundation**

## **Objectives**

Prevent regressions and make future upgrades maintainable.

### **Repository restructuring**

```plaintext
NOT-AN-AI/
├── agent/
│   ├── core/
│   │   ├── orchestrator.py
│   │   ├── router.py
│   │   ├── context.py
│   │   └── response.py
│   ├── reasoning/
│   ├── research/
│   ├── memory/
│   ├── documents/
│   ├── tools/
│   ├── security/
│   └── plugins/
├── server/
│   ├── routes/
│   └── schemas/
├── frontend/
│   ├── components/
│   ├── features/
│   └── styles/
├── tests/
├── benchmarks/
├── docs/
├── migrations/
└── .github/workflows/
```

This would be an incremental migration rather than a single destructive rewrite of the existing repository.

### **Engineering upgrades**

- Centralized configuration
- Typed interfaces and validated request schemas
- Consistent error handling
- Database migrations
- Dependency pinning
- Structured logging
- Graceful shutdown
- Background task cancellation
- API versioning
- Automated formatting and linting
- Browser syntax and interaction tests

### **Definition of completion**

- Every existing command continues working.
- New modules have automated tests.
- No browser-blocking syntax errors.
- Clean installation from repository instructions.
- Existing conversation databases remain usable.

# **5. Phase 2 — High-quality UI and GUI**

The current single-page interface should evolve into a complete workspace.

## **Main interface concept**

**NOT-AN-AI**

Local intelligence workspace

Chats

Research

Knowledge

Tasks

Tools

## **What can I help you work on?**

Local processing · Model-free

Research

Analyze document

Calculate

Create a plan

Ask a question or choose a tool...

Conceptual interface mockup, not the current deployed design.

## Phase 2 execution log — 28 December 2026

- [x] Establish the Phase 1 exit gate with all three CI workflows green on one commit.
- [x] Add compact-screen layout rules for 320–420 CSS-pixel viewports.
- [x] Add Windows forced-colors focus and boundary styling.
- [x] Add browser regression checks for 320px page-level overflow and forced-colors keyboard focus.
- [x] Verify the narrow-screen, forced-colors, request-retry and core browser workflows on commit `afa864b6f19bbf6e5f8d88606428519761205f9a` (all three CI workflows passed).
- [x] Verify conversation-history empty/error-state improvements on commit `452b1833901c39d3d45f3e9ff8dd683437f02e07` (all three CI workflows passed).
- [x] Verify automated regression coverage for the latest Phase 2 reliability updates on commit `a36fb6046a3a395bcf781e3f443e748bee13b616` (Python, browser syntax and Chromium workflows passed).
- [x] Verify forced-colors retry-button keyboard traversal and `:focus-visible` behavior on commit `ede5b5441bd2dd6e4a0cc7430f0cb2ebec5e9c59`; Python, browser JavaScript syntax and Chromium browser interactions all passed.
- [x] Verify skip-link keyboard navigation, visible conversation focus and retry request payload on commit `5d6aae54745ea2a399a9b5cda4332d339416e9fb`; all three CI workflows passed.
- [x] Correct the retry focus regression to use keyboard navigation rather than programmatic focus; the corrected automated test passed the full CI gate.
- [ ] Complete the formal Phase 2 acceptance audit before opening Phase 3.
- [x] Verify keyboard focus and viewport containment for the composer and first form button at 320 × 720 CSS pixels on commit `3d49c003877528dfb017dd530f97cc2bdcbbbda0`; Python, JavaScript syntax and Chromium interactions passed. This does not establish 200% zoom or manual accessibility acceptance.
- [x] Verify keyboard-visible focus and viewport containment for the offline-only checkbox at 320 × 720 CSS pixels on commit `f0cf28bed2e896f16b7414db97f19c69bdd3bb9a`; all three CI workflows passed.
- [x] Verify Space toggles the offline-only checkbox on and off at 320 × 720 CSS pixels on commit `a14525147811fdc22f2669f78438a876639a1bc4`; all three CI workflows passed. This is automated keyboard coverage, not manual acceptance.
- [x] Verify Shift+Enter inserts a newline in the narrow-screen composer on commit `ed5e22d070377fa962e24a74d5cee8a45ac3210c`; all three CI workflows passed.
- [x] Add and verify a Chromium reflow regression with long conversation content at a 640 CSS-pixel viewport (200%-equivalent desktop width) on commit `8ab52dbe18ce57a02ecf23577e6c4627e6f60b52`; JavaScript syntax, Python 3.10, Python 3.12 and Chromium workflows passed. This is an automated viewport approximation, not a manual browser-zoom audit.
- [x] Verify the documentation follow-up for the reflow regression on commit `6ef7377a2369702ceed68a532a9990b5ebd87298`; Python 3.10, Python 3.12, browser JavaScript syntax and Chromium interaction workflows all passed (runs `52758733944`, `52758733932` and `52758733941`).
- [ ] Complete manual keyboard-only, screen-reader, contrast, zoom and local-service recovery walkthroughs.


- [x] Verify muted-text and keyboard-focus token contrast thresholds in both light and dark themes with Chromium-computed colours on commit `1b40b204009bfa92bc811a66f848f5017863a06b`; muted text is checked at 4.5:1 against panel and page backgrounds, and focus tokens at 3:1. Browser JavaScript syntax run `52773198667`, Python 3.10/3.12 run `52773198965`, and Chromium browser interactions run `52773198757` all passed. This is automated token-level coverage, not a manual rendered-state audit.

## **UI features**

### **Conversation workspace**

- Streaming progress for multi-step operations
- Markdown rendering with sanitization
- Syntax-highlighted code blocks
- Tables and mathematical notation
- Collapsible sources
- Response copy and export
- Message editing and resubmission
- Conversation folders and pinning
- Search within conversation
- Draft recovery
- Offline/online mode indicator
- Stop-task button

### **Research workspace**

- Source cards
- Search-query editor
- Evidence table
- Conflicting-source warnings
- Research timeline
- Source comparison
- Export to Markdown, PDF and HTML

### **Knowledge workspace**

- Document library
- Tags and folders
- Duplicate detection
- Full-text search
- Document metadata
- Related-document suggestions
- Storage usage dashboard

### Phase 2 manual acceptance protocol

Run against a clean local installation and record browser, viewport, date and pass/fail evidence.

| Audit | Procedure | Acceptance |
| --- | --- | --- |
| Keyboard | Tab through sidebar, composer, dialogs and recovery controls; use Escape to dismiss dialogs | Focus remains visible, follows a logical order and is not trapped |
| Screen reader | Navigate landmarks, conversation messages and status updates with a screen reader | Controls have meaningful names and request status is announced without duplicate chatter |
| Zoom | Test 200% zoom and a 320 CSS-pixel viewport | No page-level horizontal scrolling or clipped essential controls |
| Contrast | Check normal text, muted labels and focus indicators in both themes | Meet WCAG 2.2 AA contrast targets; record measured ratios |
| Service recovery | Stop the local service, submit a request, restart and retry | Draft survives, error is understandable and retry restores operation |

Automated CI is not a substitute for these manual checks. Do not mark Phase 2 complete until results are recorded.

#### Manual audit evidence record

Record each audit independently using the following fields. Do not infer a manual pass from an automated browser test.

- Commit and date:
- Browser, operating system and assistive technology version:
- Viewport, zoom and theme (where applicable):
- Procedure executed:
- Observed result and pass/fail:
- Reproduction steps and issue reference for any failure:
- Auditor:

**Current manual audit status:** not performed. Keyboard-only, screen-reader, zoom, contrast and service recovery results remain outstanding.

#### Manual execution checklist (not yet run)

Use a single recorded repository revision for each audit session. Repeat affected scenarios after any fix and record the new revision.

| Audit | Execution steps | Pass evidence |
|---|---|---|
| Keyboard only | Start with no pointer use; Tab through navigation, composer, settings and recovery controls. Open the mobile drawer, wrap focus in both directions, dismiss with Escape, and verify focus returns to its trigger. Submit and retry a failed request. | Visible focus throughout; logical order; no keyboard trap; actions and recovery reachable. |
| Screen reader | With a recorded screen reader and browser, navigate landmarks, inspect control names and states, send a message, and trigger an error and retry. | Landmarks and controls identifiable; status and errors announced understandably without disruptive repetition. |
| Zoom and reflow | Test 200% browser zoom and a separate 320 CSS-pixel viewport; repeat with long messages and the mobile drawer open. | Essential controls remain visible and operable; no unintended page-level horizontal scrolling. |
| Contrast | Measure rendered text, muted labels, disabled states and keyboard focus indicators in both themes; record tool and ratios. | Ratios meet applicable WCAG 2.2 AA criteria; record any exceptions for review. |
| Local service recovery | Stop the local service, attempt a request, restart it, and retry using keyboard only. | Failure is understandable, retry is reachable, and recovery does not duplicate submitted content. |

Record failures as failures rather than blocking the entire record; attach reproduction steps and verify fixes independently.

#### Acceptance decision rules

- Record each of the five audits as `PASS`, `FAIL`, or `NOT RUN`; missing evidence is `NOT RUN`, not a pass.
- For keyboard testing, record the starting focus and every unexpected focus jump, including after closing the mobile drawer or retrying a request.
- For screen-reader testing, record the exact browser/screen-reader pair and observed announcement sequence for loading, success, failure, and retry. Automated ARIA assertions do not establish announcement quality.
- For reflow, record the actual browser zoom and viewport dimensions separately. Check that essential controls and long content remain usable without two-dimensional page scrolling.
- For contrast, record foreground/background pairs and measured ratios. Use at least 4.5:1 for normal text, 3:1 for large text, and 3:1 for visual information needed to identify active controls and focus indicators against adjacent colors. Inactive controls are exempt from the WCAG contrast minimum, but should still be reviewed for clarity.
- For service recovery, record the original draft, observed error, retry action, and final message count. Verify that the retry does not duplicate the user's message.
- Phase 2 may close only when every required audit has a recorded pass on a documented revision, or an explicitly approved exception with rationale and follow-up. Otherwise Phase 3 remains blocked.


Automated reduced-motion coverage is tracked separately: commit `c98d5a336bb985c714a170faa6f4fe27084b1159` adds a Chromium check for immediate conversation scrolling and disabled transitions under `prefers-reduced-motion: reduce`. This is regression coverage, not manual accessibility acceptance. All three GitHub Actions workflows passed on `c98d5a336bb985c714a170faa6f4fe27084b1159` and documentation follow-up `f0515b64a83519cc8fe142c014a6b7e9e01cf6a5`.

Automated live-region coverage: commit `fc123a3736fe4439260a451676e7953c09a6ba55` initializes the polite conversation region as not busy. Commit `22adccdefc7f8f2794537a9fb2008bbbe03d4608` verifies Chromium changes the busy state during submission and clears it after rendering the response. Python, browser JavaScript syntax and Chromium workflows passed on both commits. This does not establish manual screen-reader acceptance. Follow-up commits `60dcb87f` and `59ed0f18` verified that request failures render readable server messages before clearing the busy state, with fallbacks for missing or malformed error fields and unreadable gateway responses. All three CI workflows passed on the corresponding regression commits.


Automated retry regression: commit `c269e1f0fa6f9347986a6c6d1e55636a6bd49bb2` fixes duplicate user messages after repeated network failures. Python, JavaScript syntax and Chromium checks passed. Manual accessibility acceptance remains outstanding. Chromium regression commit `d7dd740d2f900b7684065bce64bbd71ad1b8d97b` additionally verifies that editing a restored draft and submitting it creates a separate user message, while ordinary retries retain a single copy. All three CI workflows passed.


### **GUI quality standards**

- Responsive mobile and desktop layouts
- Full keyboard navigation
- WCAG 2.2 AA target
- Reduced-motion support
- Light, dark and system themes
- Adjustable typography and density
- Clear loading, empty and failure states
- Virtualized long conversations
- No layout jumping during loading

# **6. Phase 3 — Model-free language understanding**

Instead of a generative language model, combine several deterministic and classical components.

## **Processing pipeline**

01

Normalize input

02

Detect command or conversational request

03

Extract entities and constraints

04

Classify intent

05

Retrieve relevant context

06

Select tools or rules

07

Execute and verify

08

Format the response

## **Language components**

### **Tokenization and normalization**

- Unicode-aware tokenization
- Case normalization
- Contraction handling
- Spelling correction
- Stop-word processing
- Stemming or lemmatization
- Sentence segmentation

### **Intent classification**

Initial intent categories:

- Question answering
- Calculation
- Document analysis
- Research
- Planning
- Search
- Comparison
- Summarization
- File management
- Settings
- Automation

Start with explicit rules and a small manually labeled dataset. Add TF-IDF and logistic regression only after collecting representative evaluation data.

### **Entity extraction**

Identify structured information such as:

- Dates and time ranges
- Quantities and units
- Filenames
- URLs
- Mathematical expressions
- Document titles
- Task constraints

### **Confidence handling**

The agent should never silently treat an uncertain classification as certain.

```plaintext
High confidence    → execute low-risk local tool
Medium confidence  → show interpretation or request clarification
Low confidence     → ask a focused clarification
External action    → require appropriate approval
```

Thresholds must be calibrated using real tests, not arbitrarily chosen and presented as reliable.

# **7. Phase 4 — Advanced research engine**

Build a research system that produces traceable answers rather than unverified summaries.

## **Search capabilities**

- Multiple search providers
- Wikipedia retrieval
- Local document search
- RSS and public feeds
- Direct URL reading
- Search result deduplication
- Domain filters
- Date filters
- Cached retrieval
- Source ranking

Google Search should use an authorized API rather than brittle or unauthorized scraping.

## **Research pipeline**

1. Parse the question.
2. Extract key terms and constraints.
3. Generate rule-based search variations.
4. Retrieve results from permitted sources.
5. Deduplicate by canonical URL and content similarity.
6. Extract relevant passages.
7. Rank evidence.
8. Identify contradictions and missing evidence.
9. Construct a structured answer.
10. Attach source references.

## **Evidence scoring**

A configurable ranking model can combine:

\\[ S = w_rR+w_qQ+w_fF+w_aA \\]

Where:

- \\(R\\): query relevance
- \\(Q\\): source quality
- \\(F\\): freshness, when relevant
- \\(A\\): agreement with independent evidence

The weights should be evaluated on a labeled benchmark set.

### **Source verification features**

- Distinguish primary and secondary sources.
- Preserve publication and retrieval dates.
- Display exact supporting passages.
- Avoid treating repeated syndicated articles as independent confirmation.
- Flag disagreements instead of inventing a resolution.
- Separate retrieved evidence from calculated results.

# **8. Phase 5 — Knowledge and persistent memory**

## **Memory architecture**

| Memory type         | Purpose                              |
| ------------------- | ------------------------------------ |
| Working memory      | Current request and task state       |
| Conversation memory | Previous messages                    |
| Document memory     | Imported files                       |
| Preference memory   | Explicitly saved user preferences    |
| Research memory     | Sources and completed reports        |
| Procedural memory   | Approved workflows and tool settings |

## **SQLite design**

Proposed tables:

```plaintext
conversations
messages
documents
document_chunks
document_tags
memories
sources
tasks
task_steps
tool_permissions
audit_events
```

Use SQLite FTS5 for indexed full-text retrieval.

### **Retrieval improvements**

- BM25 ranking
- Phrase search
- Boolean filters
- Metadata filtering
- Recency weighting
- Duplicate suppression
- Related-document suggestions

### **Memory controls**

- View saved memories
- Edit or delete individual entries
- Disable preference memory
- Export local data
- Import backups
- Separate temporary and persistent information
- Require explicit consent before storing sensitive information

# **9. Phase 6 — Reasoning and problem-solving engine**

This is where the agent gains capabilities beyond ordinary keyword matching.

## **Mathematics engine**

- Arithmetic
- Algebraic simplification
- Equation solving
- Unit conversion
- Statistics
- Matrix operations
- Numerical methods
- Probability calculations
- Result verification

Possible libraries include SymPy, NumPy and SciPy, with resource limits for expensive computations.

## **Logic engine**

- Boolean reasoning
- Constraint satisfaction
- Rule chaining
- Dependency resolution
- Decision trees
- Fact consistency checks

## **Planning engine**

Represent tasks as directed graphs:

```plaintext
Research topic
├── Identify required information
├── Search sources
├── Evaluate evidence
├── Resolve gaps
└── Produce report
```

Each task step should contain:

- Objective
- Inputs
- Required tool
- Dependencies
- Expected output
- Timeout
- Failure strategy
- Approval requirement

### **Self-verification**

For supported tasks, the agent can verify its own work using deterministic checks:

- Recalculate arithmetic.
- Validate extracted quotations.
- Check source URLs.
- Confirm required sections are present.
- Check document lengths and constraints.
- Validate generated code against syntax or tests.

This is more dependable than pretending a rule-based system has unrestricted general reasoning.

# **10. Phase 7 — Tool and automation framework**

## **Plugin architecture**

Each tool should declare:

- Name and description
- Input schema
- Output schema
- Required permissions
- Resource limits
- Timeout
- Offline or network requirements

Example manifest:

```json
{
  "name": "document_statistics",
  "version": "1.0.0",
  "description": "Calculate document statistics",
  "permissions": [],
  "network": false,
  "timeout_seconds": 5
}
```

## **Tool categories**

- Document readers and exporters
- Search providers
- Calculators
- Code analyzers
- Data analysis tools
- Calendar and reminder integrations
- Browser automation
- Website accessibility and quality checks
- Spreadsheet analysis
- Knowledge management
- Approved development workflows

## **Permission system**

| Operation                  | Default behavior                  |
| -------------------------- | --------------------------------- |
| Read imported document     | Allowed after import              |
| Search public web          | Explicit online mode              |
| Modify local file          | Ask permission                    |
| Install dependency         | Ask permission                    |
| Change repository          | Show changes and require approval |
| Send message or email      | Require confirmation              |
| Access private credentials | Denied by default                 |

Plugins should not automatically inherit unrestricted operating-system access.

# **11. Phase 8 — Advanced classical machine learning**

This phase should improve specific capabilities rather than add ML merely to claim the system is intelligent.

| Capability            | Technique                                |
| --------------------- | ---------------------------------------- |
| Intent classification | TF-IDF + logistic regression             |
| Passage ranking       | BM25 and learned ranking                 |
| Document clustering   | K-means or hierarchical clustering       |
| Duplicate detection   | MinHash and cosine similarity            |
| Recommendations       | Collaborative or content-based filtering |
| Search relevance      | Pairwise ranking                         |
| Anomaly detection     | Isolation Forest                         |
| Task prediction       | Decision trees                           |
| Topic extraction      | NMF or LDA                               |
| Classification        | Linear SVM                               |

### **ML development process**

1. Collect representative data with consent.
2. Label examples.
3. Separate training, validation and test sets.
4. Establish a rule-based baseline.
5. Train the smallest useful model.
6. Measure improvements.
7. Inspect errors and biases.
8. Deploy only if it improves the benchmark.
9. Monitor regression.

These classical models are still machine-learning models; they are not pretrained generative language models.

# **12. Phase 9 — Desktop, offline and optional cloud**

## **Desktop application**

- Windows, Linux and macOS packaging
- Local service lifecycle management
- Native file picker
- Local database storage
- Automatic backup
- Tray controls
- Offline mode
- Update notifications

## **Optional synchronization**

Cloud synchronization could use:

- Cloudflare Workers for authenticated API requests
- D1 for structured synchronization metadata
- Object storage for encrypted backups
- Explicit device authorization
- Conflict detection and resolution

Local data should remain usable when the network is unavailable. Encryption, key management and recovery need their own design before claiming end-to-end privacy.

# **13. Phase 10 — Testing and performance**

## **Testing pyramid**

| Test category     | Coverage                             |
| ----------------- | ------------------------------------ |
| Unit tests        | Rules, parsers, calculations         |
| Integration tests | Database and API workflows           |
| Browser tests     | Chat, search, settings, documents    |
| Regression tests  | Previously fixed failures            |
| Security tests    | Input handling and permissions       |
| Performance tests | Latency, memory, indexing            |
| Usability tests   | Keyboard and screen-reader workflows |

## **Initial performance targets**

These are proposed targets, not measured results.

| Operation               | Target                                |
| ----------------------- | ------------------------------------- |
| Basic local calculation | Under 100 ms                          |
| Cached local lookup     | Under 300 ms                          |
| Indexed document search | Under 1 second for a small library    |
| First visible UI        | Under 2 seconds on reference hardware |
| Conversation switching  | Under 500 ms for ordinary histories   |
| Local tool startup      | Under 5 seconds                       |

Measure p50 and p95 latency on a documented reference machine before claiming success.

# **14. Benchmark suite**

Create a permanent benchmark dataset with versioned expected results.

| Benchmark       | Measures                       |
| --------------- | ------------------------------ |
| IntentBench     | Correct task classification    |
| RetrievalBench  | Relevant passage retrieval     |
| EvidenceBench   | Source-supported answers       |
| MathBench       | Correct calculations           |
| DocumentBench   | Extraction and analysis        |
| PlanningBench   | Valid task sequences           |
| OfflineBench    | Functionality without internet |
| RegressionBench | Previously resolved defects    |

Track:

- Accuracy
- Precision and recall
- Mean reciprocal rank
- Source attribution correctness
- Task completion rate
- Failure recovery rate
- Memory consumption
- Execution time

Every upgrade should be compared against the previous version.

# **15. Implementation schedule**

A realistic initial schedule for one focused development team would be approximately six months.

## **24-week implementation roadmap**

Proposed sequence, not a completion guarantee.

Foundation

W1–2

UI and GUI

W3–5

Language engine

W5–8

Research

W7–11

Knowledge

W9–13

Reasoning

W12–16

Tools and plugins

W15–19

Classical ML

W18–21

Desktop and sync

W20–23

Hardening

W23–24

Week 1Week 12Week 24

# **16. Definition of a successful first major release**

## **NOT-AN-AI v1.0**

- Stable, accessible chat interface
- Persistent conversation history
- Reliable local knowledge search
- Document import and analysis
- Evidence-backed web research
- Mathematical and logical tools
- Structured task planning
- Extensible plugin system
- User-controlled permissions
- Offline functionality
- Automated regression testing
- Installable desktop application
- Transparent capability and uncertainty reporting

# **17. Recommended immediate implementation order**

Before adding more individual commands, the highest-value next steps are:

1. Audit the existing repository and map dependencies.
2. Create end-to-end browser tests for existing functionality.
3. Extract the agent orchestrator from monolithic files.
4. Introduce a typed tool registry.
5. Build a consistent frontend state-management layer.
6. Add the knowledge database schema and migration system.
7. Create a permanent evaluation benchmark.
8. Implement permission-aware task execution.

**My architectural decision:** retain the current Python and SQLite foundation and migrate incrementally rather than immediately replacing everything with React, FastAPI, or cloud services. The exact migration choices, timeline, and performance targets are proposed and should be validated against the repository and available hardware. This document began as a planning artifact. Implementation has since proceeded in the repository; see the dated implementation status near the top for verified progress and outstanding gates.

### Phase 2 — request recovery implementation

- [x] Preserve the user's draft when a request fails.
- [x] Provide a direct retry action that restores the original offline-only mode.
- [x] Add a browser regression test for transient request failure, retry, and busy-state reset.
- [x] Verify Python, browser syntax, and browser interaction workflows on request-recovery commit `c269e1f0fa6f9347986a6c6d1e55636a6bd49bb2` (runs `52714428782`, `52714428807`, `52714428827`) and follow-up commit `d7dd740d2f900b7684065bce64bbd71ad1b8d97b` (runs `52715284148`, `52715284188`, `52715284180`). Manual recovery acceptance remains outstanding.


### Conversation history state clarity — 28 December 2026

- The conversation list now renders a clear first-use empty state instead of a blank navigation area.
- If the conversation-list request fails, the sidebar displays a recovery message and a working **Retry loading history** action.
- Search with no matches now explains how to recover by changing or clearing the query.
- Added browser regression coverage for the no-match search state. Python, JavaScript syntax and Chromium workflows passed on commits `7f118675bb14883fe3e88ac50ae704b7074a5542`, `a5acbe22e61ceee969b636b1c55e904a1870832c` and `bd08aea8d4e549866baba8d6aab017459edec48d`.


### Per-conversation composer draft protection — 28 December 2026

- Switching conversations saves non-empty composer text under the outgoing conversation ID and restores the destination conversation's local draft.
- A successful submission clears the saved draft for that conversation; request failures preserve the draft and the existing retry flow.
- Added a browser regression test that switches between two conversations and verifies both drafts survive.
- All three CI workflows passed on commit `452b1833901c39d3d45f3e9ff8dd683437f02e07`: browser JavaScript syntax `52277422467`, Python checks `52277422433`, and Chromium browser interactions `52277422446`. Subsequent draft changes are tracked separately in the verification entries below.


## Browser regression integrity — 28 December 2026

- Moved the narrow-screen and failed-request recovery tests into the browser test class, before the unittest entry point, so CI discovery can actually execute them.
- The live calculator test now checks the HTTP status and exact JSON answer before checking rendered and persisted output. Failure diagnostics include the server response and browser errors.
- The temporary live server now shuts down before its temporary database directory is removed.
- These changes restore missing regression coverage and improve diagnosis; they do not establish the cause of the earlier calculator failure or certify the interface. The conversation-history implementation CI passed; manual accessibility walkthroughs remain outstanding.


## Active conversation startup recovery — 28 December 2026

- The browser CI failure was isolated to the post-reload assertion: the calculator API returned 56 and the first rendering passed, but startup skipped loading the already-active conversation.
- Initial hydration now explicitly loads the active conversation and its saved draft without overwriting that draft with an empty composer.
- The Send button remains disabled during initial history hydration, avoiding submission against a partially loaded conversation.
- Added a browser regression for restoring both persisted history and an unsent draft. Existing live calculator persistence test remains unchanged.
- CI and manual accessibility verification remain required before Phase 2 can be marked complete.


### Narrow-screen multiline draft regression — 30 December 2026

- [x] Verify that Shift+Enter inserts and retains an actual newline in the composer at 320 CSS pixels, without submitting a request or creating a user message.
- The first assertion exposed a test-fixture mistake: Chromium returned a real newline while the test expected the literal backslash-plus-`n` characters. The assertion was corrected; no application change was needed.
- Corrected regression commit: `d669cf5728894b6c412adaff6540a12bda94461c`.
- [x] Python checks, browser JavaScript syntax and Chromium browser interactions all passed on the corrected commit (workflow runs `52725103753`, `52725103801`, `52725103784`).
- This is automated narrow-viewport coverage only; manual keyboard, screen-reader, zoom and contrast acceptance remains outstanding.


### Verified narrow-screen multiline composer — 30 December 2026

- The corrected Shift+Enter regression now verifies that the composer retains two lines at a 320 CSS-pixel viewport and does not submit or append a user message.
- Verification commit: `d669cf5728894b6c412adaff6540a12bda94461c`.
- All three required GitHub Actions workflows passed on that exact commit: Python checks (`52725103753`), browser JavaScript syntax (`52725103801`) and Chromium browser interactions (`52725103784`).
- The initial failed run was caused by an incorrect expected string in the test, not by the application; the corrected test expects an actual newline.
- This evidence does not replace the outstanding manual keyboard, screen-reader, 200% zoom, contrast and service-recovery audit.

### Mobile drawer and persistence regression verification — 30 December 2026

- Verified commit: `b1b4a74dd5c74f2b7b6dab9b2d32373210665cff`.
- Chromium now verifies forward and reverse keyboard wrapping using actual focusable drawer elements, including elements without IDs, and Escape focus restoration.
- The conversation rename and calculator persistence tests reuse the fixture-managed Playwright session instead of starting a nested synchronous session.
- All three workflows passed on that commit: Python checks (`52730244687`), JavaScript syntax (`52730244536`), and Chromium interactions (`52730244576`).
- The follow-up test cleanup commit `10f10e1a5e52375ce0b34ad89f68ca382078fdd8` also passed Python checks (`52730451106`), JavaScript syntax (`52730451099`) and Chromium interactions (`52730451081`). Manual screen-reader, contrast, 200% zoom and keyboard accessibility acceptance remains outstanding. Phase 3 remains blocked on Phase 2 acceptance.

### Mobile drawer focus eligibility — 30 December 2026

- Commit `d47495fcae57f219f6d0a122e1bb1d5cd918dce9` excludes disabled, non-tabbable and CSS-invisible controls from the mobile drawer focus trap.
- Chromium regression coverage inserts disabled and invisible controls and verifies keyboard wrapping still uses eligible controls.
- All three workflows passed on this commit: Python (`52731157433`), JavaScript syntax (`52731157608`) and Chromium (`52731157445`).
- This is automated regression evidence, not manual keyboard or screen-reader acceptance. Phase 2 remains open.

- All three GitHub Actions workflows passed on commit `2c651b880944cb4075033407736e144dcb15e04e`: Python `52738607181`, browser JavaScript syntax `52738607071`, and Chromium interactions `52738607129`. The contrast regression now waits for theme transitions to settle before measuring. This is automated evidence only; manual accessibility acceptance remains outstanding and Phase 2 remains open.

- Commit `e8770f1a2f1e0d59f5c9e426f7fea5cf6e21a4de` verifies settled accent-control contrast in Chromium under normal and reduced-motion preferences. Python (`52739190111`), JavaScript syntax (`52739190160`) and browser interactions (`52739190126`) all passed. Manual accessibility acceptance remains outstanding.

- Draft persistence fix `afa8b7644f614e2bf305541952c688c102766956` preserves a new composer draft when a pending request succeeds. Regression commit `d6a078ad1b63a473b41dffdc50520cb23f9dfdc6` passed Python (`52743412083`), JavaScript syntax (`52743412219`), and Chromium interactions (`52743412195`). Manual accessibility acceptance remains outstanding; Phase 2 stays open.

### Verified draft persistence follow-up — 30 December 2026

- [x] Preserve whitespace-only composer drafts after successful requests and when switching conversations.
- [x] Verify request-pending whitespace draft regression on commit `0aeb537bf022e7708a4fc1e9eb4dd3ffb0c92998`: Python `52744688425`, JavaScript syntax `52744688289`, Chromium `52744688434`.
- [x] Verify conversation-switching regression on commit `801549b44f1a31c898bbf22c5fbed4dd273e8dfd`: Python `52746226240`, JavaScript syntax `52746226132`, Chromium `52746226121`.
- Manual keyboard, screen-reader, zoom and contrast acceptance remains outstanding. These automated checks do not close Phase 2; Phase 3 remains blocked.

### Skip-link keyboard focus regression — 30 December 2026

- [x] Verify the skip link is reached through actual Tab navigation from a deterministic document-body focus state, and that its visible outline is at least 3 CSS pixels with the required contrast in both themes.
- Verification commit: `02ce20a66664c5acc92fabe6a22ed2f3fcb1846b`.
- All three GitHub Actions workflows passed on that exact commit: browser JavaScript syntax (`52778294779`), Python checks (`52778294895`), and Chromium browser interactions (`52778294746`).
- This automated keyboard regression does not replace the manual keyboard-only, screen-reader, zoom, contrast and local-service recovery audits. Phase 2 remains open; Phase 3 remains blocked.

### Keyboard retry focus restoration — 30 December 2026

- Application commit `102a7666a20c012cf9e0a4c80b99750a645a2077` moves focus to the composer before hiding the activated retry button, preventing a temporary loss of keyboard focus.
- Regression commit `e5c13562d09c3c22ad35a095d2c77ebc37a57a3c` verifies focus immediately during keyboard retry, before the request completes.
- All three workflows passed on the regression commit: Python `52789801044`, browser JavaScript syntax `52789801112`, and Chromium interactions `52789801037`.
- Automated evidence only; manual Phase 2 accessibility acceptance remains outstanding and Phase 3 remains blocked.

### Latest-message focus and scrolling regression — 30 December 2026

- Application change restores focus to the message region before hiding the Latest control, including when scrolling reaches the bottom.
- Chromium verifies keyboard activation returns focus and hides the control. A separate regression verifies visibility changes against a constrained, genuinely scrollable message region.
- Both regressions passed on commit `ec7266d66cc4281141a4bb71fc170f09ec3c60b4`: Python `52797334394`, JavaScript syntax `52797334417`, Chromium interactions `52797334382`.
- These automated checks do not replace manual keyboard, screen-reader, zoom or contrast acceptance. Phase 2 remains open; Phase 3 remains blocked.
