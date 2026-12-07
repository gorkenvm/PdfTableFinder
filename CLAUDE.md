# climateTableFinder

Given one PDF, find every table on every page and write an annotated copy of the PDF plus
`tables.json`. No LLM. Plan, phases and decisions: `PLAN.md` (keep its phase table current).

## Roles
- The user and the main agent are joint project managers: decisions are taken together, the
  main agent proposes with a recommendation, the user decides.
- The main agent does not write the phase code. It briefs a low-cost subagent (Haiku first,
  Sonnet if Haiku falls short), then verifies the result itself with its own commands (tests,
  ruff, acceptance numbers, a look at the annotated PDF), never by trusting the agent's report.
- Briefs are short: goal, acceptance, files to touch, "follow CLAUDE.md". No restating rules.
- Chat replies to the user in Turkish. Code, comments, docs and reports in English.

## Rules
- One phase / task at a time. Do not widen scope; note ideas in PLAN.md under the phase.
- Write only what the acceptance needs: no base classes, abstractions, unused parameters,
  "for later" code or speculative config. Library code target: under ~500 lines in total.
- One module = one `.py` file in `tablefinder/`. Prefer a library to hand-written code.
  No new dependency without asking the user.
- No HTML app, no run-log system: the annotated PDF is the review screen.
- Every table counts, including tables of contents, GRI/content indexes and text laid out in
  rows and columns; tables printed as images count too. Charts and plain paragraphs do not.
  A `kind` label may be added later, but it never removes or changes a box: detection is
  scored with and without it and must not drop.
- Fix a miss with a general rule, never a page-, company- or report-specific one. Measure each
  change on every dev set (`scripts/score.py`) before and after; report gains and losses.
- Never edit files in `eval/` (copied blind marks). The holdout set is run once, with frozen
  rules, at the end.

## Technical
- Python: `C:\dev\climateTableFinder\.venv\Scripts\python.exe` (Python 3.12; pinned versions in
  `requirements.txt`, same as climateTask: docling 2.151.1, pymupdf 2.1, pytest, ruff).
  Run everything from the repo root, e.g. `.venv/Scripts/python.exe -m pytest -q`.
- Detection: Docling layout model for table boxes (no TableFormer, no OCR unless phase 0 decides
  otherwise), whole document in one call; PyMuPDF `find_tables` as the second detector.
  Coordinates in PDF points, origin top-left, `bbox = [x0, y0, x1, y1]`.
- Docling output is cached on disk under `cache/<pdf-sha12>/`, keyed also by pipeline settings.
  Never rerun Docling when a valid cache exists.
- PDFs are not copied: they live in `C:/dev/climateTask/data/reports/<company>/` (not in Git).
  Mapping report id -> PDF path: `config/reports.yaml`.
- Eval marks (copied from climateTask, read-only):
  `eval/visual_inventory_marks.jsonl` — every page of 4 PDFs, all tables with bbox and kind;
  `eval/table_audit_marks.jsonl` — selected pages of 23 PDFs; score only the marked pages.
  Scoring: IoU >= 0.5 found, >= 0.7 correct; also partial, split, merged, missed, false.
- Tests: `python -m pytest -q`; lint: `python -m ruff check .`. Both clean before a phase is
  reported done. Print summaries, never full outputs or PDF text dumps.
- Outputs go to `out/<name>/` (not in Git). Never commit PDFs, caches, outputs or API keys.
- Commit only when the user asks. Remote: `origin` = https://github.com/gorkenvm/PdfTableFinder
  (branch `main`). `.gitignore` keeps out `.venv/`, `cache/`, `out/`, `*.pdf`, `*.log`.
