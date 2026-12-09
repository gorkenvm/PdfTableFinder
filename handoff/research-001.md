# research-001: next table-detection approaches (2026-12-07)

Published = numbers from the cited source, NOT ours. Ours = phase 0/0b (Holcim+Novartis, 104 tables). "unverified" = not confirmed in a primary source I could open. No installs/downloads were done; nothing was run.

## Annotation definitions that matter (primary)
- DocLayNet (Docling heron/egret training base, 32% Financial Reports, human boxes): the paper says "invisible" tables used only to align text are annotated as Text, not Table [DocLayNet paper](https://arxiv.org/abs/2206.01062). So borderless two-column text tables and likely many TOCs are labelled Text by design; heron/egret have a separate "Document Index" class (17-class canonical set) which we already keep. Labeling guide text not readable by me: unverified.
- OmniDocBench: Table = "content organized in table form, usually includes borders or a clear structure"; frame types Full/Omission-line/Three-line/No-frame; TOC not mentioned [paper](https://arxiv.org/html/2412.07626v2).
- PubTables-1M (TATR): scientific articles only [arXiv](https://arxiv.org/abs/2110.00061). PP-DocLayout: no TOC/content class [HF card](https://huggingface.co/PaddlePaddle/PP-DocLayout_plus-L).
- Consequence: no off-the-shelf learned detector is trained on our definition (TOCs, text-in-columns = table). Learned models help boundaries/stacking/images; geometry or a rule layer is needed for definition gaps.

## Comparison
| # | Approach | Published quality (source) | Domain | CPU/page | Integration | Deps (installed?) | Licence code / weights | Addresses |
|---|---|---|---|---|---|---|---|---|
| A | Docling heron-101 | canonical-DocLayNet mAP .780 vs heron .776 (Table 3, [arXiv 2509.11720](https://arxiv.org/abs/2509.11720)); no Table-only AP | DocLayNet incl. financial | 0.99 s (EPYC 4 thr, batch 32) vs heron 0.64 | one-line `model_spec` swap (spec exists in 2.151.1); cache key already per setting | installed; weights NOT in HF cache (only heron, heron-onnx) | MIT / Apache-2.0 [HF](https://huggingface.co/docling-project/docling-layout-heron-101) | partial boxes, maybe stacking; same definition gap |
| B | Docling egret-m/l/x | canonical mAP .765/.747/.753 (m/l/x) | same | 0.33 / 0.47 / 0.81 s | same swap | same; not cached | Apache-2.0 [HF](https://huggingface.co/docling-project/docling-layout-egret-xlarge) | different errors, 2-3x faster (egret-m) |
| C | Native geometry post-process on boxes: split at gaps/rules/captions; find aligned columns (>=3 rows) | none for corporate (unverified) | tunes to our definition | ~0.05-0.3 s est. (unverified) | PyMuPDF `get_text("words")`/drawings, own ~100 lines | none new (PyMuPDF installed) | AGPL (PyMuPDF, already accepted) | stacked-merged, two-col text, unboxed, ruled grid over several tables |
| D | pdfplumber `text` strategy / Camelot Stream (Nurminen text-edge areas) | none found: Nurminen thesis page blocked (unverified); Camelot docs describe method only [docs](https://camelot-py.readthedocs.io/en/latest/user/how-it-works.html) | text-layer only | small | redundant parts with PyMuPDF; Nurminen text-edge area logic reusable | pdfplumber/camelot NOT installed (new dep, ask) | MIT / n.a. | unboxed + two-col; high false-positive risk on prose columns. Ours: PyMuPDF text strategy = 37% Holcim (phase 0) |
| E | DocLayout-YOLO (DocStructBench) | DocLayNet mAP 79.7, D4LA 70.3 (repo, [arXiv 2410.12628](https://arxiv.org/abs/2410.12628)); OmniDocBench research-report page mAP 72.8 (avg 47.4, best of 6) [2412.07626](https://arxiv.org/html/2412.07626v2) | synthetic + mixed; not our definition | not published (unverified); ~20M params | needs `doclayout-yolo` (Ultralytics) or ONNX via RapidLayout | not installed; onnxruntime is | code AGPL-3.0; weights Apache-2.0 per [HF card](https://huggingface.co/juliozhao/DocLayout-YOLO-DocStructBench); RapidLayout code Apache-2.0 [repo](https://github.com/RapidAI/RapidLayout); ONNX weight licence unverified | independent errors, stacking, charts-vs-tables |
| F | PP-DocLayout_plus-L (RT-DETR-L) | 83.2 mAP@0.5 on own ~1k-image set, all classes ([HF](https://huggingface.co/PaddlePaddle/PP-DocLayout_plus-L)); no table AP; PicoDet table-only 97.5 on Paddle set | Chinese/English mixed, research reports | 634 ms CPU (survey; card gives none: unverified) | needs PaddlePaddle 3.0 (Py3.12/Windows unverified) or ONNX via RapidLayout | not installed | Apache-2.0 / Apache-2.0 | independent second learned view; heavy dep |
| G | TATR detection (DETR-R18) | PubTables-1M AP50 .995 [repo](https://github.com/microsoft/table-transformer) | scientific; v1.1-Fin trained on FinTabNet.c | ~0.5 s est. (unverified) | torch+transformers installed | installed | MIT / MIT; repo archived | low expected gain; clean ruled tables only |
| H | CascadeTabNet | claims cTDaR/TableBank SOTA, no numbers on page | scans/docs | n/a | MMDetection 1.2, torch 1.4: not installable | no | MIT / unverified | skip |
- Not examined in depth: FinTabNet (earnings reports; IBM DAX page deprecated, licence unverified), TableBank, cTDaR, M6Doc, D4LA: they supply training data only; fine-tuning on any of them needs labels in our definition. Our eval marks must never be training data.

## Ranked experiments (expected effect on our known failures)
1. C: geometry rules on existing boxes (split stacked tables; promote aligned-column text blocks; cut ruled grids at captions). Zero deps, targets 4 of 5 failures, our 12 remaining misses + Novartis p62 stack. Expect +5-10 tables of 104; main risk precision (prose columns).
2. A/B: heron-101 and egret-l/x swap, same pipeline, scored on all dev sets. Cheap (config + 2-3 downloads). Published gap vs heron is ~0.4 mAP pt, so expect small (<=3 tables) but egret may add a different-error union member. Does not fix definition gaps.
3. E via RapidLayout ONNX (or doclayout-yolo in a scratch venv) as measurement only: only independent learned detector that runs on onnxruntime we already have; licence/weights provenance to check first. Expect fewer merged stacks, charts; uncertain.
4. F PP-DocLayout_plus-L: strongest independent signal but Paddle dependency; do only if 3 shows an independent model helps.
5. D Camelot/pdfplumber text edges: fold the Nurminen idea into 1, do not add the library.
6. G TATR: skip unless clean ruled-table partials dominate.
Union of detectors raises recall but hurts precision (phase 0b union precision 44% unmerged), so every experiment needs a real merge/NMS before judging precision.

## Proposed bounded comparison (one phase-3 task)
Arms on all dev sets (Holcim, Novartis full + audit pages): baseline (heron + PyMuPDF union), +heron-101, +egret-l, +geometry rule set (stack split + aligned-column promotion, written once, general). Same `scripts/score.py`, R@0.5/0.7, P@0.5, merged/split counts, s/page.
Decision criterion (all dev sets, fixed in advance): adopt an arm only if overall R@0.5 rises by >= 4 tables and P@0.5 drops <= 2 points on every set and total cost <= 2 s/page; model swaps adopted only as replacement if they beat heron on R@0.7 by >= 3 tables, otherwise as a third union member only if they recover >= 4 tables no other arm finds. Ties go to the cheaper arm. Holdout untouched.

## Measured failures on our baseline (Claude, `out/score/baseline.md`, 2026-12-08)
- FN 27 of 240 refs: merged 12 (Novartis 10, stacked tables, e.g. p62), missed 10 (Holcim 7: p15, p77, p80 x2, p89 x3), split 3, partial 2.
- FP 35 (visual only, 2 PDFs): Novartis 26 = ~12 near-misses at IoU 0.29-0.49 (box shape) + ~10 on TOC/divider/glossary pages
  the marks call "no table" (p2 Contents is a TOC, seen in annotated PDF: definition conflict with PLAN decision 1); Holcim 9 =
  diagrams/infographics (p60, p71, p84) and chart legend (p12).
- Mapping to approaches: C (geometry stack split) -> merged 12 + part of near-miss FP; A/B (model swap) -> near-miss FP, missed;
  E (independent model) -> missed, chart/diagram FP. Definition conflicts are not a detector problem.
- Note: heron-101 / egret weights are not in the local HF cache (checked); A/B/E need a download decision.
