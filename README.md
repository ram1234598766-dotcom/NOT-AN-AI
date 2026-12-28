# NOT-AN-AI 12
A local, model-free research workspace. Python 3.10+, no third-party packages.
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
- Only localhost binding. Questions sent for research go to Wikipedia; calculations and help stay offline.
## GitHub updates
The existing updater.py is retained. It checks the configured repository's main branch and requires explicit approval of the candidate commit SHA before applying a fast-forward. It is not integrated into the web UI. See its command help:
```sh
python updater.py --help
```
## Limitations
Research is Wikipedia-only; no original generative reasoning, image OCR, document ingestion, contextual follow-up resolution, or autonomous self-improvement. Search depends on internet availability and retrieved passages can be inaccurate or incomplete. Delete endpoint exists but no delete button is exposed yet. The updater performs syntax checks, not a full test suite.
