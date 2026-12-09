"""Task 004 spike: column-continuity guard on split_stacked cuts, dev sets only.

Usage (repo root): .venv/Scripts/python.exe spike/task004_guard.py
Variant A: unchanged detect pipeline (split_stacked as is). Must reproduce task002_candidate.
Variant B: every cut split_stacked proposes is kept only if the guard does not veto it.
Guard (fixed rule): pymupdf words inside the box, grouped into rows (same block/line or
y-centre within 2 pt), cells split where the gap between words > 1.0 x the row's median word
height. Up to 3 nearest rows entirely above and below the cut; rows with >= 2 cells count.
Veto iff >= 2 counting rows on each side, the most common cell count above equals the one
below (>= 2; ties go to the row nearest the cut), and the representative rows (counting row
nearest the cut on each side) align cell by cell: a cell aligns if its left OR right edge is
within 4 pt of the other side's cell at the same index; aligned / max(cell counts) >= 75%.

Scoring reuses scripts/score.py (evaluate, summarise, score_page, dev_jobs). Docling is read
from cache only; a missing cache aborts the run (no inference).
Writes out/score/task004_guard.json and .md.
"""

import itertools
import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import score
from tablefinder import detect as det

ROW_TOL = 2.0
ROWS_MAX = 3
CELL_GAP = 1.0
EDGE_TOL = 4.0
ALIGN_MIN = 0.75
OUT = ROOT / "out" / "score"
CUR = None  # detections of the current job, {"A": [...], "B": [...]}
VARIANT = "A"


def patched_detect(pdf, page_range=None, layout_model=None):
    return CUR[VARIANT]


score.detect = patched_detect


def check_cache(pdf, page_range):
    folder = det.CACHE / det.sha12(pdf)
    whole = det.cache_path(folder, None, None)
    if page_range is None:
        ok = whole.exists()
    else:
        ok = det.cache_path(folder, None, page_range).exists() or whole.exists()
    if not ok:
        raise RuntimeError(f"no Docling cache for {pdf} {page_range}; refusing inference")


def words_in(words, box):
    x0, y0, x1, y1 = box
    return [w for w in words if w[0] >= x0 - 1 and w[2] <= x1 + 1 and w[1] >= y0 - 1 and w[3] <= y1 + 1]


