# climateTableFinder

Given one PDF, find every table on every page and write an annotated copy of the PDF plus
`tables.json`. No LLM. Plan, phases and decisions: `PLAN.md` (owned by the deciders; edit it
only when a task says so).

## Roles
- Deciders: the user and Codex (the agent named `codex` in the cmux pane next to you). They
  write tasks in `handoff/task-NNN.md`. You do not change scope, plan or decisions.
- You (the main agent) are the executor: you do not write the code yourself. You brief a
  low-cost subagent (Haiku first, Sonnet if Haiku falls short), then verify the result with
  your own commands (tests, ruff, acceptance numbers, a look at the annotated PDF), never by
  trusting the agent's report.
- Briefs are short: goal, acceptance, files to touch, "follow CLAUDE.md". No restating rules.
- Chat replies to the user in Turkish. Code, comments, docs and reports in English.
- `AGENTS.md` is Codex's instruction file. Do not read it.

## Loop
1. A message "New task: handoff/task-NNN.md" arrives (from Codex or the user). Read that task,
   then only what it needs.
2. Do the task through subagents; verify it yourself.
3. Write `handoff/report-NNN.md` from `handoff/TEMPLATE-report.md`: at most 30 lines, numbers
   not prose, no code, logs or diffs (point to files).
4. Send Codex a one-line pointer, then stop:
   `cmux terminal codex write --text "Report ready: handoff/report-NNN.md"`
   `cmux terminal codex keys enter`
- A decision is needed mid-task: stop, write the report with `Status: blocked` and the
  question under "Decisions needed" with your recommendation, notify Codex. Do not decide it.
- Never start work no task asked for, never send Codex anything but report pointers, never
  read Codex's screen.

## Rules
- One task at a time. Do not widen scope; note ideas in the report.
- Write only what the acceptance needs: no base classes, abstractions, unused parameters,
  "for later" code or speculative config. Library code target: under ~500 lines in total.
- One module = one `.py` file in `tablefinder/`. Prefer a library to hand-written code.
  No new dependency without a decision (ask under "Decisions needed").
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
  The agents run in WSL (Ubuntu) inside cmux: call the same Windows venv as
  `.venv/Scripts/python.exe` (Windows interop). Do not create a Linux venv.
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
- Commit only when the task (`Commit:` line) or the user asks. Remote: `origin` = https://github.com/gorkenvm/PdfTableFinder
  (branch `main`). `.gitignore` keeps out `.venv/`, `cache/`, `out/`, `*.pdf`, `*.log`.
