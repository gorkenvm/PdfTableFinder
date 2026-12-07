"""Table boxes from Docling layout (cached) and PyMuPDF find_tables, paired per page.

Boxes are [x0, y0, x1, y1] in PDF points, origin top-left.
"""

import hashlib
import json
from collections import defaultdict
from pathlib import Path

import pymupdf
import pymupdf.layout  # activates PyMuPDF's layout model for find_tables)

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache"
IOU_MIN = 0.5
CONTAINED_MIN = 0.8
TITLE_MAX_GAP = 60.0


def sha12(pdf):
    return hashlib.sha256(Path(pdf).read_bytes()).hexdigest()[:12]


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def inside_fraction(a, b):
    """Share of the area of box a that lies inside box b."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    area = (a[2] - a[0]) * (a[3] - a[1])
    return ix * iy / area if area > 0 else 0.0


def pair_page(docling, pymupdf_boxes):
    """Pair one page's boxes. Returns [(bbox, found_by)] with found_by in both/docling/pymupdf."""
    pairs = sorted(
        ((iou(d, p), i, j) for i, d in enumerate(docling) for j, p in enumerate(pymupdf_boxes)),
        reverse=True,
    )
    used_d, used_p, out = set(), set(), []
    for value, i, j in pairs:
        if value < IOU_MIN:
            break
        if i in used_d or j in used_p:
            continue
        used_d.add(i)
        used_p.add(j)
        out.append((docling[i], "both"))
    out.extend((d, "docling") for i, d in enumerate(docling) if i not in used_d)
    for j, p in enumerate(pymupdf_boxes):
        if j in used_p:
            continue
        if any(inside_fraction(p, d) >= CONTAINED_MIN for d in docling):
            continue
        out.append((p, "pymupdf"))
    return out


def docling_boxes(pdf, page_range):
    """{page: [bbox]} of Docling table items. Layout only, no OCR, no TableFormer.

    Uses the cache when present; a page range falls back to the whole-document cache if that
    exists. Otherwise runs Docling once and writes the cache.
    """
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling_core.types.doc.document import DoclingDocument

    folder = CACHE / sha12(pdf)
    folder.mkdir(parents=True, exist_ok=True)
    whole = folder / "docling_layout.json"
    if page_range is None:
        path = whole
    else:
        path = folder / f"docling_layout_p{page_range[0]}-{page_range[1]}.json"
    if not path.exists() and page_range is not None and whole.exists():
        path = whole

    if path.exists():
        doc = DoclingDocument.load_from_json(path)
    else:
        opts = PdfPipelineOptions(do_ocr=False, do_table_structure=False)
        converter = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
        )
        kwargs = {} if page_range is None else {"page_range": page_range}
        doc = converter.convert(Path(pdf), **kwargs).document
        path.write_text(json.dumps(doc.export_to_dict()), encoding="utf8")

    boxes = defaultdict(list)
    for item in doc.tables:
        for prov in item.prov:
            size = doc.pages[prov.page_no].size
            bb = prov.bbox.to_top_left_origin(page_height=size.height)
            boxes[prov.page_no].append([bb.l, bb.t, bb.r, bb.b])
    return boxes


def pymupdf_boxes(doc, first, last):
    """{page: [bbox]} from PyMuPDF find_tables, lines strategy, union of the two parts."""
    out = {}
    for n in range(first, last + 1):
        tabs = doc[n - 1].find_tables(strategy="lines", union=True)
        out[n] = [list(t.bbox) for t in tabs.tables]
    return out


def title_above(page, bbox):
    """Text of the nearest line above the box (horizontal overlap, <= 60 pt gap), else ''."""
    best_y1, best = None, ""
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            x0, _, x1, y1 = line["bbox"]
            text = " ".join("".join(s["text"] for s in line["spans"]).split())
            if not text or y1 > bbox[1] + 1 or bbox[1] - y1 > TITLE_MAX_GAP:
                continue
            if x1 <= bbox[0] or x0 >= bbox[2]:
                continue
            if best_y1 is None or y1 > best_y1:
                best_y1, best = y1, text
    return best


def detect(pdf, page_range=None):
    """All tables in the PDF (or in page_range, 1-based inclusive) as dicts, reading order.

    Returns [{id, page, bbox, title, found_by}].
    """
    doc = pymupdf.open(pdf)
    try:
        first, last = (1, doc.page_count) if page_range is None else page_range
        last = min(last, doc.page_count)
        docling = docling_boxes(pdf, None if page_range is None else (first, last))
        pymu = pymupdf_boxes(doc, first, last)

        rows = []
        for n in range(first, last + 1):
            for bbox, found_by in pair_page(docling.get(n, []), pymu.get(n, [])):
                rows.append((n, bbox, found_by))
        rows.sort(key=lambda r: (r[0], r[1][1], r[1][0]))

        tables = []
        for k, (n, bbox, found_by) in enumerate(rows, start=1):
            tables.append({
                "id": f"T{k}",
                "page": n,
                "bbox": [round(v, 1) for v in bbox],
                "title": title_above(doc[n - 1], bbox),
                "found_by": found_by,
            })
        return tables
    finally:
        doc.close()
