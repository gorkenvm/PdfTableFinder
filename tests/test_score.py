import json

from scripts.score import COUNT_KEYS, load_marks, score_page, summarise


def test_matched_pair_counts_tp_and_correct_only_from_0_7():
    mark = [0, 0, 100, 100]
    assert score_page([mark], [[0, 0, 100, 80]])["tp"] == 1  # IoU 0.8
    counts = score_page([mark], [[0, 0, 100, 80]])
    assert counts["correct"] == 1
    counts = score_page([mark], [[0, 0, 100, 65]])  # IoU 0.65
    assert (counts["tp"], counts["correct"]) == (1, 0)


def test_greedy_matching_prefers_higher_iou_and_leaves_other_as_fp():
    mark = [0, 0, 100, 100]
    dets = [[0, 0, 100, 60], [0, 0, 100, 95]]  # IoU 0.6 and 0.95
    counts = score_page([mark], dets)
    assert (counts["tp"], counts["correct"], counts["dets"] - counts["tp"]) == (1, 1, 1)


def test_one_detection_cannot_match_two_marks():
    marks = [[0, 0, 100, 100], [0, 0, 100, 100]]
    counts = score_page(marks, [[0, 0, 100, 100]])
    assert counts["tp"] == 1
    assert counts["refs"] - counts["tp"] == 1


def test_split_two_detections_inside_one_mark():
    counts = score_page([[0, 0, 100, 100]], [[0, 0, 100, 45], [0, 55, 100, 100]])
    assert (counts["tp"], counts["split"]) == (0, 1)


def test_merged_one_detection_covers_two_marks():
    marks = [[0, 0, 50, 100], [50, 0, 100, 100]]
    counts = score_page(marks, [[0, 0, 100, 120]])
    assert (counts["tp"], counts["merged"], counts["partial"]) == (0, 2, 0)


def test_partial_detection_overlaps_part_of_mark():
    counts = score_page([[0, 0, 100, 100]], [[0, 0, 100, 30]])  # IoU 0.3, inside mark
    assert (counts["tp"], counts["partial"], counts["split"], counts["merged"]) == (0, 1, 0, 0)


def test_missed_and_false_positive():
    counts = score_page([[0, 0, 10, 10]], [[500, 500, 600, 600]])
    assert (counts["tp"], counts["missed"], counts["dets"]) == (0, 1, 1)


def test_pdf_mismatch_rows_are_excluded_from_totals():
    ok = {"status": "ok", "complete": False, "fp": None, "fn": 1, **{k: 0 for k in COUNT_KEYS}}
    ok.update(refs=4, tp=3, dets=5, missed=1)
    bad = {"status": "pdf_mismatch", "complete": False, "fp": None, "fn": None,
           **{k: None for k in COUNT_KEYS}}
    total = summarise([ok, bad])
    assert (total["refs"], total["tp"], total["fn"], total["recall"]) == (4, 3, 1, 0.75)


def test_load_marks_collapses_identical_keeps_last_and_drops_holdout(tmp_path):
    path = tmp_path / "marks.jsonl"
    rows = [
        {"report": "holcim_x", "page": 1, "tables": [], "note": "a"},
        {"report": "holcim_x", "page": 1, "tables": [], "note": "a"},
        {"report": "holcim_x", "page": 2, "tables": [{"bbox": [0, 0, 1, 1]}], "note": ""},
        {"report": "holcim_x", "page": 2, "tables": [{"bbox": [0, 0, 2, 2]}, {"bbox": [5, 5, 6, 6]}]},
        {"report": "volvo_group_annual_report_2024", "page": 3, "tables": []},
    ]
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf8")
    marks, dups = load_marks(path)
    assert dict(marks) == {"holcim_x": {1: [], 2: [[0, 0, 2, 2], [5, 5, 6, 6]]}}
    assert [d["identical"] for d in dups] == [True, False]


def test_layout_model_flag_names_output_and_passes_model(tmp_path, monkeypatch):
    import pytest

    from scripts import score

    seen = []
    monkeypatch.setattr(score, "OUT", tmp_path)
    monkeypatch.setattr(score, "dev_jobs", lambda wanted: ([("visual", "x", "x.pdf", {1: []})], []))
    monkeypatch.setattr(score, "evaluate", lambda *a, **k: seen.append(k["layout_model"]) or {
        "report": "x", "set": "visual", "status": "ok", "pdf_pages": 1, "marked_pages": 1,
        "range": [1, 1], "missing_pages": [], "complete": True, "fp": 0, "fn": 0,
        "precision": None, "recall": None, "seconds": 0.0,
        **{k: 0 for k in score.COUNT_KEYS}})
    score.main(["--layout-model", "egret-large"])
    assert seen == ["egret-large"]
    assert (tmp_path / "egret-large.json").exists() and (tmp_path / "egret-large.md").exists()
    assert not (tmp_path / "baseline.json").exists()
    with pytest.raises(SystemExit):
        score.main(["--layout-model", "nope"])


def test_drop_disputed_removes_only_detections_inside_region():
    from scripts.score import drop_disputed

    regions = [[0, 0, 100, 100]]
    boxes = [[10, 10, 90, 90], [50, 0, 150, 100], [60, 0, 200, 100], [300, 300, 400, 400]]
    dets = [{"bbox": b} for b in boxes]
    # second is exactly 50% inside (kept out), third 29% (stays), fourth outside (stays)
    assert [d["bbox"] for d in drop_disputed(dets, regions)] == [[60, 0, 200, 100], [300, 300, 400, 400]]


