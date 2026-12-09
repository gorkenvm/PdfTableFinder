# Report 006 — Release modes and dev-only readiness check

Status: done (ready to freeze; holdout unopened)
Done:
- Modes: `detect(..., mode="hybrid"|"docling"|"pymupdf")` and CLI `--mode` / `--layout-model`; each mode calls only its detectors; `pymupdf.layout` now loads only when find_tables runs; reject_subsuming only in hybrid; non-hybrid default out `out/<stem>-<mode>/`. Library 444 lines.
- Scorer: `--mode`, `--audit-pages` (per-page marks/dets/matches with IoU/FN categories/FP), one-shot `--holdout` (Rio Tinto + Volvo only, refuses if `out/score/holdout.json` exists, settings + release id in JSON).
- `scripts/freeze_id.py`: LF-normalised sha256 of release files -> release id; weight revisions; eval mark hashes.
- `README.md` (163 lines): install, CLI/library, modes and tradeoffs with dev numbers, limitations, scoring, disputes, frozen settings, release id, holdout command.
- Tests: +8 mode, +6 CLI (`tests/test_cli.py`), +3 scorer (mode naming, holdout end-to-end on tmp fixture, CRLF-insensitive hash).
Verified (by Claude, own commands):
- pytest 56 passed; ruff clean; LF everywhere.
- Same input, all modes (Holcim whole + p60-70): schema keys identical, ids T1..Tn, found_by single-valued per mode, bookmarks = tables, page selection respected; hybrid whole-PDF tables.json byte-identical to the previous output.
- pymupdf mode leaves `docling` unimported; docling mode calls find_tables 0 times.
- Uncached vs cached (temp cache, docling mode, Holcim p60-62): 14.5 s (model load + inference, writes cache + sidecar with heron hash) vs 0.1 s, identical output.
- Dev score per mode: hybrid run equals `task005_final.json` row by row.
Numbers (21 dev PDFs; visual P / visual R / audit R / overall R; scoring time):
- hybrid 70.7 / 84.5 / 95.1 / 90.7% (223/246), 256 s; docling 75.0 / 78.6 / 95.1 / 88.2%, 29 s; pymupdf 70.0 / 81.6 / 80.4 / 80.9%, 241 s.
- Frozen: hybrid, heron 8f39ad3c (heron-101 2e4993cf, egret-l fff417c7 selectable), find_tables lines+union, split 1.5/2.5/2, subsume 0.8/0.3, default threads. Release id 46021d1cf97c; eval marks LF sha256 fa3d69ce (visual), 3458cb02 (audit).
- Holdout command: `.venv/Scripts/python.exe scripts/score.py --holdout`, then `-m tablefinder` on both PDFs for annotated review (README). Plumbing checked on a Novartis fixture and in a test; both holdout PDF paths exist (not opened). First run will run Docling once (~5 min, no cache).
Problems (none blocking):
- Mode scores were produced under id 43685809d894. Only the scorer changed after that (the layout_model label for pymupdf mode); detect.py hash 074fb552 is unchanged.
- The dev scorer parses the whole visual marks file and drops holdout rows; freeze_id hashes the whole file. Neither shows or scores holdout content (same as since task 001).
- `git status`: eval/*.jsonl differ from HEAD by CRLF only; the release hash is LF-normalised.
Decisions needed: none. Freeze at 46021d1cf97c, then run the holdout once (phase 4).
Cost: Haiku x3 (modes; scorer/holdout/freeze id, in parallel; README + fix); Claude: mode scorings, uncached check, output checks.
