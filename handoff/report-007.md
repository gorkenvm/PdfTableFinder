# Report 007 — Frozen holdout evaluation and final README

Status: done (holdout run once; nothing tuned)
Done:
- Pre-run checks: release id 46021d1cf97c recomputed = report-006; no `out/score/holdout*` and no holdout Docling cache existed (no earlier or partial run).
- Ran `.venv/Scripts/python.exe scripts/score.py --holdout` once (2026-12-09 03:12-03:20, log `out/score/holdout_run.log`); JSON settings: hybrid, heron, freeze_id 46021d1cf97c, disputes none.
- Annotated outputs: `python -m tablefinder` on both PDFs -> `out/riotinto_2024_climate_scope123_report_addendum/`, `out/volvo_group_annual_report_2024/` (annotated.pdf + tables.json), from the cache written by the scored run.
- README.md (207 lines): holdout results, targets, artifacts, three mode examples + page range, practical limits.
Verified (by Claude, own commands):
- Detector = freeze: release id unchanged before and after; heron revision 8f39ad3c (sidecar).
- CLI tables.json boxes and found_by are identical to the scored per-page predictions (Rio Tinto 15/15, Volvo 246/246); PDFs open, page counts 18/220, one bookmark per table; viewed Volvo p9.
- pytest 56 passed; ruff clean; README numbers checked against holdout.json.
Numbers (IoU 0.5; correct = IoU 0.7; complete marks, all pages):
- Rio Tinto (18 p): refs 15, dets 15, TP 15, FP 0, FN 0, P 100.0%, R 100.0%, correct 15, partial/split/merged/missed 0/0/0/0.
- Volvo Group (220 p): refs 227, dets 246, TP 213, FP 33, FN 14, P 86.6%, R 93.8%, correct 187, 8/2/2/2.
- Pooled: refs 242, TP 228, FP 33, FN 14, P 87.4%, R 94.2%, correct 202 (83.5%).
- Elapsed: 424 s for 238 pages cold (Rio Tinto 38 s, Volvo 385 s, incl. Docling inference + model load); CLI with cache: 13 s / 131 s.
- Exclusions: none. Duplicate mark rows collapsed: 2 (Rio Tinto p17, Volvo p39; last row kept, as on dev).
Targets: recall >= 95%: not met (94.2%). Precision >= 90%: not met (87.4%). Speed: ~1.8 s/page cold, 220 pages ~6.4 min: only roughly met.
Problems / remaining gaps: holdout FP by detector: both 14, pymupdf-only 12, docling-only 7 (e.g. Volvo p9: split rule cuts the last styled row off a table). FN mostly partial boxes (8). Empty titles 12/246 (Volvo). Holdout P/R are higher than dev visual (70.7 / 84.5%), so the dev weaknesses do not all carry over.
Decisions needed: none.
Answers: Shipped: hybrid / docling / pymupdf CLI and library, annotated PDF + tables.json, scorer with one-shot holdout, release id script, README. Next quality work: graphics FP, over-split by the stacked-table rule, partial boxes, borderless text tables, titles. Any such change starts a new dev cycle; this holdout is used up.
Cost: Claude only (holdout run, CLI runs, checks); Haiku x1 (README).
