"""Annotated copy of the PDF (boxes, labels, bookmarks) and tables.json."""

import json
from pathlib import Path

import pymupdf

COLORS = {"both": (0, 0.6, 0), "docling": (0, 0.3, 1), "pymupdf": (1, 0.5, 0)}


def label(table):
    text = f"{table['id']} · p{table['page']}"
    if table["title"]:
        text += f" · {table['title'][:60]}"
    return text


def write_outputs(pdf, tables, out_dir):
    """Write out_dir/annotated.pdf and out_dir/tables.json. The source PDF is not changed."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(pdf)
    try:
        toc = []
        last_page = None
        for t in tables:
            page = doc[t["page"] - 1]
            color = COLORS[t["found_by"]]
            rect = pymupdf.Rect(t["bbox"])
            page.draw_rect(rect, color=color, width=1.5)
            y = rect.y0 - 3 if rect.y0 > 10 else rect.y1 + 8
            page.insert_text((rect.x0, y), label(t), fontsize=7, color=color)
            if t["page"] != last_page:
                toc.append([1, f"p{t['page']}", t["page"]])
                last_page = t["page"]
            dest = {"kind": pymupdf.LINK_GOTO, "to": pymupdf.Point(rect.x0, rect.y0), "zoom": 0}
            toc.append([2, label(t), t["page"], dest])
        doc.set_toc(toc)
        doc.save(out_dir / "annotated.pdf", garbage=3, deflate=True)
    finally:
        doc.close()
    (out_dir / "tables.json").write_text(
        json.dumps(tables, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
