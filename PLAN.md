# climateTableFinder — plan

Goal: given one PDF, find **every table on every page** and write an **annotated copy** of the PDF
plus a machine-readable list. Small, fast, no LLM, works on unseen PDFs.

## Lessons from climateTask (C:/dev/climateTask)

1. **Docling's layout model is the best detector, PyMuPDF alone is not enough.** Spike on 238
   table values: Docling 97% inside a cell, PyMuPDF `find_tables` text 81%, lines 42%. Docling
   sees the page image, so it also finds tables printed as images.
2. **Docling was slow because of how it was called, not because of detection.** The default
   `DocumentConverter()` runs OCR + TableFormer (cell structure), one page per `convert()` call:
   17.9 s/page on CPU. We only need table boxes, so layout-only (no TableFormer, no OCR) over the
   whole document in one call should be much faster. Measured in phase 0, not assumed.
3. **Known box errors** (visual audit, 61 tables: 58 correct, 1 partial, 2 merged): two tables in
   one box (Google p91), a dropped column (NVIDIA p30), a ruled PyMuPDF grid running over several
   tables (fixed by cutting at the next heading), tables nobody boxed (Holcim p89 T2/T3), a chart
   taken for a table (Micron p36). The second detector is useful mainly to catch these.
4. **Measurement discipline worked:** mark tables blind (boxes hidden) before any comparison,
   freeze dev/holdout sets, score by IoU (>= 0.7 correct; partial / split / merged / missed /
   false), measure every rule change on all sets, no report-specific rules.
5. **Reusable ground truth exists:** `ghg_extract/eval/visual_inventory_marks.jsonl` (411 pages,
   4 PDFs, all tables with bbox and kind, blind) and `table_audit_marks.jsonl` (542 pages, 14 PDFs).
   We copy them read-only; PDFs stay in `climateTask/data/`.
6. **Bloat is the main risk:** climateTask grew to ~3.8k lines (run log 808, review page 633) and
   most pilots were later deleted. Here: target < ~500 lines of library code, no run-log system,
   no HTML app; the annotated PDF *is* the review screen.
7. **Cache:** Docling output cached on disk keyed by PDF SHA-256 + pipeline settings; never rerun.

## Output (per PDF)

- `out/<name>/annotated.pdf` — the original PDF with a rectangle and a label (`T3 · p12 · title`)
  on each table, colour by detector agreement (both / Docling only / PyMuPDF only). Each table is
  also a bookmark (PyMuPDF `set_toc`), so the viewer's side panel is a clickable table list.
- `out/<name>/tables.json` — `[{id, page, bbox, title, found_by}]`.

## Layout

```text
climateTableFinder/
  tablefinder/detect.py     Docling layout-only boxes (cached) + PyMuPDF find_tables(union), paired
  tablefinder/annotate.py   draw boxes and labels, write tables.json
  tablefinder/__main__.py   python -m tablefinder report.pdf [--pages 10-40]
  scripts/score.py          IoU scoring against eval marks
  eval/                     copied marks (read-only), dev/holdout split
  tests/
```

## Phases (decided by the user + Codex; executed by Claude through low-cost subagents)

| # | Phase | Acceptance | Status |
|---|---|---|---|
| 0 | Speed + recall spike on 2 marked PDFs (Holcim, Novartis): Docling default vs layout-only vs layout+OCR, PyMuPDF lines/text | s/page and table recall per option in a short note; detector choice decided with the user | done 2026-12-07 (`spike/phase0.md`, `phase0b.md`, `survey.md`) |
| 1 | Skeleton: venv, git, CLAUDE.md, `detect` + `annotate` + CLI | one PDF in, annotated PDF + JSON out; tests + ruff clean | done 2026-12-07 (Holcim: 43 tables, cached Docling; 9 tests, ruff clean) |
| 2 | `score.py` + baseline on dev set | per-PDF baseline and evidence-based recommendation for phase 3 | done (handoff/report-001.md); visual recall 78.6%, precision 69.8%; audit recall 96.4%, Intel/Microsoft unscored (PDF mismatch) |
| 3 | General fixes for measured errors on dev | each fix measured on all dev sets, no regression | done. Accepted the stacked-table split (002) and the filter for redundant enclosing PyMuPDF boxes (005). Kept heron as default after timing (003, 005). Rejected the column veto (004) and borderless alignment proposals (005). |
| 4 | Holdout run once with frozen rules and README | numbers reported as measured | done 2026-12-09 (handoff/report-007.md). Frozen hybrid 46021d1cf97c found 228/242 tables with 33 false positives. Recall 94.2% and precision 87.4% fell short of the targets. |

