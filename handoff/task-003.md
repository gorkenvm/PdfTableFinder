# Task 003 — Compare three Docling layout models in the hybrid detector

Phase: 3

Goal: Compare heron (current), heron-101 and egret-l. The user approved downloading the two candidate weights. Keep PyMuPDF, the task-002 split rule, pipeline settings other than the model, and scoring identical.

Acceptance: Score all three on the same eligible dev pages as task 002. Report TP, FP, FN, recall, precision where valid, and per-PDF gains/losses. Measure CPU wall time per page on identical representative inputs and hardware. Identify timed stages and cache state; exclude downloads and distinguish inference from cache reads. Reuse verified task-002 results and valid model-specific caches. Confirm model identity and cache isolation for each variant. If a run is slow, let it finish. If a model fails, diagnose it and complete the comparison for the others.

Scope: Minimal experiment wiring only. Preserve the production default until review. No holdout, annotation changes, tuning, new dependencies or single-detector CLI work. Follow CLAUDE.md; verify the results and cite the rerun command in handoff/report-003.md.

Questions to answer in the report: Which model, if any, improves the recall/precision tradeoff within the CPU target? Is the improvement spread across PDFs? Recommend one next step.

Commit: no

Progress request: On receipt, write handoff/status-003.md immediately with the actual bottleneck, active jobs, completed model/page counts if known, and time remaining if estimable. Check existing Windows workers and outputs before resuming. Use Sonnet if agent reasoning or coordination is delaying the task. Overlap independent downloads, analysis and scoring when resources and separate outputs permit. Measure CPU timings without competing benchmarks. Preserve completed work and send the final report pointer on completion.
