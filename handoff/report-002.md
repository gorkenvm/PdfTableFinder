# Report 002 — Separate stacked tables

Status: done (all thresholds met; rule is now the default in `detect.py`)
Done:
- `tablefinder/detect.py` +72 lines (library total 318): `split_stacked` cuts a detected box at a vertical text gap > 1.5x median band height AND > 2.5x median gap in the box, only if the band below differs in font size or colour from the box's body style; each part keeps >= 2 bands; parts trimmed to their text; found_by kept.
- `tests/test_detect.py` +7 synthetic tests (25 total).
- Results: `out/score/task002_candidate.md` vs frozen `out/score/task001_baseline.md` (same scorer, marks, exclusions; scorer/eval/config untouched).
Verified (by Claude, own commands):
- pytest 25 passed; ruff clean; before/after numbers recomputed from both JSON files; reran visual set myself with the final code (same numbers); viewed annotated Novartis p2, p62 and Holcim p63.
Numbers (task001 -> task002):
- visual: TP 81 -> 87, FP 35 -> 41, P 69.8% -> 68.0% (-1.8 pt), R 78.6% -> 84.5%, correct@0.7 77 -> 84, merged 10 -> 4, split 1 -> 1.
- audit: TP 132 -> 132, R 96.4% -> 96.4%, merged 2 -> 2, split 2 -> 2 (dets 266 -> 269: Nvidia +2, Toyota +1, unscored).
- overall: TP 213 -> 219 (+6), merged FN 12 -> 6.
- per PDF: Novartis TP +6, FP +4; Holcim TP 0, FP +2; all other PDFs TP unchanged; no PDF lost a TP.
Criteria: merged <= 6: met (6, at the limit); net TP >= +4: met (+6); no set loses recall: met; P drop <= 2 pt: met (-1.8).
Problems:
- Over-splitting in the annotated PDF: Novartis p2 TOC is cut at each coloured section heading (3 -> 7 boxes; marks call it "no table"); Holcim p63, one table, is cut in 3 (header row / body / chart row): FP +2, TP unchanged.
- Thresholds were chosen from gap sizes on Novartis p62-64 and Holcim p67: general rule, but fitted to dev; the margins are small (merged at limit, P -1.8 of 2.0).
- Not split: Google 2 merged, Novartis p69-p71 (no size/colour change at the gap).
Decisions needed: none for this task. Report-001 decisions 1-2 (Intel/Microsoft PDFs, mark disputes) still affect P and the audit set.
Answers:
- Each criterion: met (see Criteria).
- Most costly remaining error: visual FP 41 (~12 on TOC/divider/glossary pages the marks call "no table", ~12 near-misses at IoU 0.3-0.5, diagrams/legends); then missed 9 (Holcim 7: p15, p77, p80 x2, p89 x3; neither detector boxes them).
- Next experiment (one): Docling model swap, heron-101 and egret-l vs heron, same scorer. It is the cheapest test against missed tables and near-miss boxes. It needs a weight-download decision (weights not cached). Fallback without a download: a borderless aligned-column rule for the Holcim misses.
Cost: Haiku x1 (rule, ~43 min incl. one full scoring run); Claude: 1 visual rerun, 3 page renders.
