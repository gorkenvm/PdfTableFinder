# Task 005 — Finish phase 3 on the dev sets

Phase: 3. The user has delegated overnight decisions to Codex. Finish this task without waiting for user input. Follow CLAUDE.md; use Sonnet for coordination-heavy work if needed. Parallelize independent reviews, not competing timing runs.

Goal: Choose a practical CPU model and improve the hybrid detector's main remaining errors. Keep the task-002 split; the task-004 guard failed. Preserve the holdout for phase 4.

Acceptance:
- Time heron-101 vs heron on identical representative pages at 8 threads. If heron-101 meets ~2 s/page total and the accuracy tradeoff is justified, use it; otherwise keep heron default, and retain the measured alternatives for explicit selection. Verify model cache keys identify the actual weight revision, preserving valid older data where identity can be established.
- Use cached inference. Try scoring only eligible pages or replaying predictions; demonstrate equivalence with the reference scorer before relying on a faster path. Avoid repeating full inference and preserve semantics of page windows.
- Inspect false positives and misses using blind dev references. Test a general fix for spurious diagrams/legends or bad box bounds, and an alignment-based proposal for missed borderless text tables. Compare variants on all eligible dev sets, report per-PDF gains/losses and CPU cost. Adopt only rules with measured benefit, no set losing recall or visual precision, and no report-specific conditions. Keep failed candidates out of production.
- Check whether correctly matching Intel/Microsoft PDFs already exist locally. Keep unresolved exclusions explicit. Keep canonical eval read-only: inventory verified disputed labels separately and report their effect only where adjudication supports it. Verify titles and normal PDF/JSON output on a dev report.
- Report final dev counts, precision, recall, CPU timing, remaining gaps vs targets, fixes accepted/rejected, tests/ruff and a freeze recommendation in handoff/report-005.md. Give enough evidence for Codex to check each decision. No commits or pushes, new dependencies, or holdout access.

Commit: no
