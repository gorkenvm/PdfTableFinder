"""Phase 0 spike (throwaway): speed and table recall of five detectors on two marked PDFs.

Run from the repo root: .venv/Scripts/python.exe spike/phase0.py
Docling outputs are cached under cache/<pdf-sha12>/<option>.json.
"""

import hashlib
import json
import time
from collections import defaultdict
from pathlib import Path

import pymupdf
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.utils.model_downloader import download_models
from docling_core.types.doc.document import DoclingDocument

ROOT = Path(__file__).resolve().parent.parent
MARKS = ROOT / "eval" / "visual_inventory_marks.jsonl"
CACHE = ROOT / "cache"
PDFS = {
    "holcim_climate_report_2024": Path(
        "C:/dev/climateTask/data/reports/holcim/holcim_climate_report_2024.pdf"
    ),
    "novartis_integrated_report_2024": Path(
        "C:/dev/climateTask/data/reports/novartis/novartis_integrated_report_2024.pdf"
    ),
}
SAMPLE_N = 10
THRESHOLDS = (0.5, 0.7)
OPTIONS = [
    "docling_default",
    "docling_layout",
    "docling_layout_ocr",
    "pymupdf_lines",
    "pymupdf_text",
]


def load_marks(report):
    """{page: [bbox]}. A page listed twice in the marks file keeps the tables of both rows."""
    marks = defaultdict(list)
    for line in MARKS.read_text(encoding="utf8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["report"] == report:
            marks[row["page"]].extend(t["bbox"] for t in row["tables"])
    return dict(marks)


def sha12(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def greedy_matches(marked, predicted, thr):
    """Greedy one-to-one matching by descending IoU, only pairs with IoU >= thr."""
    pairs = sorted(
        ((iou(m, p), i, j) for i, m in enumerate(marked) for j, p in enumerate(predicted)),
        reverse=True,
    )
    used_m, used_p, n = set(), set(), 0
    for value, i, j in pairs:
        if value < thr:
            break
        if i in used_m or j in used_p:
            continue
        used_m.add(i)
        used_p.add(j)
        n += 1
    return n


def score(pred, marks, pages):
    """pred and marks: {page: [bbox]}. Scores only the given pages."""
    n_marked = sum(len(marks[p]) for p in pages)
    n_pred = sum(len(pred.get(p, [])) for p in pages)
    out = {"marked": n_marked, "pred": n_pred}
    for thr in THRESHOLDS:
        matched = sum(greedy_matches(marks[p], pred.get(p, []), thr) for p in pages)
        out[f"recall{thr}"] = matched / n_marked if n_marked else 0.0
        if thr == 0.5:
            out["precision0.5"] = matched / n_pred if n_pred else 0.0
    return out


class Timings:
    """Wall-clock seconds per cached Docling result, stored next to the cache."""

    def __init__(self, folder):
        self.path = folder / "timings.json"
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}

    def get(self, name):
        return self.data.get(name)

    def put(self, name, seconds, pages):
        self.data[name] = {"sec": seconds, "pages": pages}
        self.path.write_text(json.dumps(self.data, indent=1))


def docling_converter(layout_only_flags):
    opts = PdfPipelineOptions(**layout_only_flags)
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
    )


def docling_boxes(doc):
    """Table items -> {page: [[x0,y0,x1,y1]]} in PDF points, top-left origin."""
    boxes = defaultdict(list)
    for item in doc.tables:
        for prov in item.prov:
            size = doc.pages[prov.page_no].size
            bb = prov.bbox.to_top_left_origin(page_height=size.height)
            boxes[prov.page_no].append([bb.l, bb.t, bb.r, bb.b])
    return boxes


def cached_docling(folder, timings, name, make_converter, source, page_range=None):
    """Return (DoclingDocument, seconds, pages) for one option; load from cache when present."""
    path = folder / f"{name}.json"
    entry = timings.get(name)
    if path.exists() and entry:
        return DoclingDocument.load_from_json(path), entry["sec"], entry["pages"]
    kwargs = {} if page_range is None else {"page_range": page_range}
    t0 = time.perf_counter()
    result = make_converter().convert(source, **kwargs)
    seconds = time.perf_counter() - t0
    doc = result.document
    path.write_text(json.dumps(doc.export_to_dict()), encoding="utf8")
    pages = len(doc.pages)
    timings.put(name, seconds, pages)
    return doc, seconds, pages


def run_docling_default_sample(folder, timings, pdf, marks, doc_pages):
    """Option 1: default pipeline (OCR + TableFormer) on SAMPLE_N pages with marked tables."""
    with_tables = sorted(p for p, m in marks.items() if m and p <= doc_pages)
    step = (len(with_tables) - 1) / (SAMPLE_N - 1)
    sample = sorted({with_tables[round(i * step)] for i in range(SAMPLE_N)})
    converter = {}

    def make():
        if "c" not in converter:
            converter["c"] = DocumentConverter()
        return converter["c"]

    pred = {}
    for page in sample:
        doc, _, _ = cached_docling(
            folder, timings, f"docling_default_p{page}", make, pdf, page_range=(page, page)
        )
        pred.update(docling_boxes(doc))
    total_sec = sum(timings.get(f"docling_default_p{p}")["sec"] for p in sample)
    return pred, total_sec, len(sample), sample


