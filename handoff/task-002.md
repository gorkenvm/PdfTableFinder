# Task 002 — Separate stacked tables

Phase: 3, first experiment

Goal: Use gaps and ruling lines in native PDF geometry to separate adjacent tables that the hybrid detector currently merges.

Acceptance: Compare the candidate against the unchanged task-001 baseline on every eligible dev PDF with the same scorer, marks and exclusions. Target merged FN <= 6 (baseline 12), at least 4 net additional true positives, no dev set losing recall, visual precision down by at most 2 percentage points. Report per-set TP, FP where measurable, recall, precision and split/merged errors, plus per-PDF gains/losses. Check tests and ruff. If thresholds fail, keep the baseline as the default.

Scope: One general geometry rule and relevant tests. No new dependency. Leave eval, holdout, scorer, disputed marks and detector selection untouched. Follow CLAUDE.md and verify the results.

Questions to answer in the report: Did the rule meet each criterion, what remaining error costs the most, and what single experiment do you recommend next?

Commit: no
