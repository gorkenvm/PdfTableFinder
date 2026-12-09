import json

import pymupdf
import pytest

from tablefinder import detect as det
from tablefinder.detect import (
    inside_fraction,
    iou,
    pair_page,
    split_stacked,
    text_bands,
)


def test_iou_identical_and_disjoint():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0


def test_inside_fraction_is_share_of_first_box():
    assert inside_fraction([0, 0, 10, 10], [0, 0, 20, 20]) == 1.0
    assert inside_fraction([0, 0, 10, 10], [5, 0, 20, 20]) == 0.5


def test_matching_pair_is_both_and_keeps_docling_box():
    docling = [[100, 100, 200, 200]]
    pymu = [[101, 99, 201, 201]]
    assert pair_page(docling, pymu) == [(docling[0], "both")]


def test_unmatched_boxes_keep_their_own_detector():
    docling = [[0, 0, 100, 100]]
    pymu = [[300, 300, 400, 400]]
    assert pair_page(docling, pymu) == [
        ([0, 0, 100, 100], "docling"),
        ([300, 300, 400, 400], "pymupdf"),
    ]


def test_pymupdf_box_mostly_inside_docling_box_is_dropped():
    docling = [[0, 0, 100, 100]]
    pymu = [[10, 10, 60, 60]]  # IoU 0.25 (no match), 100% inside the Docling box
    assert pair_page(docling, pymu) == [([0, 0, 100, 100], "docling")]


def test_pymupdf_box_partly_inside_is_kept():
    docling = [[0, 0, 100, 100]]
    pymu = [[50, 50, 250, 250]]  # 25% of its area inside the Docling box
    assert pair_page(docling, pymu) == [
        ([0, 0, 100, 100], "docling"),
        ([50, 50, 250, 250], "pymupdf"),
    ]


def test_pairing_is_one_to_one():
    docling = [[0, 0, 100, 100], [0, 0, 100, 100]]
    pymu = [[0, 0, 100, 100]]
    kinds = sorted(found for _, found in pair_page(docling, pymu))
    assert kinds == ["both", "docling"]


BODY = (9.0, 0)
HEAD = (11.0, 0xFF0000)


def rows_of_spans(tops, heads=(), height=9.0, x0=10.0):
    """Spans for two cells per row, styled HEAD for the row tops in heads, else BODY."""
    spans = []
    for top in tops:
        style = HEAD if top in heads else BODY
        spans.append([x0, top, x0 + 50, top + height, style, 1])
        spans.append([x0 + 200, top, x0 + 250, top + height, style, 1])
    return spans


def test_text_bands_merge_spans_on_one_line():
    spans = rows_of_spans([100, 120])
    assert text_bands(spans, [0, 0, 300, 300]) == [
        [10, 100, 260, 109, BODY, 2],
        [10, 120, 260, 129, BODY, 2],
    ]


def test_heading_after_large_gap_splits_stacked_tables():
    spans = rows_of_spans([100, 113, 126, 160, 173, 186], heads={160})  # gap of 25 to a heading
    parts = split_stacked(spans, [0, 90, 300, 200])
    assert parts == [[10, 100, 260, 135], [10, 160, 260, 195]]


def test_large_gap_without_heading_style_does_not_split():
    spans = rows_of_spans([100, 113, 126, 160, 173, 186])
    assert split_stacked(spans, [0, 90, 300, 200]) == [[0, 90, 300, 200]]


def test_normal_line_spacing_does_not_split():
    spans = rows_of_spans([100, 113, 126, 139, 152, 165], heads={139})
    assert split_stacked(spans, [0, 90, 300, 200]) == [[0, 90, 300, 200]]


def test_sub_header_inside_table_does_not_split():
    spans = rows_of_spans([100, 113, 126, 141, 154, 167], heads={141})  # gap of 6 only
    assert len(split_stacked(spans, [0, 90, 300, 200])) == 1


def test_split_needs_two_text_rows_on_each_side():
    spans = rows_of_spans([100, 160, 173, 186], heads={160})  # one row above the gap
    assert split_stacked(spans, [0, 90, 300, 200]) == [[0, 90, 300, 200]]


