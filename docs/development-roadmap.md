# NOT-AN-AI development roadmap

Source: comprehensive development plan supplied by project owner, 2026-12-28.

## Vision
Privacy-conscious, local-first, model-free assistant using deterministic rules, retrieval and optional classical ML. No pretrained generative model.

## Phases (proposed 24 weeks)
1. Foundation and reliability: audit repository, regression tests, typed interfaces, configuration, migrations.
2. Professional UI: accessibility, responsive workspace, state management, browser interaction tests.
3. Language understanding: normalization, intent routing, entity extraction, confidence handling.
4. Research: authorized search providers, deduplication, evidence ranking and citations.
5. Knowledge: SQLite FTS5, document indexing, memory controls and migrations.
6. Reasoning: bounded mathematics, logic, planning and deterministic verification.
7. Tools: typed registry, permissions, timeouts and audit events.
8. Classical ML: benchmark-driven TF-IDF, ranking and classification.
9. Desktop: Tauri packaging, offline operation and optional encrypted synchronization.
10. Hardening: security, benchmarks, performance and release validation.

## Immediate order
Audit existing repository; add end-to-end tests; extract orchestration incrementally; introduce typed tool registry; improve frontend state; design database migrations; establish benchmarks; implement permission-aware execution.

## Release criteria
Stable accessible UI, persistent history, local knowledge search, evidence-backed research, document analysis, math tools, permissions, offline support, regression tests and installable desktop application.

## Constraints
Retain Python and SQLite. Avoid destructive rewrites. Validate proposed technologies, schedule and performance targets against actual repository and hardware. Do not claim general generative reasoning.
