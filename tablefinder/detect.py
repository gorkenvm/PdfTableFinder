"""Table boxes from Docling layout (cached) and PyMuPDF find_tables, paired per page.

Boxes are [x0, y0, x1, y1] in PDF points, origin top-left.
"""

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache"
IOU_MIN = 0.5
CONTAINED_MIN = 0.8
TITLE_MAX_GAP = 60.0
STACK_GAP = 1.5  # a split gap is this many median text-line heights...
STACK_RATIO = 2.5  # ...and this many median gaps between text rows of the same box
STACK_ROWS = 2  # minimum text rows kept on each side of a split
SUBSUME_INSIDE = 0.8  # a pymupdf-only box is dropped when another box A has >= this share inside it...
SUBSUME_AREA = 0.3  # ...and A has >= this share of its area (and IoU < IOU_MIN: not a duplicate)
# Docling layout models selectable besides the default heron (docling 2.151.1 preset ids)
LAYOUT_PRESETS = {"heron-101": "layout_heron_101", "egret-large": "layout_egret_large"}
MODES = ("hybrid", "docling", "pymupdf")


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


def reject_subsuming(boxes):
    """Drop pymupdf-only boxes that wrap another box of the page (a union of tables).

    boxes: [(bbox, found_by)] from pair_page. A pymupdf box goes when another box A has
    >= SUBSUME_INSIDE of it inside, an area >= SUBSUME_AREA of it and IoU < IOU_MIN with it.
    """
    def area(b):
        return (b[2] - b[0]) * (b[3] - b[1])

    keep = []
    for bbox, found_by in boxes:
        if found_by == "pymupdf" and any(
            a is not bbox and inside_fraction(a, bbox) >= SUBSUME_INSIDE
            and area(a) >= SUBSUME_AREA * area(bbox) and iou(a, bbox) < IOU_MIN
            for a, _ in boxes
        ):
            continue
        keep.append((bbox, found_by))
    return keep


def text_spans(page):
    """Text spans of a page: [x0, y0, x1, y1, style, chars], style = (size, colour)."""
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                text = span["text"].strip()
                if text:
                    style = (round(span["size"], 1), span["color"])
                    out.append([*span["bbox"], style, len(text)])
    return out


def text_bands(spans, bbox):
    """Vertical bands of the spans inside bbox, top to bottom: [x0, y0, x1, y1, style, chars].

    A band is a run of spans sharing height; its style is that of its left-most span.
    """
    x0, y0, x1, y1 = bbox
    inside = sorted(
        (s for s in spans if s[0] >= x0 - 1 and s[2] <= x1 + 1 and s[1] >= y0 - 1 and s[3] <= y1 + 1),
        key=lambda s: (s[1], s[0]),
    )
    bands = []
    for s in inside:
        if bands and s[1] < bands[-1][3] - 1.0:  # shares height with the current band
            b = bands[-1]
            bands[-1] = [min(b[0], s[0]), b[1], max(b[2], s[2]), max(b[3], s[3]), b[4], b[5] + s[5]]
        else:
            bands.append(list(s))
    return bands


