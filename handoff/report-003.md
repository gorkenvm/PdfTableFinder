# Report 003 — Docling layout models: heron vs heron-101 vs egret-large

Status: done (production default unchanged: heron)
Done:
- Wiring: `detect(..., layout_model=None)` (`tablefinder/detect.py`, library now 366 lines); `scripts/score.py --layout-model {heron-101,egret-large}` -> `out/score/<model>.json/.md`; +5 tests. `spike/task003_timing.py` (timing only).
- Cache isolation: per-model files `cache/<sha12>/docling_layout_<model>*.json` + `.model.json` sidecar (repo id); heron files untouched (dated 12-07); 19 sidecars per model (Intel/Microsoft excluded as before).
- Model identity (loaded snapshot, timing log): heron 8f39ad3c, heron-101 2e4993cf, egret-large fff417c7.
Verified (by Claude, own commands):
- pytest 29 passed; ruff clean; all numbers recomputed from JSON; heron default rescored on visual set = task-002 (TP 87, FP 41); killed a duplicate concurrent timing run left by the subagent, then ran timing alone, then the two scorings sequentially.
Numbers (same eligible pages, scorer, marks, exclusions; heron = task-002 result):
- visual  heron / heron-101 / egret-l: TP 87 / 93 / 89; FP 41 / 40 / 38; P 68.0 / 69.9 / 70.1%; R 84.5 / 90.3 / 86.4%; correct@0.7 84 / 88 / 84; merged 4 / 3 / 7; missed 9 / 5 / 6.
- audit: TP 132 / 132 / 132, R 96.4% all; correct@0.7 127 / 126 / 126.
- overall TP 219 / 225 / 221 of 240 (R 91.2 / 93.8 / 92.1%).
- per PDF vs heron: heron-101 Holcim +4, Novartis +2 (FP -1), Google +2, Siemens +1, Heidelberg -2, Toyota -1; egret-l Novartis +4 (FP -4), Google +2, Holcim -2 (FP +1), Toyota -2.
- CPU (Holcim+Novartis whole, 169 pages, warm model, 8 cores, torch 4 threads, downloads and warm-up excluded): Docling inference 1.19 / 3.68 / 0.91 s/page; cache read 0.004-0.006 s/page; PyMuPDF find_tables 0.38 s/page (shared); pair+split ~0; total 1.57 / 4.06 / 1.29 s/page -> 200 pages ~5.2 / 13.5 / 4.3 min.
Problems:
- Sidecar records revision "main", not the snapshot hash: an upstream weight update would not be caught (loaded snapshot verified only in the timing log).
- Torch used 4 of 8 cores; all timings share that setting.
Decisions needed: CPU budget: is ~13.5 min per 200 pages (heron-101) acceptable? Rec: no as is; see next step.
Answers:
- Best tradeoff: heron-101 (+6 TP, P +1.9 pt, merged 3) but 2.6x total time, outside "a few minutes". egret-l is faster than heron and +1.9 P, but only +2 TP and merged 4 -> 7. No model wins within the CPU target without a cost.
- Spread: heron-101 gains in 4 PDFs, losses in 2 (net +6); egret-l gains in 2, losses in 2 (net +2).
- Next step (one): timing-only rerun of heron-101 and heron with torch at 8 threads; adopt heron-101 if <= ~2 s/page total. Accuracy is already measured, so no rescoring is needed.
Rerun: `.venv/Scripts/python.exe scripts/score.py --layout-model heron-101` (or `egret-large`; cached, ~20 min); `.venv/Scripts/python.exe spike/task003_timing.py` (~25 min, run alone).
Cost: Haiku x1 (wiring, timing script; runs left incomplete), Claude: process cleanup, sequential chain (~3 h), 1 heron rescore.
