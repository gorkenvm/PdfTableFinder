# Survey: open-source table detection (2026-12-07)

Web research by a subagent (8 searches, no full pages read, nothing measured on our marks).
Numbers are published figures; "unverified" items need checking before use.

| Tool | Detects | Licence | Published quality | Notes |
|---|---|---|---|---|
| Docling layout: heron (default), heron-101, egret-m/l/x | table + 16 DocLayNet classes | MIT code, Apache-2.0 weights | heron-101 mAP 0.780 canonical-DocLayNet; heron 0.699 DocLayNet ([arXiv 2509.11720](https://arxiv.org/abs/2509.11720)); no per-class table AP | installed; models selectable via `LayoutOptions.model_spec` (checked in docling 2.151.1) |
| Table Transformer (TATR) detection | table only | MIT | PubTables-1M AP50 0.995 (scientific papers) | domain gap to corporate reports; repo mostly frozen |
| PaddleOCR PP-DocLayout_plus-L | 20 classes incl. table | Apache-2.0 | 83.2 mAP@0.5 overall ([HF](https://huggingface.co/PaddlePaddle/PP-DocLayout_plus-L)); 634 ms/page CPU | needs paddlepaddle (heavy; Windows/Py3.12 unverified) |
| PicoDet_layout_1x_table | table only | Apache-2.0 | 97.5 mAP on Paddle's own set; 28 ms/page | tiny, cheap extra detector; same paddle dependency |
| MinerU pipeline / DocLayout-YOLO | layout incl. table | licence unclear (AGPL history) | DocLayout-YOLO 79.7 mAP DocLayNet ([arXiv 2410.12628](https://arxiv.org/abs/2410.12628)) | heavy install, licence risk |
| Surya / Marker | layout incl. table | weights under restricted RAIL-M | unpublished | commercial licence needed: skip |
| Unstructured (YOLOX), LayoutParser | layout | Apache-2.0 | old or unpublished | skip (no clear gain / unmaintained) |
| img2table | ruled-line tables on images/PDF | MIT | none | possible help for image tables |
| Camelot / pdfplumber / Tabula | text-layer lattice/stream | MIT | none | redundant with PyMuPDF `find_tables` |

Shortlist (subagent ranking):
1. Docling model swap (heron-101, egret-m/l/x): no new dependency, same cache keying.
2. PP-DocLayout_plus-L as a second model with different errors (new dependency: ask first).
3. Text-layer post-processing on Docling boxes: split stacked tables at gaps/rules/captions,
   find two-column text tables by repeated x-alignment over >= 3 rows (phase 3 candidates).
4. MinerU as a measurement only (separate venv, licence first).
5. TATR as a second opinion (low expectation on corporate layouts).