def test_three_stacked_tables_give_three_parts():
    spans = rows_of_spans([100, 113, 160, 173, 220, 233], heads={160, 220})
    parts = split_stacked(spans, [0, 90, 300, 260])
    assert [(p[1], p[3]) for p in parts] == [(100, 122), (160, 182), (220, 242)]


def test_default_layout_keeps_existing_cache_names(tmp_path):
    from tablefinder.detect import cache_path

    assert cache_path(tmp_path, None, None).name == "docling_layout.json"
    assert cache_path(tmp_path, None, (3, 9)).name == "docling_layout_p3-9.json"


def test_layout_models_get_separate_cache_names(tmp_path):
    from tablefinder.detect import cache_path

    assert cache_path(tmp_path, "heron-101", None).name == "docling_layout_heron_101.json"
    assert cache_path(tmp_path, "egret-large", (3, 9)).name == "docling_layout_egret_large_p3-9.json"
    names = {cache_path(tmp_path, m, None) for m in (None, "heron-101", "egret-large")}
    assert len(names) == 3


def test_unknown_layout_model_is_rejected(tmp_path):
    import pytest

    from tablefinder.detect import cache_path

    with pytest.raises(ValueError):
        cache_path(tmp_path, "heron-999", None)


# --- detect(pages=...) and model identity: no Docling runs here ---------------------------

BOX = [10, 10, 200, 100]


def make_pdf(path, pages=3):
    doc = pymupdf.open()
    for _ in range(pages):
        doc.new_page()
    doc.save(path)
    doc.close()
    return path


def fake_docling(monkeypatch, boxes):
    calls = []

    def run(pdf, page_range, layout_model=None):
        calls.append(page_range)
        return {n: [list(b) for b in bs] for n, bs in boxes.items()}

    monkeypatch.setattr(det, "docling_boxes", run)
    return calls


