# Task 001 — Score the current detector and review the phase 3 strategy

Phase: 2

Goal: Establish a reproducible baseline on all dev sets. In parallel, brief a research subagent to check whether published methods suggest a better next experiment than the fixes currently in PLAN.md.

Acceptance:
- Deliver scripts/score.py and a per-PDF baseline with page and reference counts, TP/FP/FN, precision and recall at IoU >= 0.5, stricter localization at 0.7, and merged/split/missed counts. Explain one-to-one matching, error categories and totals. Check annotation completeness before scoring precision or treating unmarked pages as negatives. Distinguish unknowns from zero. Document a rerun command and verify tests and ruff.
- In the report, compare at least three plausible approaches, including an independent detector and an approach using native PDF geometry. Start from spike/survey.md, open primary sources and look beyond the existing shortlist (e.g. corporate document layout benchmarks). Cite links and distinguish published metrics from our measurements. Check annotation definitions, CPU cost, integration, dependencies and licenses where relevant. State which measured failures each approach could address.
- Rank the next experiments using our baseline. Recommend what to keep or change in PLAN.md and propose one bounded comparison with a decision criterion.

Scope: scoring, relevant tests, baseline and research report. Use the frozen dev sets and existing cached outputs where applicable. Keep eval read-only and leave Rio Tinto and Volvo Group entirely outside this task. No detector tuning, new dependencies or weight downloads in this task.

Decisions that apply: See PLAN.md for table definition, CPU and project constraints. Verify the delegated work and write handoff/report-001.md.

Commit: no
