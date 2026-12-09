from pathlib import Path

import pytest

from tablefinder import __main__ as cli
from tablefinder.detect import ROOT


def run_cli(monkeypatch, argv):
    seen = {}

    def fake_detect(pdf, pages, layout_model, mode):
        seen.update(pages=pages, layout_model=layout_model, mode=mode)
        return []

    def fake_write(pdf, tables, out):
        seen["out"] = Path(out)

    monkeypatch.setattr(cli, "detect", fake_detect)
    monkeypatch.setattr(cli, "write_outputs", fake_write)
    cli.main(argv)
    return seen


@pytest.mark.parametrize("mode, folder", [
    ("hybrid", "report"),
    ("docling", "report-docling"),
    ("pymupdf", "report-pymupdf"),
])
def test_default_out_folder_per_mode(monkeypatch, mode, folder):
    seen = run_cli(monkeypatch, ["report.pdf", "--mode", mode])
    assert seen["mode"] == mode
    assert seen["out"] == ROOT / "out" / folder


def test_mode_defaults_to_hybrid_and_options_are_passed(monkeypatch, capsys):
    seen = run_cli(monkeypatch, ["report.pdf", "--pages", "3-5", "--layout-model", "egret-large"])
    assert seen["mode"] == "hybrid"
    assert seen["pages"] == (3, 5)
    assert seen["layout_model"] == "egret-large"
    assert "[hybrid]" in capsys.readouterr().out


def test_explicit_out_wins(monkeypatch, tmp_path):
    seen = run_cli(monkeypatch, ["report.pdf", "--mode", "docling", "--out", str(tmp_path)])
    assert seen["out"] == tmp_path


def test_unknown_mode_is_a_usage_error(monkeypatch):
    with pytest.raises(SystemExit):
        run_cli(monkeypatch, ["report.pdf", "--mode", "tatr"])