def test_pages_argument_keeps_window_for_docling_and_selects_pages(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    calls = fake_docling(monkeypatch, {1: [BOX], 2: [BOX], 3: [BOX]})
    tables = det.detect(pdf, (1, 3), pages=[3, 1])
    assert calls == [(1, 3)]  # same Docling cache window as without pages
    assert [t["page"] for t in tables] == [1, 3]


def test_pages_none_keeps_every_page_of_the_window(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    calls = fake_docling(monkeypatch, {1: [BOX], 2: [BOX], 3: [BOX]})
    assert [t["page"] for t in det.detect(pdf, (2, 3))] == [2, 3]
    assert calls == [(2, 3)]
    fake_docling(monkeypatch, {1: [BOX]})
    assert [t["page"] for t in det.detect(pdf)] == [1]


def test_pages_outside_the_window_raise(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    fake_docling(monkeypatch, {})
    with pytest.raises(ValueError):
        det.detect(pdf, (1, 2), pages=[3])


def test_pymupdf_boxes_runs_only_on_given_pages(tmp_path):
    pdf = make_pdf(tmp_path / "a.pdf")
    doc = pymupdf.open(pdf)
    try:
        assert set(det.pymupdf_boxes(doc, 1, 3, [2])) == {2}
        assert set(det.pymupdf_boxes(doc, 1, 3)) == {1, 2, 3}
    finally:
        doc.close()


def test_resolve_revision_reads_local_refs_file(tmp_path):
    refs = tmp_path / "models--docling-project--docling-layout-heron" / "refs"
    refs.mkdir(parents=True)
    (refs / "main").write_text("8f39ad3c\n", encoding="utf8")
    assert det.resolve_revision("docling-project/docling-layout-heron", "main", tmp_path) == "8f39ad3c"
    with pytest.raises(RuntimeError):
        det.resolve_revision("docling-project/missing", "main", tmp_path)


def test_sidecar_is_written_when_missing_and_must_match_afterwards(tmp_path):
    sidecar = tmp_path / "docling_layout.model.json"
    identity = {"layout_model": "heron", "repo_id": "docling-project/docling-layout-heron",
                "revision": "8f39ad3c"}
    det.ensure_sidecar(sidecar, identity)
    assert json.loads(sidecar.read_text(encoding="utf8")) == identity
    det.ensure_sidecar(sidecar, identity)  # same identity: accepted


def test_sidecar_with_another_revision_raises(tmp_path):
    sidecar = tmp_path / "docling_layout_heron_101.model.json"
    old = {"layout_model": "heron-101", "repo_id": "docling-project/docling-layout-heron-101",
           "revision": "main"}
    sidecar.write_text(json.dumps(old), encoding="utf8")
    new = dict(old, revision="2e4993cf")
    with pytest.raises(RuntimeError):
        det.ensure_sidecar(sidecar, new)


def test_reject_subsuming_drops_pymupdf_union_of_a_smaller_box():
    inner = ([0, 0, 100, 100], "docling")
    union = ([0, 0, 210, 100], "pymupdf")
    assert det.reject_subsuming([inner, union]) == [inner]


def test_reject_subsuming_keeps_duplicates_docling_boxes_and_tiny_inner_boxes():
    inner = ([0, 0, 100, 100], "docling")
    assert det.reject_subsuming([inner, ([0, 0, 110, 100], "pymupdf")]) == [inner, ([0, 0, 110, 100], "pymupdf")]
    big_docling = ([0, 0, 210, 100], "docling")
    assert det.reject_subsuming([inner, big_docling]) == [inner, big_docling]
    tiny = ([0, 0, 10, 100], "docling")  # < 30% of the pymupdf box
    wide = ([0, 0, 210, 100], "pymupdf")
    assert det.reject_subsuming([tiny, wide]) == [tiny, wide]


# --- detection modes: detectors are monkeypatched, no Docling or find_tables model runs ----

def fake_pymupdf(monkeypatch, boxes):
    calls = []

    def run(doc, first, last, pages=None):
        calls.append(pages)
        return {n: [list(b) for b in boxes.get(n, [])] for n in (range(first, last + 1) if pages is None else pages)}

    monkeypatch.setattr(det, "pymupdf_boxes", run)
    return calls


def test_docling_mode_uses_only_docling_boxes(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    fake_docling(monkeypatch, {1: [BOX]})
    calls = fake_pymupdf(monkeypatch, {1: [[300, 300, 400, 400]]})
    tables = det.detect(pdf, mode="docling")
    assert calls == []  # find_tables never runs
    assert [(t["page"], t["bbox"], t["found_by"]) for t in tables] == [(1, [10, 10, 200, 100], "docling")]


def test_pymupdf_mode_uses_only_pymupdf_boxes(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    docling_calls = fake_docling(monkeypatch, {1: [BOX]})
    fake_pymupdf(monkeypatch, {2: [[300, 300, 400, 400]]})
    tables = det.detect(pdf, mode="pymupdf")
    assert docling_calls == []  # Docling never runs
    assert [(t["page"], t["found_by"]) for t in tables] == [(2, "pymupdf")]


def test_hybrid_is_default_and_pairs_both_detectors(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    fake_docling(monkeypatch, {1: [BOX]})
    fake_pymupdf(monkeypatch, {1: [[12, 12, 202, 102], [300, 300, 400, 400]]})
    assert [t["found_by"] for t in det.detect(pdf)] == ["both", "pymupdf"]
    assert det.detect(pdf, mode="hybrid") == det.detect(pdf)


def test_hybrid_mode_drops_subsuming_pymupdf_box(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    fake_docling(monkeypatch, {1: [[0, 0, 100, 100]]})
    fake_pymupdf(monkeypatch, {1: [[0, 0, 210, 100]]})
    assert [t["found_by"] for t in det.detect(pdf, mode="hybrid")] == ["docling"]
    assert [t["found_by"] for t in det.detect(pdf, mode="docling")] == ["docling"]


def test_pymupdf_mode_selects_pages(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    calls = fake_pymupdf(monkeypatch, {1: [BOX], 2: [BOX], 3: [BOX]})
    tables = det.detect(pdf, (1, 3), pages=[3, 1], mode="pymupdf")
    assert calls == [[1, 3]]
    assert [t["page"] for t in tables] == [1, 3]


def test_unknown_mode_is_rejected(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    fake_docling(monkeypatch, {})
    with pytest.raises(ValueError):
        det.detect(pdf, mode="tatr")


def test_layout_model_with_pymupdf_mode_is_rejected(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "a.pdf")
    fake_docling(monkeypatch, {})
    with pytest.raises(ValueError):
        det.detect(pdf, layout_model="heron-101", mode="pymupdf")