def run_docling_whole(folder, timings, name, pdf, flags):
    doc, sec, pages = cached_docling(
        folder, timings, name, lambda: docling_converter(flags), pdf
    )
    n_items = len(doc.tables)
    n_with_cells = sum(1 for t in doc.tables if t.data and t.data.table_cells)
    print(f"  {name}: table items={n_items}, with cells={n_with_cells}, pages={pages}")
    return docling_boxes(doc), sec, pages


def run_pymupdf(pdf, strategy):
    t0 = time.perf_counter()
    doc = pymupdf.open(pdf)
    pred = {}
    for i, page in enumerate(doc, start=1):
        tabs = page.find_tables(strategy=strategy)
        pred[i] = [list(t.bbox) for t in tabs.tables]
    seconds = time.perf_counter() - t0
    pages = doc.page_count
    doc.close()
    return pred, seconds, pages


def check_mismatch(report, pdf, marks):
    """Page count, mark bbox outside page, docling page size vs PyMuPDF, empty text pages."""
    doc = pymupdf.open(pdf)
    notes = []
    rows = [json.loads(l) for l in MARKS.read_text(encoding="utf8").splitlines() if l.strip()]
    pages = [r["page"] for r in rows if r["report"] == report]
    dups = sorted({p for p in pages if pages.count(p) > 1})
    if dups:
        notes.append(f"pages listed twice in marks (tables merged): {dups}")
    if max(marks) > doc.page_count:
        notes.append(f"marks cover pages {min(p for p in marks if p > doc.page_count)}"
                     f"-{max(marks)} but PDF has {doc.page_count} pages (not scored)")
    outside = 0
    no_text = 0
    for p in sorted(marks):
        if p > doc.page_count:
            continue
        page = doc[p - 1]
        r = page.rect
        for bb in marks[p]:
            if bb[0] < r.x0 - 2 or bb[1] < r.y0 - 2 or bb[2] > r.x1 + 2 or bb[3] > r.y1 + 2:
                outside += 1
        if not page.get_text().strip():
            no_text += 1
    if outside:
        notes.append(f"{outside} marked boxes lie outside their PDF page rectangle")
    if no_text:
        notes.append(f"{no_text} marked pages have no text layer (image-only)")
    doc.close()
    return notes


def main():
    print("Downloading Docling default models (not timed) ...")
    download_models(with_layout=True, with_tableformer=True, with_code_formula=False,
                    with_picture_classifier=False)

    t_all = time.perf_counter()
    rows = []  # (pdf name, option, metrics dict, sec/page, note)
    for report, pdf in PDFS.items():
        print(f"\n== {report} ==")
        marks = load_marks(report)
        sha = sha12(pdf)
        folder = CACHE / sha
        folder.mkdir(parents=True, exist_ok=True)
        timings = Timings(folder)
        for note in check_mismatch(report, pdf, marks):
            print(f"  NOTE: {note}")
        doc_pages = pymupdf.open(pdf).page_count
        marks_in_doc = [p for p in marks if p <= doc_pages]

        # Option 1: default pipeline, sample pages only.
        pred, sec, n_sample, sample = run_docling_default_sample(
            folder, timings, pdf, marks, doc_pages
        )
        m = score(pred, marks, sample)
        rows.append((report, "docling_default (sample)", m, sec / n_sample,
                     f"{n_sample} pages"))
        print(f"  docling_default sample pages: {sample}")

        # Option 2: layout only, whole document.
        flags = {"do_ocr": False, "do_table_structure": False}
        pred, sec, pages = run_docling_whole(folder, timings, "docling_layout", pdf, flags)
        rows.append((report, "docling_layout", score(pred, marks, marks_in_doc),
                     sec / pages, f"{pages} pages"))

        # Option 3: layout + OCR, whole document.
        flags = {"do_ocr": True, "do_table_structure": False}
        pred, sec, pages = run_docling_whole(folder, timings, "docling_layout_ocr", pdf, flags)
        rows.append((report, "docling_layout_ocr", score(pred, marks, marks_in_doc),
                     sec / pages, f"{pages} pages"))

        # Options 4 and 5: PyMuPDF find_tables.
        for name, strategy in (("pymupdf_lines", "lines"), ("pymupdf_text", "text")):
            pred, sec, pages = run_pymupdf(pdf, strategy)
            rows.append((report, name, score(pred, marks, marks_in_doc), sec / pages,
                         f"{pages} pages"))
            print(f"  {name}: done")

    print("\n## Results (IoU recall at 0.5 and 0.7, precision at 0.5)\n")
    print("| PDF | option | s/page | pred boxes | marked | recall@0.5 | recall@0.7 | precision@0.5 | timed on |")
    print("|---|---|---|---|---|---|---|---|---|")
    for report, option, m, spp, note in rows:
        print(f"| {report} | {option} | {spp:.2f} | {m['pred']} | {m['marked']} | "
              f"{m['recall0.5']:.1%} | {m['recall0.7']:.1%} | {m['precision0.5']:.1%} | {note} |")
    print(f"\nTotal runtime (excluding model download): {time.perf_counter() - t_all:.0f} s")


if __name__ == "__main__":
    main()
