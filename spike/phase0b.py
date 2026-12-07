"""Phase 0b spike (throwaway): PyMuPDF table options as the second detector.

Run from the repo root: .venv/Scripts/python.exe spike/phase0b.py
The PyMuPDF layout options need pymupdf 2.2 + pymupdf-layout, which live in a separate
scratch venv (not .venv). This script re-runs itself there with --pml <pdf> <out.json>.
Docling layout boxes are read from cache/<sha12>/docling_layout.json (never rerun).
Scoring helpers (iou, greedy_matches, load_marks, run_pymupdf, PDFS) come from spike/phase0.py.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

import pymupdf

SPIKE = Path(__file__).resolve().parent
PML_PY = Path(
    "C:/Users/gorke/AppData/Local/Temp/claude/s/759490149973/scratchpad/venv-pml/Scripts/python.exe"
)
THR = (0.5, 0.7)


def pml_worker(pdf, out_path):
    """Runs in the pymupdf-layout venv. Writes per-page predictions and seconds as JSON."""
    import pymupdf.layout  # activates the layout analyzer (loads the ONNX model)

    def layout_tables(page):
        page.get_layout()
        return [
            [float(v) for v in b[:4]]
            for b in page.layout_information
            if b[4] == "table"
        ]

    def find_lines(page):
        return [list(t.bbox) for t in page.find_tables(strategy="lines").tables]

    def find_union(page):
        return [
            list(t.bbox) for t in page.find_tables(strategy="lines", union=True).tables
        ]

    result = {"pymupdf": pymupdf.__version__, "pred": {}, "sec": {}, "pages": 0}
    for name, fn in (
        ("pml_layout_tables", layout_tables),
        ("pml_find_tables_lines", find_lines),
        ("pml_find_tables_union", find_union),
    ):
        doc = pymupdf.open(pdf)
        pred = {}
        t0 = time.perf_counter()
        for i, page in enumerate(doc, start=1):
            pred[str(i)] = fn(page)
        result["sec"][name] = time.perf_counter() - t0
        result["pred"][name] = pred
        result["pages"] = doc.page_count
        doc.close()
    Path(out_path).write_text(json.dumps(result), encoding="utf8")


def run_worker(pdf, folder):
    out = folder / "pymupdf_layout_worker.json"
    if not out.exists():
        subprocess.run(
            [str(PML_PY), str(Path(__file__).resolve()), "--pml", str(pdf), str(out)],
            check=True,
        )
    data = json.loads(out.read_text(encoding="utf8"))
    pred = {n: {int(k): v for k, v in p.items()} for n, p in data["pred"].items()}
    return pred, data["sec"], data["pages"], data["pymupdf"]


def counts(pred, marks, pages, p0):
    """Matched counts per threshold over the given pages, plus marked and predicted totals."""
    out = {
        "marked": sum(len(marks[p]) for p in pages),
        "pred": sum(len(pred.get(p, [])) for p in pages),
    }
    for thr in THR:
        out[thr] = sum(p0.greedy_matches(marks[p], pred.get(p, []), thr) for p in pages)
    return out


def merge(a, b):
    """Union of two per-page box dicts (boxes are simply concatenated)."""
    return {p: a.get(p, []) + b.get(p, []) for p in set(a) | set(b)}


def misses_found(option_pred, marks, pages, docling, p0):
    """Marked tables with no Docling box at IoU >= 0.5, and how many of them the option finds."""
    missed = found = 0
    for p in pages:
        for b in marks[p]:
            if any(p0.iou(b, d) >= 0.5 for d in docling.get(p, [])):
                continue
            missed += 1
            if any(p0.iou(b, o) >= 0.5 for o in option_pred.get(p, [])):
                found += 1
    return missed, found


def main():
    import phase0 as p0  # reuses PDFS, load_marks, run_pymupdf, scoring helpers (not changed)
    from docling_core.types.doc.document import DoclingDocument

    summary = []  # per report and option
    overall = {}  # option -> counts summed over reports
    for report, pdf in p0.PDFS.items():
        print(f"\n== {report} ==")
        marks = p0.load_marks(report)
        folder = p0.CACHE / p0.sha12(pdf)
        timings = p0.Timings(folder)
        doc_pages = pymupdf.open(pdf).page_count
        pages = sorted(p for p in marks if p <= doc_pages)

        dl_doc = DoclingDocument.load_from_json(folder / "docling_layout.json")
        docling = p0.docling_boxes(dl_doc)
        dl_sec = timings.get("docling_layout")
        options = {
            "docling_layout (cached)": (docling, dl_sec["sec"] / dl_sec["pages"])
        }

        for name, strategy in (
            ("pymupdf_lines (2.1)", "lines"),
            ("pymupdf_lines_strict (2.1)", "lines_strict"),
        ):
            pred, sec, n = p0.run_pymupdf(pdf, strategy)
            options[name] = (pred, sec / n)
            print(f"  {name}: done")

        pml, secs, n, ver = run_worker(pdf, folder)
        print(f"  pymupdf-layout worker: pymupdf {ver}")
        for name, pred in pml.items():
            options[f"{name} ({ver})"] = (pred, secs[name] / n)

        for name, (pred, spp) in options.items():
            entries = [(name, pred)]
            if name != "docling_layout (cached)":
                entries.append((f"docling + {name}", merge(docling, pred)))
            for label, pr in entries:
                c = counts(pr, marks, pages, p0)
                summary.append((report, label, spp, c))
                tot = overall.setdefault(
                    label, {"marked": 0, "pred": 0, 0.5: 0, 0.7: 0}
                )
                for key in ("marked", "pred", 0.5, 0.7):
                    tot[key] += c[key]
            if name != "docling_layout (cached)":
                m, f = misses_found(pred, marks, pages, docling, p0)
                summary.append(
                    (report, f"misses found by {name}", 0.0, {"miss": m, "found": f})
                )

    print("\n## Per report (single detector and union with Docling layout)\n")
    print("| PDF | option | s/page | pred | marked | R@0.5 | R@0.7 | P@0.5 |")
    print("|---|---|---|---|---|---|---|---|")
    for report, label, spp, c in summary:
        if "miss" in c:
            continue
        print(
            f"| {report} | {label} | {spp:.2f} | {c['pred']} | {c['marked']} | "
            f"{c[0.5] / c['marked']:.1%} | {c[0.7] / c['marked']:.1%} | "
            f"{c[0.5] / c['pred'] if c['pred'] else 0:.1%} |"
        )
    print("\n## Phase-0 Docling misses found by each option\n")
    for report, label, _, c in summary:
        if "miss" in c:
            print(f"- {report}: {label}: {c['found']} of {c['miss']} missed tables")
    print("\n## Overall over both PDFs (R@0.5 / R@0.7 / P@0.5)\n")
    for label, t in overall.items():
        print(
            f"- {label}: R@0.5 {t[0.5]}/{t['marked']} = {t[0.5] / t['marked']:.1%}; "
            f"R@0.7 {t[0.7] / t['marked']:.1%}; P@0.5 {t[0.5] / t['pred']:.1%} ({t['pred']} boxes)"
        )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--pml"]:
        pml_worker(sys.argv[2], sys.argv[3])
    else:
        main()
