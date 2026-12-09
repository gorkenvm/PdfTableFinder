# Report 004 — Column-continuity guard on stacked-table splits

Status: done (guard not recommended; production default unchanged)
Done:
- `spike/task004_guard.py`: one pass per eligible dev page (heron cache, PyMuPDF, pair_page) scores A = task-002 split and B = split with guard; outputs `out/score/task004_guard.json/.md`, `task004_run.log`.
- Guard rule fixed in the brief before any run: words -> rows -> cells (gap > 1x median word height); up to 3 rows each side of the cut, rows with >= 2 cells; veto if >= 2 such rows each side, same modal cell count (>= 2), and >= 75% of cells of the nearest rows align on left or right edge within 4 pt. Not tuned.
Verified (by Claude, own commands):
- pytest 29 passed; ruff clean; numbers and veto list read from JSON; tablefinder/, scripts/, eval/ and task-001..003 outputs unchanged (mtimes); no Docling inference (cache only).
- Reproduction: A equals task-002 exactly (visual TP 87, FP 41, merged 4, split 1; audit TP 132; overall TP 219).
Numbers (A -> B):
- visual: TP 87 -> 84, FN 16 -> 19, R 84.5 -> 81.6%, FP 41 -> 39, P 68.0 -> 68.3%, merged 4 -> 7, split 1 -> 1.
- audit: TP 132 -> 132, R 96.4% both, merged 2, split 2 (unchanged).
- overall: TP 219 -> 216, R 91.2 -> 90.0%.
- per PDF: only Novartis changed (TP 53 -> 50, FP 30 -> 28, merged 4 -> 7).
- Runtime: 1039 s for both variants (one pass).
Vetoed cuts (6):
- corrected erroneous split: 0.
- lost valid split: 2 (Novartis p62, cuts y 217 and 266; 6 marks; page TP 6 -> 3).
- inconclusive: 4 = Novartis p2 x3 (TOC; marks say no table, disputed under PLAN decision 1) + TSMC p13 x1 (audit page, incomplete marks).
- Not vetoed: Holcim p63 over-split (report-002), so the known erroneous split is not caught.
Problems: Two stacked tables with the same column layout (Novartis p62, the risk named in the task) look like one table to the guard. The subagent's text said 7 vetoes; the JSON has 6.
Decisions needed: none.
Answers: Adoption rule fails: 0 verified corrections, 2 valid splits lost, visual recall -2.9 pt (precision +0.3 pt only from disputed TOC boxes). Keep task-002 split as is. Column continuity alone cannot separate "one table" from "two tables sharing columns"; a future guard would need a different signal (e.g. a repeated header row below the cut). Idea only, not measured.
Cost: Haiku x1 (spike + one 17 min run); Claude: JSON checks.