def rows_of(words):
    """Rows of words: union of same (block, line) and y-centres within ROW_TOL. Cells per row."""
    parent = list(range(len(words)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        parent[find(a)] = find(b)

    seen = {}
    for i, w in enumerate(words):
        key = (w[5], w[6])
        if key in seen:
            union(i, seen[key])
        else:
            seen[key] = i
    yc = [(w[1] + w[3]) / 2 for w in words]
    for i in range(len(words)):
        for j in range(i + 1, len(words)):
            if abs(yc[i] - yc[j]) <= ROW_TOL:
                union(i, j)
    groups = defaultdict(list)
    for i, w in enumerate(words):
        groups[find(i)].append(w)
    rows = []
    for g in groups.values():
        g.sort(key=lambda w: w[0])
        height = statistics.median(w[3] - w[1] for w in g)
        cells = [[g[0]]]
        for prev, w in itertools.pairwise(g):
            if w[0] - prev[2] > CELL_GAP * height:
                cells.append([w])
            else:
                cells[-1].append(w)
        rows.append({
            "y0": min(w[1] for w in g),
            "y1": max(w[3] for w in g),
            "cells": [[round(min(w[0] for w in c), 1), round(max(w[2] for w in c), 1)] for c in cells],
        })
    return rows


def guard_veto(words, box, cut_y):
    """True when the cut at cut_y in box goes through one table (guard veto), with details."""
    rows = rows_of(words_in(words, box))
    above = sorted((r for r in rows if r["y1"] <= cut_y), key=lambda r: cut_y - r["y1"])[:ROWS_MAX]
    below = sorted((r for r in rows if r["y0"] >= cut_y), key=lambda r: r["y0"] - cut_y)[:ROWS_MAX]
    ca = [r for r in above if len(r["cells"]) >= 2]
    cb = [r for r in below if len(r["cells"]) >= 2]
    info = {"rows_above": [len(r["cells"]) for r in above], "rows_below": [len(r["cells"]) for r in below],
            "counting_above": [len(r["cells"]) for r in ca], "counting_below": [len(r["cells"]) for r in cb]}
    if len(ca) < 2 or len(cb) < 2:
        return False, info
    ma = Counter(len(r["cells"]) for r in ca).most_common(1)[0][0]
    mb = Counter(len(r["cells"]) for r in cb).most_common(1)[0][0]
    info.update(mode_above=ma, mode_below=mb)
    if ma != mb or ma < 2:
        return False, info
    ra, rb = ca[0]["cells"], cb[0]["cells"]
    aligned = sum(
        1 for (al, ar), (bl, br) in zip(ra, rb)
        if abs(al - bl) <= EDGE_TOL or abs(ar - br) <= EDGE_TOL
    )
    frac = aligned / max(len(ra), len(rb))
    info.update(rep_above=ra, rep_below=rb, aligned=aligned, align_fraction=round(frac, 3))
    return frac >= ALIGN_MIN, info


def page_boxes(page, pages_docling, pages_pymu, n, pdf, report, log):
    """(variant A boxes, variant B boxes) for page n, each a list of (bbox, found_by)."""
    spans = det.text_spans(page)
    words = None
    a_out, b_out = [], []
    for bbox, found_by in det.pair_page(pages_docling, pages_pymu):
        parts = det.split_stacked(spans, bbox)
        a_out += [(p, found_by) for p in parts]
        if len(parts) == 1:
            b_out.append((parts[0], found_by))
            continue
        if words is None:
            words = page.get_text("words")
        keep_parts = [parts[0]]
        for k in range(len(parts) - 1):
            cut_y = (parts[k][3] + parts[k + 1][1]) / 2
            veto, info = guard_veto(words, bbox, cut_y)
            if veto:
                log.append({"report": report, "page": n, "box": [round(v, 1) for v in bbox],
                            "cut_y": round(cut_y, 1), "rows": info, "found_by": found_by})
                last = keep_parts[-1]
                nxt = parts[k + 1]
                keep_parts[-1] = [min(last[0], nxt[0]), min(last[1], nxt[1]),
                                  max(last[2], nxt[2]), max(last[3], nxt[3])]
            else:
                keep_parts.append(parts[k + 1])
        b_out += [(p, found_by) for p in keep_parts]
    return a_out, b_out


def pipeline(pdf, page_range, report, log):
    """Detections {A, B} in detect() format for one job, mirroring detect()."""
    doc = pymupdf.open(pdf)
    try:
        first, last = (1, doc.page_count) if page_range is None else page_range
        last = min(last, doc.page_count)
        docling = det.docling_boxes(pdf, None if page_range is None else (first, last))
        pymu = det.pymupdf_boxes(doc, first, last)
        rows = {"A": [], "B": []}
        for n in range(first, last + 1):
            a_out, b_out = page_boxes(doc[n - 1], docling.get(n, []), pymu.get(n, []), n, pdf, report, log)
            for name, boxes in (("A", a_out), ("B", b_out)):
                for bbox, found_by in boxes:
                    rows[name].append((n, bbox, found_by))
        out = {}
        for name, found in rows.items():
            rs = sorted(found, key=lambda r: (r[0], r[1][1], r[1][0]))
            out[name] = [{"page": n, "bbox": [round(v, 1) for v in b], "found_by": f} for n, b, f in rs]
        return out
    finally:
        doc.close()


def classify(mark_boxes, cut_y, box):
    """Mechanical reading of marks around a cut: erroneous (one mark spans it), valid (marks on both sides)."""
    tol = 2.0
    spans_cut = any(m[1] < cut_y - tol and m[3] > cut_y + tol and score.inside_fraction(m, box) >= 0.5
                    for m in mark_boxes)
    if spans_cut:
        return "cut_through_table"
    above = any(m[3] <= cut_y + tol and score.inside_fraction(m, box) >= 0.5 for m in mark_boxes)
    below = any(m[1] >= cut_y - tol and score.inside_fraction(m, box) >= 0.5 for m in mark_boxes)
    if above and below:
        return "valid_split"
    return "inconclusive"


def page_counts(marks, dets, page):
    c = score.score_page(marks.get(page, []), [d["bbox"] for d in dets if d["page"] == page])
    return {k: c[k] for k in ("tp", "dets", "merged", "split", "partial", "missed")}


def main():
    global CUR, VARIANT
    t0 = time.perf_counter()
    jobs, _dups = score.dev_jobs(None)
    visual_names = {j[1] for j in jobs if j[0] == "visual"}
    log = []
    rows = {"A": [], "B": []}
    page_dets = {}
    for set_name, report, pdf, marks in jobs:
        pages = sorted(marks)
        n_pages = pymupdf.open(pdf).page_count
        first, last = pages[0], pages[-1]
        if last > n_pages:
            for name in rows.values():
                name.append(score.evaluate(set_name, report, pdf, marks))
            continue
        page_range = None if (first, last) == (1, n_pages) else (first, last)
        check_cache(pdf, page_range)
        print(f"job {report} ({set_name})", flush=True)
        CUR = pipeline(pdf, page_range, report, log)
        page_dets[(set_name, report)] = CUR
        for name in ("A", "B"):
            VARIANT = name
            rows[name].append(score.evaluate(set_name, report, pdf, marks))
    CUR = None

    result = {"variants": {}}
    for name in ("A", "B"):
        result["variants"][name] = {
            "sets": {s: score.summarise([r for r in rows[name] if r["set"] == s])
                     for s in ("visual", "audit")},
            "overall": score.summarise(rows[name]),
            "rows": rows[name],
        }
    baseline = json.loads((OUT / "task002_candidate.json").read_text(encoding="utf8"))
    repro = {}
    for key in ("visual", "audit", "overall"):
        ref = baseline["overall"] if key == "overall" else baseline["sets"][key]
        got = result["variants"]["A"]["overall"] if key == "overall" else result["variants"]["A"]["sets"][key]
        repro[key] = {k: (ref.get(k), got.get(k)) for k in ("tp", "fp", "merged", "split", "missed", "refs")}
        repro[key]["equal"] = all(ref.get(k) == got.get(k) for k in ("tp", "fp", "merged", "split", "missed", "refs"))
    result["reproduction_vs_task002"] = repro

    # Per-PDF changes (A -> B)
    per_pdf = []
    ra = {(r["set"], r["report"]): r for r in rows["A"] if r["status"] == "ok"}
    for r in rows["B"]:
        if r["status"] != "ok":
            continue
        a = ra[(r["set"], r["report"])]
        diff = {k: (a[k], r[k]) for k in ("tp", "fp", "fn", "merged", "split", "partial", "missed")
                if a[k] != r[k]}
        if diff:
            per_pdf.append({"set": r["set"], "report": r["report"], "changes_A_to_B": diff})
    result["per_pdf_changes"] = per_pdf

    # Vetoed cuts: scorer effect on the page, and mechanical reading of marks
    vetoes = []
    for entry in log:
        set_name = "visual" if entry["report"] in visual_names else "audit"
        pdf_marks = next(m for s, rep, _, m in jobs if rep == entry["report"] and s == set_name)
        dets = page_dets[(set_name, entry["report"])]
        n = entry["page"]
        mark_boxes = pdf_marks.get(n, [])
        before = page_counts(pdf_marks, dets["A"], n)
        after = page_counts(pdf_marks, dets["B"], n)
        entry = dict(entry, set=set_name,
                     marks_on_page=len(mark_boxes),
                     reading=classify(mark_boxes, entry["cut_y"], entry["box"]),
                     page_A=before, page_B=after)
        vetoes.append(entry)
    result["vetoes"] = vetoes
    result["runtime_seconds"] = round(time.perf_counter() - t0, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "task004_guard.json").write_text(json.dumps(result, indent=2), encoding="utf8")

    write_md(result)
    print(f"reproduction equal: {[k for k in repro if repro[k]['equal']]}")
    print(f"vetoed cuts: {len(vetoes)}; per-PDF changes: {len(per_pdf)}")
    print(f"runtime {result['runtime_seconds']} s")
    print(f"wrote {OUT / 'task004_guard.json'} and {OUT / 'task004_guard.md'}")


def write_md(result):
    lines = ["# task004 guard: column continuity veto on split_stacked cuts", "",
             f"Runtime {result['runtime_seconds']} s. Variant A = unchanged, B = guarded.", ""]
    lines += ["## Per set", "",
              "| variant | set | refs | TP | FN | R@0.5 | merged | split | partial | missed | FP | P |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name in ("A", "B"):
        v = result["variants"][name]
        for s in ("visual", "audit", "overall"):
            x = v["overall"] if s == "overall" else v["sets"][s]
            lines.append(f"| {name} | {s} | {x['refs']} | {x['tp']} | {x['fn']} | {score.fmt(x['recall'], True)} | "
                         f"{x['merged']} | {x['split']} | {x['partial']} | {x['missed']} | "
                         f"{score.fmt(x['fp'])} | {score.fmt(x['precision'], True)} |")
    lines += ["", "## Reproduction vs task002_candidate (variant A)", ""]
    for k, v in result["reproduction_vs_task002"].items():
        pairs = ", ".join(f"{f} {v[f][0]}->{v[f][1]}" for f in v if f != "equal")
        lines.append(f"- {k}: equal={v['equal']} " + pairs)
    lines += ["", "## Per-PDF changes (A -> B)", ""]
    lines += [f"- {c['set']} {c['report']}: " + ", ".join(f"{k} {a}->{b}" for k, (a, b) in c["changes_A_to_B"].items())
              for c in result["per_pdf_changes"]] or ["- none"]
    lines += ["", "## Vetoed cuts", ""]
    for c in result["vetoes"]:
        a, b = c["page_A"], c["page_B"]
        lines.append(f"- {c['set']} {c['report']} p{c['page']} box {c['box']} cut_y {c['cut_y']} "
                     f"found_by {c['found_by']} marks_on_page {c['marks_on_page']} reading {c['reading']}; "
                     f"rows: above {c['rows'].get('counting_above')} below {c['rows'].get('counting_below')} "
                     f"rep_above {c['rows'].get('rep_above')} rep_below {c['rows'].get('rep_below')} "
                     f"aligned {c['rows'].get('aligned')}; "
                     f"page TP {a['tp']}->{b['tp']}, dets {a['dets']}->{b['dets']}, "
                     f"merged {a['merged']}->{b['merged']}, split {a['split']}->{b['split']}")
    if not result["vetoes"]:
        lines.append("- none")
    (OUT / "task004_guard.md").write_text("\n".join(lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
