# Report 001 — Baseline scoring and phase 3 strategy review

Status: done (3 decisions needed, see below)
Done:
- `scripts/score.py` (248 lines): one-to-one greedy IoU matching per page; FN categories split > merged > partial > missed (docstring); visual set = complete (P valid, unmarked pages negative), audit set = blind rows only, recall only (P/FP "n/a", marks cover emission/gri/target/toc kinds only); holdout dropped; duplicates collapsed (2, last kept); PDF/marks mismatch -> excluded, "n/a".
- `tests/test_score.py`: 9 tests (matching, categories, dedupe, holdout, mismatch exclusion).
- Baseline: `out/score/baseline.md` / `.json`. Rerun: `.venv/Scripts/python.exe scripts/score.py [--reports a,b]` (~18 min, cached Docling; PyMuPDF over full page ranges is the cost).
- Research: `handoff/research-001.md` (8 approaches, primary links, licences, CPU, published vs ours, measured failure mapping).
Verified (by Claude, own commands):
- pytest 18 passed; ruff clean; reran scorer; listed every visual FP/FN box; viewed annotated Novartis p2, p62; checked page counts of Intel/Microsoft PDFs and HF weight cache.
Numbers (IoU 0.5; correct = IoU 0.7):
- visual (Holcim, Novartis): refs 103, dets 116, TP 81, FP 35, FN 22, P 69.8%, R 78.6%, correct 77; merged 10, missed 9, partial 2, split 1.
- audit (17 PDFs scored): refs 137, TP 132, R 96.4%, correct 127; FN 5 (merged 2, split 2, missed 1); P n/a. Lowest: Google 4/7.
- overall: R 88.8% (213/240) vs target 95%; P 69.8% vs target 90% (visual only).
Problems:
- Intel and Microsoft: `config/reports.yaml` points to 23/28-page PDFs, marks go to p62/p64 -> not scored (unknown, not 0).
- Visual marks call Novartis p2 (Contents, a TOC) and ~9 other TOC/divider/glossary boxes "no table": conflicts with PLAN decision 1, lowers P.
- `git status`: eval/*.jsonl, PLAN.md, spike/phase0.py differ from HEAD by CRLF line endings only (content identical, files dated before this task).
Decisions needed:
1. Intel/Microsoft: locate the right PDFs or drop them from dev? Rec: drop until found; eval untouched.
2. Mark/definition conflicts: rec: a reviewed disputes list outside eval/ (e.g. `config/mark_disputes.yaml`), score with and without it.
3. Next experiment. Rec, one bounded comparison: geometry stack-split rule (no new dep) vs baseline; adopt if merged FN 12 -> <= 6, overall R +>= 4 tables, no set loses recall, visual P drops <= 2 pts. Model swaps (heron-101/egret-l) and DocLayout-YOLO need a weight-download decision; run after.
Answers: PLAN.md: keep detectors/targets; phase 3 order by measured FN: stack split, then missed tables, then chart/diagram FP; add Intel/Microsoft note to Sets.
Cost: Haiku x2 (score.py, mismatch fix), Sonnet x1 (research); first full run 60 min (Docling caches for 19 PDFs).