def test_load_disputes_groups_regions_by_page(tmp_path):
    from scripts.score import load_disputes

    f = tmp_path / "d.yaml"
    f.write_text("- {report: r, page: 2, regions: [[0,0,1,1]], what: x, evidence: y}\n"
                 "- {report: r, page: 2, regions: [[2,2,3,3]], what: x, evidence: y}\n")
    assert load_disputes(f)[("r", 2)] == [[0, 0, 1, 1], [2, 2, 3, 3]]


def _fixture(tmp_path, monkeypatch, rows):
    """Patch score paths to tmp files: a 2-page PDF per report, a config, marks rows, no AUDIT."""
    import pymupdf

    from scripts import score

    pdf = tmp_path / "x.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.new_page()
    doc.save(pdf)
    cfg = tmp_path / "reports.yaml"
    reports = {r["report"] for r in rows}
    cfg.write_text("".join(f"{r}: {pdf}\n" for r in reports), encoding="utf8")
    visual = tmp_path / "visual.jsonl"
    visual.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf8")
    audit = tmp_path / "audit.jsonl"
    audit.write_text("", encoding="utf8")
    monkeypatch.setattr(score, "CONFIG", cfg)
    monkeypatch.setattr(score, "VISUAL", visual)
    monkeypatch.setattr(score, "AUDIT", audit)
    monkeypatch.setattr(score, "OUT", tmp_path / "out")
    return score


def test_mode_is_passed_to_detect_only_when_not_hybrid(tmp_path, monkeypatch):
    rows = [{"report": "holcim_x", "page": 1, "tables": [{"bbox": [0, 0, 10, 10]}]}]
    score = _fixture(tmp_path, monkeypatch, rows)
    calls = []

    def fake_detect(pdf, page_range=None, layout_model=None, pages=None, **extra):
        calls.append(extra)
        return [{"page": 1, "bbox": [0, 0, 10, 10], "found_by": "pymupdf"}]

    monkeypatch.setattr(score, "detect", fake_detect)
    score.main(["--reports", "holcim_x"])
    score.main(["--reports", "holcim_x", "--mode", "docling"])
    assert calls == [{}, {"mode": "docling"}]
    assert (tmp_path / "out" / "baseline.json").exists()
    assert (tmp_path / "out" / "baseline-docling.json").exists()
    score.main(["--reports", "holcim_x", "--mode", "pymupdf", "--out", "named"])
    assert (tmp_path / "out" / "named.json").exists()
    import json

    settings = {name: json.loads((tmp_path / "out" / f"{name}.json").read_text())["settings"]
                for name in ("baseline", "baseline-docling", "named")}
    assert settings["baseline"]["layout_model"] == "heron"
    assert settings["baseline-docling"]["layout_model"] == "heron"
    assert settings["named"]["layout_model"] is None  # pymupdf: no Docling layout model
    import pytest

    with pytest.raises(SystemExit):
        score.main(["--mode", "pymupdf", "--layout-model", "heron-101"])


def test_holdout_run_is_one_shot_and_writes_auditable_pages(tmp_path, monkeypatch):
    import pytest

    rows = [
        {"report": "riotinto_2024_climate_scope123_report_addendum", "page": 1,
         "tables": [{"bbox": [0, 0, 100, 100]}]},
        {"report": "riotinto_2024_climate_scope123_report_addendum", "page": 2, "tables": []},
        {"report": "volvo_group_annual_report_2024", "page": 1, "tables": []},
        {"report": "volvo_group_annual_report_2024", "page": 2, "tables": []},
        {"report": "holcim_x", "page": 1, "tables": [{"bbox": [0, 0, 10, 10]}]},
    ]
    score = _fixture(tmp_path, monkeypatch, rows)

    def fake_detect(pdf, page_range=None, layout_model=None, pages=None, **extra):
        out = [{"page": 1, "bbox": [0, 0, 100, 100], "found_by": "docling"}]
        out += [{"page": 2, "bbox": [200, 200, 300, 300], "found_by": "pymupdf"}]
        return [d for d in out if d["page"] in pages]

    monkeypatch.setattr(score, "detect", fake_detect)
    score.main(["--holdout"])
    result = json.loads((tmp_path / "out" / "holdout.json").read_text(encoding="utf8"))
    assert result["settings"]["set"] == "holdout" and result["settings"]["mode"] == "hybrid"
    assert result["settings"]["layout_model"] == "heron" and len(result["settings"]["freeze_id"]) == 12
    assert {r["report"] for r in result["rows"]} == score.HOLDOUT  # holcim not in the holdout run
    rio = next(r for r in result["rows"] if r["report"].startswith("riotinto"))
    assert (rio["complete"], rio["tp"], rio["fp"], rio["fn"]) == (True, 1, 1, 0)
    assert rio["precision"] == 0.5
    page1 = rio["pages"][0]
    assert page1["matches"] == [{"mark": 0, "det": 0, "iou": 1.0}]
    assert page1["dets"][0] == {"bbox": [0, 0, 100, 100], "found_by": "docling"}
    assert rio["pages"][1]["fp"] == [0] and rio["pages"][1]["dets"][0]["found_by"] == "pymupdf"
    assert (tmp_path / "out" / "holdout.md").exists()
    with pytest.raises(SystemExit):
        score.main(["--holdout"])
    score.main(["--holdout", "--force"])
    with pytest.raises(SystemExit):
        score.main(["--holdout", "--reports", "holcim_x"])


def test_freeze_hash_ignores_crlf(tmp_path):
    from scripts.freeze_id import lf_sha256, release_id

    lf, crlf = tmp_path / "a.py", tmp_path / "b.py"
    lf.write_bytes(b"x = 1\ny = 2\n")
    crlf.write_bytes(b"x = 1\r\ny = 2\r\n")
    assert lf_sha256(lf) == lf_sha256(crlf)
    assert release_id({"a": "1"}) != release_id({"a": "2"})
    assert len(release_id({"a": "1"})) == 12
