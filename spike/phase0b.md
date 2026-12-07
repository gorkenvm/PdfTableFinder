# Phase 0b spike: PyMuPDF options as second detector

Script: `spike/phase0b.py` (throwaway). Same marks, pages (marked pages only) and greedy matching as phase 0. Docling layout boxes read from the phase-0 cache (not rerun). PyMuPDF 2.1 options run in `.venv`; PyMuPDF 2.2 + `pymupdf-layout` options run in a separate venv (`scratchpad/venv-pml`), not in `.venv`.

| PDF | option | s/page | pred boxes | marked | R@0.5 | R@0.7 | P@0.5 |
|---|---|---|---|---|---|---|---|
| holcim | docling_layout (cached) | 1.25 | 33 | 43 | 65.1% | 62.8% | 84.8% |
| holcim | pymupdf_lines (2.1) | 0.25 | 22 | 43 | 39.5% | 37.2% | 77.3% |
| holcim | pymupdf_lines_strict (2.1) | 0.25 | 22 | 43 | 39.5% | 37.2% | 77.3% |
| holcim | pml_layout_tables (2.2) | 0.23 | 22 | 43 | 39.5% | 37.2% | 77.3% |
| holcim | pml_find_tables_lines (2.2) | 0.26 | 22 | 43 | 39.5% | 37.2% | 77.3% |
| holcim | pml_find_tables_union (2.2) | 0.29 | 47 | 43 | 83.7% | 79.1% | 76.6% |
| novartis | docling_layout (cached) | 1.38 | 63 | 61 | 77.0% | 72.1% | 74.6% |
| novartis | pymupdf_lines (2.1) | 0.48 | 59 | 61 | 63.9% | 55.7% | 66.1% |
| novartis | pymupdf_lines_strict (2.1) | 0.45 | 59 | 61 | 63.9% | 55.7% | 66.1% |
| novartis | pml_layout_tables (2.2) | 0.32 | 62 | 61 | 65.6% | 59.0% | 64.5% |
| novartis | pml_find_tables_lines (2.2) | 0.45 | 59 | 61 | 63.9% | 55.7% | 66.1% |
| novartis | pml_find_tables_union (2.2) | 0.45 | 66 | 61 | 77.0% | 72.1% | 71.2% |

Union with Docling layout boxes (per PDF; overall = both PDFs, 104 marked tables):

| option | Holcim R@0.5 | Novartis R@0.5 | overall R@0.5 | overall R@0.7 | overall P@0.5 | Docling misses found (of 28) |
|---|---|---|---|---|---|---|
| docling_layout alone | 65.1% | 77.0% | 72.1% (75/104) | 68.3% | 78.1% | 0 |
| + pymupdf_lines (2.1) | 69.8% | 78.7% | 75.0% (78/104) | 71.2% | 44.1% | 2 |
| + pml_layout_tables (2.2) | 69.8% | 78.7% | 75.0% (78/104) | 71.2% | 43.3% | 2 |
| + pml_find_tables_union (2.2) | 88.4% | 88.5% | 88.5% (92/104) | 84.6% | 44.0% | 16 (9 Holcim, 7 Novartis) |

Observations:
- `pml_find_tables_union` is the only option that adds real recall: union with Docling gives 92/104 (88.5%) vs 75/104 for Docling alone; it finds 16 of the 28 Docling misses. The plain lines option, the strict lines option and the layout table boxes add only 3 boxes-worth of recall (78/104).
- `lines_strict` is identical to `lines` on both PDFs (same counts, same recall). `find_tables(strategy="lines")` in pymupdf 2.2 with the default `use_layout=True` gives the same boxes as 2.1 `lines`; the layout gate changed nothing here (not investigated why).
- The union precision is low (44% overall) because the prediction lists are concatenated, not de-duplicated. Precision of the union is therefore not a fair measure of a real merge; the recall gain is the signal. The union is 113 boxes alone vs 81 for lines and 96 for Docling, so a real merge would need a containment or IoU rule.
- Speed: PyMuPDF options are 0.2-0.5 s/page; the layout-model table boxes take 0.23-0.32 s/page after model load (load is excluded from timing because the import happens before the timer). Docling layout is 1.25-1.38 s/page (cached timing; includes its pipeline init).
- Remaining misses after the best union: 12 of 104. Which tables they are was not checked in this spike.

## pymupdf-layout install (scratch venv, `py -3.12`)

- Installed: `pymupdf-layout 2.2`, `pymupdf 2.2` (the .venv pin is 2.1), `pymupdf4llm 2.2`.
- Dependencies pulled in: `pymupdf==2.2`, `pymupdf4llm==2.2` (a hard requirement of pymupdf-layout), and through pymupdf4llm: `onnxruntime 1.32.0`, `numpy 2.5.5`, `networkx 3.7`, `protobuf 7.36.2`, `psutil`, `pyyaml`, `tabulate`, `flatbuffers`, `packaging`.
- Install size (site-packages total): about 252 MB. Largest: `pymupdf` 105 MB (including the ONNX model files under `pymupdf/layout/resources`, 49 MB), `onnxruntime` 54 MB, `numpy` 35 MB, `networkx` 19 MB.
- Licence: PyMuPDF 2.2 is "Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License" (METADATA). The AGPL-3.0 applies unless a commercial licence is bought. This is a licence question for the user before any use in library code.
- Hook: importing `pymupdf.layout` activates the analyzer; `page.get_layout()` fills `page.layout_information` with `[x0, y0, x1, y1, class]` (top-left origin, class `table` for table boxes). `find_tables` uses the layout by default (`use_layout=True`) and has an opt-in `union=True`.
- Not used: `pymupdf4llm` markdown output (only needed as the dependency).

## Not working / caveats

- Holcim and Novartis only; 2 PDFs, 104 marked tables, so differences of a few boxes are noise.
- The layout venv's first `pip install` attempt appeared to do nothing (quiet output, empty package list); a second plain install succeeded and is the one measured.
- The union rule is "concatenate"; no de-duplication was tried.

## Verification (main agent, own script, project .venv with PyMuPDF 2.1)

- `pymupdf-layout` 2.2 is an empty shim: the layout model ships inside PyMuPDF 2.x. In the project
  `.venv` (PyMuPDF 2.1, onnxruntime already present via Docling) `import pymupdf.layout` works, so
  `find_tables(strategy="lines", union=True)` needs no new dependency and no version change.
- Recall@0.5 ("any box with IoU >= 0.5", 104 marked tables): Docling layout 76, PyMuPDF
  lines+union 80 (0.30-0.46 s/page), both together 89 (86%). The subagent's 2.2 numbers are a few
  boxes higher (83 / 92); the conclusion is the same: the two detectors miss different tables.
- Licence: PyMuPDF (2.1 and 2.2) is AGPL-3.0 or Artifex commercial; this applies to the project
  already, independent of the layout feature.