def split_stacked(spans, bbox):
    """Split a box holding vertically stacked tables at a heading line after a whitespace gap.

    A cut is a band of height with no text across the box, larger than both STACK_GAP times the
    median text-line height and STACK_RATIO times the median positive gap between the box's
    text rows (ruled tables have large gaps between their own rows). The band below the cut must
    be styled unlike the box body (size or colour), and each part keeps STACK_ROWS text
    rows at least. Parts are trimmed to their text. Returns [bbox] when there is no such cut.
    """
    bands = text_bands(spans, bbox)
    if len(bands) < 2 * STACK_ROWS:
        return [bbox]
    gaps = [bands[i][1] - bands[i - 1][3] for i in range(1, len(bands))]
    positive = sorted(g for g in gaps if g > 0.5) or [0.0]
    heights = sorted(b[3] - b[1] for b in bands)
    limit = max(STACK_GAP * heights[len(heights) // 2], STACK_RATIO * positive[len(positive) // 2])
    body = Counter(b[4] for b in bands).most_common(1)[0][0]
    cuts = [i for i, g in enumerate(gaps, start=1) if g > limit and bands[i][4] != body]
    starts, last = [0], 0
    for c in cuts:
        if c - last >= STACK_ROWS and len(bands) - c >= STACK_ROWS:
            starts.append(c)
            last = c
    if len(starts) == 1:
        return [bbox]
    ends = starts[1:] + [len(bands)]
    parts = []
    for s, e in zip(starts, ends):
        rows = bands[s:e]
        parts.append([min(r[0] for r in rows), rows[0][1], max(r[2] for r in rows), rows[-1][3]])
    return parts


def layout_stem(layout_model):
    """Cache file stem of a Docling layout run. None is the default heron run (unchanged name)."""
    if layout_model is None:
        return "docling_layout"
    if layout_model not in LAYOUT_PRESETS:
        raise ValueError(f"unknown layout model {layout_model!r}, choose from {sorted(LAYOUT_PRESETS)}")
    return f"docling_layout_{layout_model.replace('-', '_')}"


def cache_path(folder, layout_model, page_range):
    """Cache file of one Docling run: whole document (page_range None) or a page range."""
    stem = layout_stem(layout_model)
    if page_range is None:
        return folder / f"{stem}.json"
    return folder / f"{stem}_p{page_range[0]}-{page_range[1]}.json"


def resolve_revision(repo_id, revision, cache_dir=None):
    """Commit hash that the local Hugging Face cache holds for a repo revision (refs/<revision>)."""
    from huggingface_hub import constants

    cache = Path(constants.HF_HUB_CACHE if cache_dir is None else cache_dir)
    ref = cache / f"models--{repo_id.replace('/', '--')}" / "refs" / revision
    if not ref.exists():
        raise RuntimeError(f"no local revision {revision!r} for {repo_id} in {cache}")
    return ref.read_text(encoding="utf8").strip()


def model_identity(layout_model):
    """Repo id and weight revision (commit hash) of a layout model. None = default heron."""
    from docling.datamodel.pipeline_options import LayoutObjectDetectionOptions

    if layout_model is None:
        spec = LayoutObjectDetectionOptions().model_spec
        preset = spec.name
    else:
        spec = LayoutObjectDetectionOptions.get_preset(LAYOUT_PRESETS[layout_model]).model_spec
        preset = LAYOUT_PRESETS[layout_model]
    return {"layout_model": layout_model or "heron", "preset": preset,
            "repo_id": spec.repo_id, "revision": resolve_revision(spec.repo_id, spec.revision)}


def ensure_sidecar(sidecar, identity):
    """Write the model sidecar when missing; raise when an existing one records another model."""
    if not sidecar.exists():
        sidecar.write_text(json.dumps(identity, indent=2), encoding="utf8")
    elif json.loads(sidecar.read_text(encoding="utf8")) != identity:
        raise RuntimeError(f"{sidecar} does not match layout model identity {identity}")


def convert(pdf, page_range=None, layout_model=None):
    """Docling layout only (no OCR, no TableFormer) on the whole PDF or a page range."""
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        LayoutObjectDetectionOptions,
        PdfPipelineOptions,
    )
    from docling.document_converter import DocumentConverter, PdfFormatOption

    extra = {}
    if layout_model is not None:
        extra["layout_options"] = LayoutObjectDetectionOptions.from_preset(LAYOUT_PRESETS[layout_model])
    opts = PdfPipelineOptions(do_ocr=False, do_table_structure=False, **extra)
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
    )
    kwargs = {} if page_range is None else {"page_range": page_range}
    return converter.convert(Path(pdf), **kwargs).document