Targets (to confirm after phase 0): recall >= 95% of marked tables (IoU >= 0.5), precision >= 90%,
a 200-page report in a few minutes on CPU.

## Decisions (2026-12-07, with the user)

1. Tables of contents, GRI indexes and text laid out in columns count as tables; charts do not.
   A `kind` label may come later, only if detection scores do not drop.
2. Output: annotated PDF + `tables.json`; no HTML app.
3. Own venv `.venv`, same pinned versions as climateTask.
4. GPU: revisit only if phase 0 speed is not enough (torch is CPU-only today).

## Decisions after phase 0 (2026-12-07, with the user)

1. Detector: Docling layout-only (no OCR, no TableFormer, whole document in one call), measured
   1.3 s/page, recall@0.5 72% (75/104) on Holcim + Novartis; the default pipeline finds the same
   tables 5x slower, OCR adds no boxes. Second detector: PyMuPDF `find_tables(strategy="lines")`.
2. Targets kept: recall >= 95%, precision >= 90%; the gap (merged stacked tables, two-column text
   tables, unboxed tables, partial boxes) is phase 3 work.
3. GPU: not now (200 pages ~4-5 min on CPU).
4. Second detector changed after `spike/phase0b.md`: PyMuPDF
   `find_tables(strategy="lines", union=True)` with `import pymupdf.layout` (layout model ships in
   PyMuPDF 2.1, no new dependency). Recall@0.5: Docling 76, PyMuPDF union 80, both 89 of 104.
5. Docling layout model variants (heron-101, egret-m/l/x) are measured in phase 3 with
   `scripts/score.py` on all dev sets, not in a separate spike. Survey: `spike/survey.md`.
6. Licence: PyMuPDF is AGPL-3.0 (or Artifex commercial); fine while the repo is open source.
7. Workflow: the user and Codex decide; Claude executes through low-cost subagents and
   verifies. Tasks and reports are files in `handoff/` (`task-NNN.md` -> `report-NNN.md`);
   cmux messages between the agents are one-line pointers only.

## Overnight execution (2026-12-09)

The user delegated in-scope decisions through release. Tasks 005–007 are complete.

- Dev (report-005): matching Intel and Microsoft inputs restored, 21 PDFs scored. The enclosing-box filter removed five visual false positives without losing a true positive on any PDF. Final visual precision 70.7%, recall 84.5%. Audit recall 95.1% (136/143).
- Release (report-006): hybrid is the default. Docling-only and PyMuPDF-only run through the CLI and library. All three modes passed output checks. The release uses heron revision 8f39ad3c and default CPU threads.
- Holdout (report-007): the frozen release scored both reports once, with no exclusions. Rio Tinto found 15/15 with no false positives. Volvo found 213/227 with 33 false positives. Across both, 202/242 met the stricter IoU 0.7 threshold. Cold scoring took 424 s for 238 pages, including 385 s for Volvo's 220 pages.
- Release checks: CLI predictions matched the scored boxes on both reports. Annotated PDFs opened, bookmarks matched the detection counts, 56 tests passed and ruff was clean. README records commands, mode tradeoffs and measured limitations.
- Remaining quality gaps include extra detections, partial boxes, over-splitting and borderless text tables. Further tuning requires a new dev cycle and an independent holdout for a fresh final evaluation.

The user accepted the measured quality for this release. The verified single-detector modes meet the remaining feature request. The user requested publication of this release to https://github.com/gorkenvm/PdfTableFinder and https://github.com/climate-accountability-api/PdfTableFinder (task 008); both default branches carry the same release commit.

## Sets

- dev: Holcim, Novartis (full, `visual_inventory_marks`) + marked pages of the
  `table_audit_marks` PDFs, except Rio Tinto and Volvo Group (holdout).
- holdout: Rio Tinto, Volvo Group (full, `visual_inventory_marks`); run once at phase 4.
