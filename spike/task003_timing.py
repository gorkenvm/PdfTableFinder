"""Task 003 timing: Docling layout models (heron, heron-101, egret-large) vs PyMuPDF stage.

Run once from the repo root: .venv/Scripts/python.exe spike/task003_timing.py
Inputs: holcim and novartis whole documents (169 pages). Each model: a fresh converter, one
warm-up page (model load, excluded from inference), then the two whole documents with no cache
involved (no cache read). Docling output is written to a temp folder and read back to time the
cache read. The PyMuPDF stage is find_tables (shared by all models) and pairing + split (per model,
on that model's boxes). Model weights must already be downloaded; downloads are not timed.
Writes out/score/task003_timing.json by default.

Options: --models heron,heron-101 (default: heron,heron-101,egret-large);
--threads N (CPU threads for docling and torch; default: unset, as before);
--out PATH (default out/score/task003_timing.json).
"""

import argparse
import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path

import pymupdf
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tablefinder.detect import ROOT, pair_page, pymupdf_boxes, split_stacked, text_spans

OUT = ROOT / "out" / "score" / "task003_timing.json"
REPORTS = ["holcim_climate_report_2024", "novartis_integrated_report_2024"]
MODEL_BY_NAME = {"heron": None, "heron-101": "heron-101", "egret-large": "egret-large"}


def docling_boxes_of(doc):
    from collections import defaultdict

    boxes = defaultdict(list)
    for item in doc.tables:
        for prov in item.prov:
            size = doc.pages[prov.page_no].size
            bb = prov.bbox.to_top_left_origin(page_height=size.height)
            boxes[prov.page_no].append([bb.l, bb.t, bb.r, bb.b])
    return boxes


def loaded_identity(converter):
    """Weight paths of the layout model docling actually loaded (RT-DETR config _name_or_path)."""
    found = []

    def walk(o, depth, seen):
        if depth > 6 or id(o) in seen:
            return
        seen.add(id(o))
        cfg = getattr(o, "config", None)
        if cfg is not None and hasattr(cfg, "_name_or_path"):
            found.append({"class": type(o).__name__, "path": str(cfg._name_or_path)})
        for v in (vars(o).values() if hasattr(o, "__dict__") else []):
            for x in (v if isinstance(v, (list, tuple)) else [v]):
                if hasattr(x, "__dict__") and not isinstance(x, (str, int, float, bool)):
                    walk(x, depth + 1, seen)

    for pipe in converter.initialized_pipelines.values():
        walk(pipe, 0, set())
    seen_paths, out = set(), []
    for f in found:
        if f["path"] not in seen_paths:
            seen_paths.add(f["path"])
            out.append(f)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="heron,heron-101,egret-large")
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    models = [MODEL_BY_NAME[m] for m in args.models.split(",")]
    out_path = args.out

    import docling
    import torch
    from docling.datamodel.accelerator_options import AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        LayoutObjectDetectionOptions,
        PdfPipelineOptions,
    )
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling_core.types.doc.document import DoclingDocument

    if args.threads is not None:
        torch.set_num_threads(args.threads)

    cfg = yaml.safe_load((ROOT / "config" / "reports.yaml").read_text(encoding="utf8"))
    pdfs = {r: Path(cfg[r]) for r in REPORTS}
    pages = {r: pymupdf.open(p).page_count for r, p in pdfs.items()}
    total_pages = sum(pages.values())

    # PyMuPDF find_tables, shared by all models; spans read once per page.
    t0 = time.perf_counter()
    mu_boxes, spans = {}, {}
    for r, p in pdfs.items():
        doc = pymupdf.open(p)
        mu_boxes[r] = pymupdf_boxes(doc, 1, doc.page_count)
        spans[r] = {n: text_spans(doc[n - 1]) for n in range(1, doc.page_count + 1)}
        doc.close()
    find_tables_s = time.perf_counter() - t0

    results = {}
    for model in models:
        name = model or "heron"
        opts_extra = {}
        if model is not None:
            preset = {"heron-101": "layout_heron_101", "egret-large": "layout_egret_large"}[model]
            opts_extra["layout_options"] = LayoutObjectDetectionOptions.from_preset(preset)
        if args.threads is not None:
            opts_extra["accelerator_options"] = AcceleratorOptions(num_threads=args.threads, device="cpu")
        opts = PdfPipelineOptions(do_ocr=False, do_table_structure=False, **opts_extra)
        accel = opts.accelerator_options
        accel_used = {"num_threads": accel.num_threads, "device": str(accel.device)}
        torch_threads_before = torch.get_num_threads()
        converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
        first = REPORTS[0]
        t0 = time.perf_counter()
        converter.convert(pdfs[first], page_range=(1, 1))
        warmup_s = time.perf_counter() - t0
        identity = loaded_identity(converter)

        infer, read_s, pair_split_s, written = {}, 0.0, 0.0, 0
        with tempfile.TemporaryDirectory() as tmp:
            for r in REPORTS:
                t0 = time.perf_counter()
                doc = converter.convert(pdfs[r]).document
                infer[r] = time.perf_counter() - t0
                path = Path(tmp) / f"{r}.json"
                path.write_text(json.dumps(doc.export_to_dict()), encoding="utf8")
                written += path.stat().st_size
                t0 = time.perf_counter()
                loaded = DoclingDocument.load_from_json(path)
                read_s += time.perf_counter() - t0
                t0 = time.perf_counter()
                dl = docling_boxes_of(loaded)
                for n in range(1, pages[r] + 1):
                    for bbox, _ in pair_page(dl.get(n, []), mu_boxes[r].get(n, [])):
                        for _part in split_stacked(spans[r][n], bbox):
                            pass
                pair_split_s += time.perf_counter() - t0
        inference_s = sum(infer.values())
        results[name] = {
            "layout_model": model, "loaded_identity": identity,
            "warmup_load_plus_1_page_s": round(warmup_s, 2),
            "inference_s": {r: round(v, 2) for r, v in infer.items()},
            "inference_total_s": round(inference_s, 2),
            "inference_s_per_page": round(inference_s / total_pages, 4),
            "cache_read_total_s": round(read_s, 3),
            "cache_read_s_per_page": round(read_s / total_pages, 5),
            "json_mb_total": round(written / 1e6, 1),
            "pair_split_total_s": round(pair_split_s, 3),
            "total_s_per_page": round((inference_s + find_tables_s + pair_split_s) / total_pages, 4),
            "torch_threads": torch.get_num_threads(),
            "torch_threads_before_model": torch_threads_before,
            "docling_accelerator": accel_used,
        }
        print(f"{name}: inference {inference_s:.1f}s ({inference_s / total_pages:.3f} s/page), "
              f"load+1p {warmup_s:.1f}s, identity {[i['path'][-60:] for i in identity]}", flush=True)
        del converter

    result = {
        "pages": pages, "total_pages": total_pages, "reports": REPORTS,
        "pymupdf_find_tables_total_s": round(find_tables_s, 2),
        "pymupdf_find_tables_s_per_page": round(find_tables_s / total_pages, 4),
        "models": results,
        "machine": {"cpu_count": os.cpu_count(), "platform": platform.platform(),
                    "python": sys.version.split()[0], "docling": docling.__version__ if hasattr(docling, "__version__") else "2.151.1",
                    "torch_threads": torch.get_num_threads()},
        "threads_requested": args.threads,
        "note": "inference = warm model, no cache involved; warm-up page excluded; downloads excluded",
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf8")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
