# climateTableFinder

Given one PDF, find every table on every page. Output: an annotated copy of the PDF and a
`tables.json`. No LLM, no OCR, no HTML app: the annotated PDF is the review screen.

What counts as a table: tables of contents, GRI and content indexes, text laid out in rows and
columns, and tables printed as images. Charts and plain paragraphs do not count.

## Installation

Python 3.12, a virtual environment in the repo folder, then:

```text
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Pinned versions: docling 2.151.1, docling-core 2.108.0, pymupdf 2.1, PyYAML 6.0.4, pytest 9.2.0,
ruff 0.17.6.

- The first Docling run downloads the layout weights (heron by default) from Hugging Face. Later
  runs use the local Hugging Face cache.
- PDFs are not in this repo. The dev and holdout PDFs live in `C:/dev/climateTask/data/reports/` (Intel and Microsoft in `C:/dev/climateSmallTasks/data/raw/`);
  the mapping from report id to file is `config/reports.yaml`.
- WSL: the venv is a Windows environment. From WSL call `.venv/Scripts/python.exe` and pass
  Windows paths such as `C:/dev/...`.

## Usage

```text
.venv/Scripts/python.exe -m tablefinder report.pdf [--pages A-B] [--mode hybrid|docling|pymupdf]
                         [--layout-model heron-101|egret-large] [--out DIR]
```

- `--pages A-B`: 1-based, inclusive. Docling runs on the range only, or reads the whole-document
  cache when it exists.
- `--mode`: `hybrid` (default), `docling` or `pymupdf`. Only the selected detector runs.
- `--layout-model`: Docling layout model, default heron. Not allowed with `--mode pymupdf`.
- `--out`: default `out/<pdf stem>` (hybrid) or `out/<pdf stem>-<mode>`.

Output folder:

- `annotated.pdf`: rectangle and label (`T3 · p12 · title`) per table; green both, blue Docling
  only, orange PyMuPDF only. Bookmarks: one per page with tables, one per table.
- `tables.json`: a list in reading order:

Example (values made up for illustration):

```json
[{"id": "T1", "page": 1, "bbox": [56.7, 120.3, 540.0, 410.2],
  "title": "Table 1: Scope 1 and 2 emissions", "found_by": "both"}]
```

`bbox` is `[x0, y0, x1, y1]` in PDF points, origin top-left. `found_by` is `both`, `docling` or
`pymupdf`. `title` may be empty.

Library:

```python
from tablefinder.detect import detect

tables = detect(pdf, page_range=None, layout_model=None, pages=None, mode="hybrid")
```

`page_range` is `(first, last)`, 1-based; `pages` limits the PyMuPDF detector (used by the scorer).

Cache: Docling output lives in `cache/<pdf-sha12>/`, one file per layout model and page range.
Each model has a `*.model.json` sidecar (repo id and weight revision); a model whose sidecar does
not match raises an error instead of reusing the cache.

## Examples

Dev PDF: Holcim climate report 2024 (94 pages, Docling cache present). Times are measured on
this machine.

```text
.venv/Scripts/python.exe -m tablefinder C:/dev/climateTask/data/reports/holcim/holcim_climate_report_2024.pdf
.venv/Scripts/python.exe -m tablefinder C:/dev/climateTask/data/reports/holcim/holcim_climate_report_2024.pdf --mode docling
.venv/Scripts/python.exe -m tablefinder C:/dev/climateTask/data/reports/holcim/holcim_climate_report_2024.pdf --mode pymupdf
.venv/Scripts/python.exe -m tablefinder C:/dev/climateTask/data/reports/holcim/holcim_climate_report_2024.pdf --pages 60-70
```

- Default (hybrid): 45 tables (both 28, docling 7, pymupdf 10), 32.8 s, `out/holcim_climate_report_2024/`.
- `--mode docling`: 35 tables, 4.4 s, `out/holcim_climate_report_2024-docling/`.
- `--mode pymupdf`: 48 tables, 30.2 s, `out/holcim_climate_report_2024-pymupdf/`.
- `--pages 60-70` (hybrid): 14 tables, 8.6 s.

## Modes and tradeoffs

Measured on the dev sets (21 PDFs, IoU >= 0.5; see Evaluation below):

| Mode | Visual P | Visual R | Audit R | Overall R | Scoring time (dev) |
|---|---|---|---|---|---|
| hybrid (default) | 70.7% | 84.5% | 95.1% | 90.7% (223/246) | 256 s |
| docling | 75.0% | 78.6% | 95.1% | 88.2% (217/246) | 29 s |
| pymupdf | 70.0% | 81.6% | 80.4% | 80.9% (199/246) | 241 s |

- **hybrid**: Docling layout boxes paired with PyMuPDF `find_tables` boxes per page. Best recall.
  Speed (Holcim + Novartis, 169 pages, 8-core CPU): Docling heron 1.19 s/page, PyMuPDF 0.37 s/page.
- **docling**: layout model only. Highest visual precision of the three; same audit recall as
  hybrid (95.1%).
- **pymupdf**: `find_tables` only, no Docling import. Lowest audit and overall recall.
- **Layout models** (`--layout-model`): heron-101 gives +6 true positives on dev at about
  3.2 s/page; egret-large +2 true positives, more merged tables. Heron is the default.

## Practical limits

When to pick each mode:

- **hybrid** (default): best recall.
- **docling**: fewest false positives, fastest when cached. Misses ruled grids the layout model
  does not see.
- **pymupdf**: no model download. Weakest on the audit set (80.4% recall); ruled tables only.

Other limits:

- The first run downloads the heron weights and is slower; later runs use the cache.
- Hybrid on CPU: about 1.6-1.8 s/page.
- Scanned PDFs: no OCR. Image-only tables are found only as boxes by Docling's layout model.
- Remaining errors: diagrams and legends as tables; over-split tables; missed borderless text
  tables; empty titles (12 of 246 on Volvo, 6 of 45 on Holcim).

## Known dev limitations

From the phase 3 report (`handoff/report-005.md`), dev sets: overall recall 90.7% (223/246),
visual precision 70.7% (79.1% with the disputes file). Gaps: diagrams, legends and navigation
bars as false positives; borderless text tables, an image-only table and two-column text missed.

## Evaluation

`scripts/score.py` scores `detect` against the marks in `eval/` (read-only):

```text
.venv/Scripts/python.exe scripts/score.py [--reports holcim,novartis] [--mode hybrid|docling|pymupdf]
    [--layout-model heron-101|egret-large] [--disputes config/mark_disputes.yaml]
    [--audit-pages] [--out NAME]
