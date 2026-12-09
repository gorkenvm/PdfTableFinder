# Task 006 — Release modes and dev-only readiness check

Phase: release preparation. Read report-005 and use the verified production configuration. Resolve any recoverable blockers identified there before proposing a freeze. Keep the holdout unopened.

Goal: Provide hybrid (default), Docling-only and PyMuPDF-only detection in the normal CLI and library, and document how to use them. Each mode runs only its selected detectors. PDF reading and annotation can use PyMuPDF in every mode.

Acceptance: Exercise all three modes on the same dev input. Verify stable output schema, labels, bookmarks, correct found_by attribution, page selection, no unnecessary model loading or download, cache isolation, and compatibility with existing calls. Check cached vs uncached behavior and tests/ruff. Keep the implementation small. Document installation, run commands, detector tradeoffs and measured dev limitations in README. Capture exact frozen settings, weight revisions, dev scores, and a reproducible identifier for the code without a commit. Document a one-shot holdout command that produces both PDFs' per-report metrics with auditable output. Verify its plumbing on dev or fixtures, without opening the holdout. Report any issues preventing freeze.

Scope: Release CLI/library, relevant tests, scorer entry point if necessary, README. No new dependencies or production detector tuning. Coordinate independent work in parallel where possible. Write handoff/report-006.md and notify Codex.

Commit: no
