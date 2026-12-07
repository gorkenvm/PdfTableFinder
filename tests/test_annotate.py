import json

import pymupdf

from tablefinder.annotate import write_outputs


def make_pdf(path):
    doc = pymupdf.open()
    for _ in range(2):
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 100), "Emissions by scope", fontsize=12)
        page.draw_rect(pymupdf.Rect(72, 120, 400, 220), color=(0, 0, 0))
    doc.save(path)
    doc.close()


def test_write_outputs_tables_json_and_bookmarks(tmp_path):
    pdf = tmp_path / "src.pdf"
    make_pdf(pdf)
    tables = [
        {"id": "T1", "page": 1, "bbox": [72, 120, 400, 220], "title": "Emissions by scope",
         "found_by": "both"},
        {"id": "T2", "page": 1, "bbox": [72, 300, 400, 400], "title": "", "found_by": "docling"},
        {"id": "T3", "page": 2, "bbox": [72, 120, 400, 220], "title": "x" * 80,
         "found_by": "pymupdf"},
    ]
    out = tmp_path / "out"
    write_outputs(pdf, tables, out)

    assert json.loads((out / "tables.json").read_text(encoding="utf8")) == tables

    doc = pymupdf.open(out / "annotated.pdf")
    toc = doc.get_toc(simple=True)
    doc.close()
    assert [e[1] for e in toc] == ["p1", "T1 · p1 · Emissions by scope", "T2 · p1",
                                   "p2", "T3 · p2 · " + "x" * 60]
    assert [e[0] for e in toc] == [1, 2, 2, 1, 2]
    assert [e[2] for e in toc] == [1, 1, 1, 2, 2]


def test_source_pdf_is_not_modified(tmp_path):
    pdf = tmp_path / "src.pdf"
    make_pdf(pdf)
    before = pdf.read_bytes()
    write_outputs(pdf, [], tmp_path / "out")
    assert pdf.read_bytes() == before