def docling_boxes(pdf, page_range, layout_model=None):
    """{page: [bbox]} of Docling table items. Layout only, no OCR, no TableFormer.

    Uses the cache when present; a page range falls back to the whole-document cache if that
    exists. Otherwise runs Docling once and writes the cache. Every model has a sidecar
    `<stem>.model.json` with its repo id and weight revision, written when missing; a cache
    is only read or written when the sidecar matches the model.
    """
    from docling_core.types.doc.document import DoclingDocument

    folder = CACHE / sha12(pdf)
    folder.mkdir(parents=True, exist_ok=True)
    whole = cache_path(folder, layout_model, None)
    path = cache_path(folder, layout_model, page_range)
    if not path.exists() and page_range is not None and whole.exists():
        path = whole

    sidecar = folder / f"{layout_stem(layout_model)}.model.json"
    ensure_sidecar(sidecar, model_identity(layout_model))
    if path.exists():
        doc = DoclingDocument.load_from_json(path)
    else:
        doc = convert(pdf, page_range, layout_model)
        path.write_text(json.dumps(doc.export_to_dict()), encoding="utf8")

    boxes = defaultdict(list)
    for item in doc.tables:
        for prov in item.prov:
            size = doc.pages[prov.page_no].size
            bb = prov.bbox.to_top_left_origin(page_height=size.height)
            boxes[prov.page_no].append([bb.l, bb.t, bb.r, bb.b])
    return boxes


def pymupdf_boxes(doc, first, last, pages=None):
    """{page: [bbox]} from PyMuPDF find_tables, lines strategy, union of the two parts.

    Covers first..last (1-based inclusive) or only the given pages inside that range.
    """
    # Importing pymupdf.layout activates PyMuPDF's layout model (loads it): import it only here.
    import pymupdf.layout  # noqa: F401

    out = {}
    for n in range(first, last + 1) if pages is None else pages:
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


def detect(pdf, page_range=None, layout_model=None, pages=None, mode="hybrid"):
    """All tables in the PDF (or in page_range, 1-based inclusive) as dicts, reading order.

    layout_model: None (heron, default) or a key of LAYOUT_PRESETS (not with mode "pymupdf").
    pages: optional pages inside page_range; only these get PyMuPDF, pairing and titles. Docling
    boxes still come from the same cache as for the whole range. None = every page of the range.
    mode: "hybrid" (default) pairs Docling and PyMuPDF boxes per page and drops PyMuPDF boxes
    that wrap other boxes (reject_subsuming); "docling" keeps only Docling boxes; "pymupdf" keeps
    only find_tables boxes and never imports Docling. Docling-only and PyMuPDF-only runs skip
    reject_subsuming, which only targets PyMuPDF boxes next to other detectors' boxes.
    Every mode then splits stacked tables and reads titles.

    Returns [{id, page, bbox, title, found_by}].
    """
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}, choose from {list(MODES)}")
    if mode == "pymupdf" and layout_model is not None:
        raise ValueError("layout_model does not apply to mode 'pymupdf' (no Docling run)")
    doc = pymupdf.open(pdf)
    try:
        first, last = (1, doc.page_count) if page_range is None else page_range
        last = min(last, doc.page_count)
        selected = list(range(first, last + 1)) if pages is None else sorted(set(pages))
        if selected and (selected[0] < first or selected[-1] > last):
            raise ValueError(f"pages {selected[0]}..{selected[-1]} outside the range {first}..{last}")
        docling = {}
        if mode != "pymupdf":
            docling = docling_boxes(pdf, None if page_range is None else (first, last), layout_model)
        pymu = {}
        if mode != "docling":
            pymu = pymupdf_boxes(doc, first, last, selected)

        rows = []
        for n in selected:
            spans = text_spans(doc[n - 1])
            if mode == "hybrid":
                paired = reject_subsuming(pair_page(docling.get(n, []), pymu.get(n, [])))
            elif mode == "docling":
                paired = [(b, "docling") for b in docling.get(n, [])]
            else:
                paired = [(b, "pymupdf") for b in pymu.get(n, [])]
            for bbox, found_by in paired:
                for part in split_stacked(spans, bbox):
                    rows.append((n, part, found_by))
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
