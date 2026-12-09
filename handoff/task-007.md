# Task 007 — Frozen holdout evaluation and final README

Phase: 4. Run only after report-006 documents verified release behavior and the freeze. If the freeze is incomplete or reports conflict, resolve on dev before opening either holdout PDF. Check whether holdout scoring already ran or produced partial results; preserve them and never repeat a completed holdout evaluation.

Goal: Evaluate the frozen production hybrid once on the full Rio Tinto and Volvo Group marked reports, preserving raw outputs and freeze provenance. No parameter changes based on these documents.

Acceptance: Publish per-PDF and pooled counts, recall/precision, strict localization, split/merged/missed counts and actual elapsed time. Include output artifact paths, model revision, command and any exclusions. State whether each target was met. Verify that the scored detector matches the freeze and that each annotated PDF and JSON is usable. Use captured predictions for any post-run summaries. Finish README with measured results, three mode examples and practical limits. Report what shipped and remaining quality gaps in handoff/report-007.md. Do not tune on holdout.

Commit: no
