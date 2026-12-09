# Report 005 — Finish phase 3 on the dev sets

Status: done (default: heron + task-002 split + rule (a); holdout untouched)
Done:
- Model: 8-thread timing `out/score/task005_timing_t8.json`; heron stays default, heron-101 / egret-large stay selectable (`--layout-model`).
- Cache identity: sidecars now hold the resolved snapshot hash for every model incl. default (heron 8f39ad3c, heron-101 2e4993cf, egret-l fff417c7). Older caches upgraded in place: each model has exactly one local snapshot (log `out/score/task005_sidecar_upgrade.log`). Mismatch raises.
- Fast scorer: `detect(..., pages=)` runs PyMuPDF only on marked pages; Docling window/cache unchanged. Per-PDF counts identical to the reference runs for heron, heron-101, egret-l (19/19 PDFs each); ~18 min -> ~4 min.
- Intel/Microsoft: matching PDFs found in `C:/dev/climateSmallTasks/data/raw/` (mark text matches); `config/reports.yaml` updated; now scored (Intel 3/5, Microsoft 1/1). No exclusions remain.
- Rule (a) `reject_subsuming` adopted (drops a PyMuPDF-only box that wraps another box with IoU < 0.5). Rule (b) (alignment proposals for borderless tables) rejected, code kept in `spike/task005_rules.py`. Both fixed before measuring (`scratchpad` inspection note summarised under Numbers).
- Disputes: `config/mark_disputes.yaml` (5 Novartis pages: TOCs p2, p6, p18, p24; glossary p74; each checked by Claude on the rendered page); `score.py --disputes` leaves those detections out of FP. eval/ untouched.
Verified (by Claude, own commands):
- pytest 40 passed; ruff clean; LF endings restored; equivalence and all numbers recomputed from JSON; final default run = variant (a) row by row; CLI on Holcim: 45 tables, PDF + JSON + 73 bookmarks OK.
Numbers (21 dev PDFs; ref = heron + split, `task005_heron.json`):
- ref / (a) / (b) / (a)+(b): visual TP 87 / 87 / 90 / 90; FP 41 / 36 / 79 / 82; P 68.0 / 70.7 / 53.3 / 52.3%; audit TP 136 / 136 / 136 / 136 of 143.
- (a) per PDF: Novartis FP 30 -> 25 (merged 4 -> 2, partial +1, missed +1), dets -1 or -2 on Heidelberg, Microsoft, Samsung; no TP change anywhere. (b): Holcim TP +3, FP +4; Novartis FP +34; dets up on 11 audit PDFs.
- Final (`task005_final.json`): visual TP 87/103, FP 36, P 70.7%, R 84.5%; audit 136/143, R 95.1%; overall 223/246 = 90.7%. With disputes: visual P 79.1% (13 detections excluded), recall unchanged.
- CPU (169 pages): heron 1.06 s/page inference at 8 threads (1.19 at default 4), total 1.43 (1.57); heron-101 2.82 / 3.19. Rule (a) ~0 s, rule (b) 5 ms/page. 200 pages ~5 min.
Problems / gaps vs targets: recall 90.7% vs 95%; visual P 70.7% (79.1% with disputes) vs 90%. Left: 15 graphics FP (diagrams, legends, nav bars), 10 visual missed (Holcim 89 x3, 77, 80 x2 text tables; Holcim 15 table without text; Novartis 66, 68 two-column text), Holcim p63 over-split. Titles: 6/45 empty on Holcim, some weak ("(HSSC)").
Decisions needed: none (made per task).
Answers: Freeze recommendation: freeze now (heron, split, rule (a); production uses default threads) and run holdout once in phase 4. The remaining errors need new signals (image tables, two-column prose, graphics). Two such tries (tasks 004 and 005b) failed on precision. More dev tuning risks overfitting the 2 complete PDFs.
Cost: Haiku x2 (timing; fast path/identity/Intel-MS), Sonnet x2 (inspection; rules + disputes); Claude: visual checks of 6 pages, CRLF normalisation.
