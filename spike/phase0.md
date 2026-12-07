# Phase 0 spike: detector speed and recall

Script: `spike/phase0.py` (throwaway). Marks: `eval/visual_inventory_marks.jsonl`. Matching: greedy one-to-one by IoU; recall at IoU >= 0.5 and 0.7, precision at 0.5. Pages scored: marked pages only (Docling default: 10 sampled pages with marked tables per PDF).

| PDF | option | s/page | pred boxes | marked | recall@0.5 | recall@0.7 | precision@0.5 | timed on |
|---|---|---|---|---|---|---|---|---|
| holcim | docling_default (OCR + TableFormer) | 7.51 | 13 | 16 | 75.0% | 75.0% | 92.3% | 10 pages |
| holcim | docling_layout | 1.25 | 33 | 43 | 65.1% | 62.8% | 84.8% | 94 pages |
| holcim | docling_layout_ocr | 2.86 | 33 | 43 | 65.1% | 62.8% | 84.8% | 94 pages |
| holcim | pymupdf_lines | 0.28 | 22 | 43 | 39.5% | 37.2% | 77.3% | 94 pages |
| holcim | pymupdf_text | 0.28 | 22 | 43 | 37.2% | 34.9% | 72.7% | 94 pages |
| novartis | docling_default (OCR + TableFormer) | 6.51 | 12 | 14 | 85.7% | 85.7% | 100.0% | 10 pages |
| novartis | docling_layout | 1.38 | 63 | 61 | 77.0% | 72.1% | 74.6% | 75 pages |
| novartis | docling_layout_ocr | 1.98 | 63 | 61 | 77.0% | 72.1% | 74.6% | 75 pages |
| novartis | pymupdf_lines | 0.46 | 59 | 61 | 63.9% | 55.7% | 66.1% | 75 pages |
| novartis | pymupdf_text | 0.49 | 59 | 61 | 63.9% | 57.4% | 66.1% | 75 pages |

Observations:
- Layout-only yields table items (33 Holcim, 63 Novartis), each with a single placeholder cell, so it gives boxes but no structure. Docling default is about 5x slower per page than layout-only; OCR adds time but not table boxes (layout+OCR has the same boxes).
- Per-page seconds for the Docling runs include pipeline initialisation (default: first sampled page; layout: the single whole-document call), so they overstate steady-state speed somewhat. Model download was done before timing.
- Mark/PDF mismatch: Holcim marks list pages 9 and 73 twice (tables merged; the first version of the script overwrote them and was fixed before the final numbers). No marks beyond the 94-page PDF, no boxes outside page rectangles, all marked pages have a text layer.
- Recall at 0.5 is 65-77% for the layout models and 37-64% for PyMuPDF; the drop from 0.5 to 0.7 is small for Docling (cause not checked). The default sample is small (14-16 marked tables), so its numbers are rough.
- Timing: first full run 921 s including Docling conversions; cached rerun 127 s (scoring only).

## Verification (main agent, own scripts)

- Same sample pages, default vs layout-only: Holcim 13/16 vs 13/16, Novartis 12/14 vs 12/14.
  The default pipeline finds no more tables; its higher table numbers come from the easier sample.
- Recall@0.5 on all marked pages: Docling layout 75/104 (72%); + `document_index` items 76/104;
  union with PyMuPDF lines 78/104 (75%). PyMuPDF adds little recall on these two PDFs.
- Miss causes: (a) stacked tables merged into one Docling box (Novartis p62: 4 tables, 1 box);
  (b) two-column text tables ("Description / Our response", Holcim p68-80) read as text by
  Docling and missed by PyMuPDF; (c) Holcim p89 tables nobody boxed (known); (d) partial boxes
  (Novartis index pages 70, IoU 0.43-0.47).