```

Writes `out/score/<name>.json` and `.md`. `--audit-pages` adds per-page boxes, matches, FN and FP.

Sets: `visual` (Holcim, Novartis; every page marked, so precision and FP are reported) and
`audit` (marked pages of the other dev PDFs; recall only). Rio Tinto and Volvo Group are the
holdout and are never in the dev sets.

Rules: per page, pairs with IoU >= 0.5 are matched greedily, one-to-one; IoU >= 0.7 counts as
correct. Each unmatched mark is one FN, in the first category that holds: `split`, `merged`,
`partial` (some overlap), `missed`. Unmatched detections are FP.

Disputes: `config/mark_disputes.yaml` lists 5 Novartis pages (contents pages and a glossary)
where the marks show no table but the page does, checked by eye. `--disputes` drops detections
at least 50% inside those regions before scoring. Recall is unchanged. The marks are never edited.

## Frozen release settings

- Mode: hybrid.
- Docling: layout only (no OCR, no TableFormer), whole document in one call, default threads.
- Layout model: heron, repo `docling-project/docling-layout-heron`, revision
  `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8`. Alternatives: heron-101
  `2e4993cf6bb211112084a2f80938f26138008917`, egret-large
  `fff417c78abd6bab338c87706c95a8d79dc68f1e`.
- PyMuPDF: `find_tables(strategy="lines", union=True)` with `import pymupdf.layout`.
- Split of stacked tables: `STACK_GAP` 1.5, `STACK_RATIO` 2.5, `STACK_ROWS` 2.
- Subsumption of PyMuPDF-only boxes: `SUBSUME_INSIDE` 0.8, `SUBSUME_AREA` 0.3.
- Matching: `IOU_MIN` 0.5, `CONTAINED_MIN` 0.8.

Release id: 46021d1cf97c

The id is a 12-char hash of the release files (`tablefinder/*.py`, `scripts/score.py`, config
files, `requirements.txt`; CRLF read as LF). `.venv/Scripts/python.exe scripts/freeze_id.py` prints
it with the per-file hashes, the model revisions and the hashes of the eval marks.

## Holdout results (phase 4, run once, release 46021d1cf97c)

Rio Tinto and Volvo Group are the holdout. Frozen hybrid, heron layout model (revision
`8f39ad3c0b4c58e9c2d2c84a38465abf757272d8`), default settings, no disputes file.

- Command: `.venv/Scripts/python.exe scripts/score.py --holdout`, run 2026-12-09.
- Elapsed: 424 s for 238 pages, cold (Docling not cached, includes model load).
- Exclusions: none. Duplicate mark rows collapsed: 2 (last row kept).
- The dev numbers above are unchanged. Nothing was tuned on the holdout; the rules were frozen
  before it was opened.

| Report (pages) | Refs | Dets | TP | FP | FN | P | R | Correct@0.7 | Partial/split/merged/missed |
|---|---|---|---|---|---|---|---|---|---|
| Rio Tinto (18) | 15 | 15 | 15 | 0 | 0 | 100.0% | 100.0% | 15 | 0/0/0/0 |
| Volvo Group (220) | 227 | 246 | 213 | 33 | 14 | 86.6% | 93.8% | 187 | 8/2/2/2 |
| Pooled (238) | 242 | 261 | 228 | 33 | 14 | 87.4% | 94.2% | 202 (83.5%) | 8/2/2/2 |

Targets:

- Recall >= 95%: not met (pooled 94.2%, Volvo 93.8%).
- Precision >= 90%: not met (pooled 87.4%, Volvo 86.6%).
- Speed ("a few minutes"): only roughly met. Volvo Group (220 pages) took about 6.4 min cold
  (385 s, including Docling) and 131 s with Docling cached.

Errors: false positives by detector are both 14, PyMuPDF only 12, Docling only 7 (33 in total).
Example: Volvo p9, a segment table over-split by the stacked-table rule; its last row is cut off.

Artifacts:

- `out/score/holdout.json`: per-page audit (marks, detections with `found_by`, matches with IoU,
  FN categories, FP). `out/score/holdout.md`, `out/score/holdout_run.log`.
- `out/riotinto_2024_climate_scope123_report_addendum/{annotated.pdf,tables.json}`
- `out/volvo_group_annual_report_2024/{annotated.pdf,tables.json}`

`scripts/score.py --holdout` refuses to re-run if `out/score/holdout.json` exists.

