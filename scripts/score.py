"""Score tablefinder.detect against the eval marks, dev sets or the one-shot holdout run.

Usage (repo root): .venv/Scripts/python.exe scripts/score.py [--reports holcim,novartis]
                   [--layout-model heron-101|egret-large] [--mode hybrid|docling|pymupdf]
                   [--out NAME] [--disputes config/mark_disputes.yaml] [--audit-pages]
                   [--holdout [--force]]
Writes out/score/<name>.json and .md. Name: baseline (default heron), or the layout model name
with --layout-model, plus "-<mode>" for a non-hybrid mode; --out NAME overrides it.
Prints a summary table. Only marked pages are detected (detect(..., pages=marked)); the
Docling window is unchanged, so the counts equal a whole-window run. Non-hybrid modes are passed
to detect only when chosen, so hybrid calls are unchanged.

--holdout: scores only Rio Tinto and Volvo Group (all pages, default settings, no disputes) and
writes out/score/holdout.json and .md, with per-page audit (boxes, found_by, matches with IoU,
FN categories, FP boxes). It refuses to run if holdout.json exists, unless --force.
--audit-pages adds the same per-page audit to a dev run.

Matching, per page: mark/detection pairs with IoU >= 0.5 are taken greedily by descending
IoU; each box is used once (one-to-one). Matched pairs are TP@0.5; TP with IoU >= 0.7 are
correct@0.7.

Each unmatched mark is FN with exactly one category, first rule that holds:
  split    >= 2 detections each have >= 80% of their area inside the mark
  merged   one detection has >= 50% of the mark inside it and covers >= 2 marks
  partial  some detection overlaps the mark (overlap area > 0)
  missed   no detection overlaps the mark
Each unmatched detection is FP. FP and precision are counted only on complete sets; elsewhere
they are unknown and printed as n/a (never 0).

Sets:
  visual  visual_inventory marks of the dev PDFs (holcim, novartis). Every page is marked, so
          unmarked pages are negatives. Complete = all PDF pages marked.
  audit   blind rows of table_audit_marks for the other dev PDFs (stage "compare" is not used).
          Only marked pages are scored and only some kinds are marked: recall only.
          Holcim and novartis are skipped here, they are already scored in full as visual.
  holdout visual_inventory marks of Rio Tinto and Volvo Group, see --holdout. Complete like visual.
Rio Tinto and Volvo Group (holdout) are dropped from the dev sets when the marks are read.
--disputes PATH: detections on a disputed page (report, page, regions) that lie >= 50% inside a
region are dropped before scoring: not counted as detections, FP or in precision. Without the
option nothing changes. The marks themselves (eval/) are never edited.
Duplicate (report, page) rows: identical rows collapse to one; differing rows keep the last.
"""

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.freeze_id import release_hashes, release_id
from tablefinder.detect import LAYOUT_PRESETS, MODES, ROOT, detect, inside_fraction, iou

HOLDOUT = {"riotinto_2024_climate_scope123_report_addendum", "volvo_group_annual_report_2024"}
VISUAL = ROOT / "eval" / "visual_inventory_marks.jsonl"
AUDIT = ROOT / "eval" / "table_audit_marks.jsonl"
CONFIG = ROOT / "config" / "reports.yaml"
OUT = ROOT / "out" / "score"
MATCH_IOU, CORRECT_IOU = 0.5, 0.7
COUNT_KEYS = ["refs", "dets", "tp", "correct", "partial", "split", "merged", "missed"]
COMPLETE_SETS = ("visual", "holdout")


def match_page(marks, dets):
    """Greedy one-to-one matches [(iou, mark index, det index)] with IoU >= MATCH_IOU."""
    pairs = sorted(
        (
            (iou(m, d), i, j)
            for i, m in enumerate(marks)
            for j, d in enumerate(dets)
            if iou(m, d) >= MATCH_IOU
        ),
        reverse=True,
    )
    used_m, used_d, matched = set(), set(), []
    for value, i, j in pairs:
        if i in used_m or j in used_d:
            continue
        used_m.add(i)
        used_d.add(j)
        matched.append((value, i, j))
    return matched


def score_page(marks, dets):
    """Counts for one page: marks and detections are [x0, y0, x1, y1] lists."""
    matched = match_page(marks, dets)
    used_m = {i for _, i, _ in matched}
    out = Counter(refs=len(marks), dets=len(dets), tp=len(matched),
                  correct=sum(value >= CORRECT_IOU for value, _, _ in matched))
    for i, mark in enumerate(marks):
        if i not in used_m:
            out[missed_category(mark, dets, marks)] += 1
    return out


def page_audit(page, marks, dets):
    """Boxes, matches and FN/FP categories of one page; dets are detection dicts."""
    boxes = [d["bbox"] for d in dets]
    matched = match_page(marks, boxes)
    used_m = {i for _, i, _ in matched}
    used_d = {j for _, _, j in matched}
    return {
        "page": page,
        "marks": marks,
        "dets": [{"bbox": d["bbox"], "found_by": d.get("found_by")} for d in dets],
        "matches": [{"mark": i, "det": j, "iou": round(value, 4)} for value, i, j in matched],
        "fn": [{"mark": i, "category": missed_category(m, boxes, marks)}
               for i, m in enumerate(marks) if i not in used_m],
        "fp": [j for j in range(len(boxes)) if j not in used_d],
    }


def missed_category(mark, dets, marks):
    if sum(inside_fraction(d, mark) >= 0.8 for d in dets) >= 2:
        return "split"
    for d in dets:
        covered = sum(inside_fraction(m, d) >= 0.5 for m in marks)
        if inside_fraction(mark, d) >= 0.5 and covered >= 2:
            return "merged"
    if any(inside_fraction(mark, d) > 0 for d in dets):
        return "partial"
    return "missed"


def load_marks(path, stage=None, keep=lambda report: report not in HOLDOUT):
    """({report: {page: [bbox]}}, duplicate list) from one jsonl file, rows kept by keep()."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]
    if stage is not None:
        rows = [r for r in rows if r.get("stage") == stage]
    kept, dups = {}, []
    for r in rows:
        if not keep(r["report"]):
            continue
        key = (r["report"], r["page"])
        if key in kept:
            dups.append({"report": key[0], "page": key[1], "identical": kept[key] == r})
        kept[key] = r
    marks = defaultdict(dict)
    for (report, page), r in kept.items():
        marks[report][page] = [t["bbox"] for t in r["tables"]]
    return marks, dups


def load_config():
    return yaml.safe_load(CONFIG.read_text(encoding="utf8"))


def dev_jobs(wanted):
    cfg = load_config()
    visual, dups = load_marks(VISUAL)
    audit, audit_dups = load_marks(AUDIT, stage="blind")
    jobs = [("visual", r, cfg[r], p) for r, p in visual.items()]
    jobs += [("audit", r, cfg[r], p) for r, p in audit.items() if r not in visual]
    jobs.sort(key=lambda j: (j[0] != "visual", j[1]))
    if wanted:
        unknown = wanted - {j[1] for j in jobs}
        if unknown:
            sys.exit(f"not a dev PDF with marks: {', '.join(sorted(unknown))}")
        jobs = [j for j in jobs if j[1] in wanted]
    return jobs, dups + audit_dups


def holdout_jobs():
    cfg = load_config()
    marks, dups = load_marks(VISUAL, keep=HOLDOUT.__contains__)
    if set(marks) != HOLDOUT:
        sys.exit(f"holdout marks incomplete: found {sorted(marks)}")
    return [("holdout", r, cfg[r], marks[r]) for r in sorted(marks)], dups


def load_disputes(path):
    """{(report, page): [region]} from a disputes yaml file."""
    out = defaultdict(list)
    for d in yaml.safe_load(Path(path).read_text(encoding="utf8")):
        out[(d["report"], d["page"])].extend(d["regions"])
    return out


def drop_disputed(dets, regions):
    """Detection dicts not lying >= 50% inside a disputed region."""
    return [d for d in dets if not any(inside_fraction(d["bbox"], r) >= 0.5 for r in regions)]


def evaluate(set_name, report, pdf, marks, layout_model=None, disputes=None, mode="hybrid",
             audit=False):
    pages = sorted(marks)
    doc = pymupdf.open(pdf)
    n_pages = doc.page_count
    doc.close()
    first, last = pages[0], pages[-1]
    if last > n_pages:
        return {"report": report, "set": set_name, "status": "pdf_mismatch", "pdf_pages": n_pages,
                "marked_pages": len(pages), "range": [first, last], "missing_pages": [],
                "complete": False, "fp": None, "fn": None, "precision": None, "recall": None,
                "seconds": 0.0, **{k: None for k in COUNT_KEYS}}
    page_range = None if (first, last) == (1, n_pages) else (first, last)
    t0 = time.perf_counter()
    extra = {} if mode == "hybrid" else {"mode": mode}
    dets = defaultdict(list)
    for d in detect(pdf, page_range, layout_model, pages=pages, **extra):
        dets[d["page"]].append(d)
    counts = Counter()
    excluded = 0
    audits = []
    for page in pages:
        page_dets = dets[page]
        if disputes and (report, page) in disputes:
            page_dets = drop_disputed(page_dets, disputes[(report, page)])
            excluded += len(dets[page]) - len(page_dets)
        counts.update(score_page(marks[page], [d["bbox"] for d in page_dets]))
        if audit:
            audits.append(page_audit(page, marks[page], page_dets))
    missing = sorted(set(range(1, n_pages + 1)) - set(pages))
    complete = set_name in COMPLETE_SETS and not missing
    tp, refs = counts["tp"], counts["refs"]
    fp = counts["dets"] - tp if complete else None
    row = {
        "report": report, "set": set_name, "status": "ok", "pdf_pages": n_pages, "marked_pages": len(pages),
        "range": [first, last], "missing_pages": missing if set_name in COMPLETE_SETS else [],
        "complete": complete, "fp": fp, "fn": refs - tp,
        "precision": ratio(tp, tp + fp) if complete else None,
        "recall": ratio(tp, refs), "seconds": round(time.perf_counter() - t0, 1),
    }
    row.update({k: counts[k] for k in COUNT_KEYS})
    if disputes:
        row["disputed_excluded"] = excluded
    if audit:
        row["pages"] = audits
    return row


def ratio(a, b):
    return a / b if b else None


def summarise(rows):
    """Sums over status "ok" rows; FP and precision use complete PDFs only, recall uses all rows."""
    rows = [r for r in rows if r["status"] == "ok"]
    total = {k: sum(r[k] for r in rows) for k in COUNT_KEYS + ["fn"]}
    done = [r for r in rows if r["complete"]]
    total["fp"] = sum(r["fp"] for r in done) if done else None
    tp_done = sum(r["tp"] for r in done)
    total["precision"] = ratio(tp_done, tp_done + total["fp"]) if done else None
    total["recall"] = ratio(total["tp"], total["refs"])
    return total


def fmt(value, pct=False):
    if value is None:
        return "n/a"
    if pct:
        return f"{value * 100:.1f}%"
    return str(value)


COLUMNS = [("pdf", 34), ("set", 7), ("pages", 5), ("refs", 5), ("dets", 5), ("TP", 5), ("FP", 5),
           ("FN", 5), ("P", 7), ("R@0.5", 7), ("correct@0.7", 11), ("partial", 7), ("split", 5),
           ("merged", 6), ("missed", 6)]


def table_line(cells):
    """Fixed-width line: first column left-aligned, the rest right-aligned."""
    parts = []
    for i, (cell, (_, width)) in enumerate(zip(cells, COLUMNS)):
        text = str(cell)
        parts.append(text[:width].ljust(width) if i == 0 else text.rjust(width))
    return " ".join(parts)


def cells_for(name, set_name, pages, s):
    return [name, set_name, pages, fmt(s["refs"]), fmt(s["dets"]), fmt(s["tp"]), fmt(s["fp"]),
            fmt(s["fn"]), fmt(s["precision"], True), fmt(s["recall"], True), fmt(s["correct"]),
            fmt(s["partial"]), fmt(s["split"]), fmt(s["merged"]), fmt(s["missed"])]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reports", help="comma-separated report ids (default: all dev PDFs)")
    parser.add_argument("--layout-model", choices=sorted(LAYOUT_PRESETS),
                        help="Docling layout model (default heron); output named after it")
    parser.add_argument("--mode", choices=MODES, default="hybrid",
                        help="detector mode of tablefinder.detect (default hybrid)")
    parser.add_argument("--out", help="output file name without extension (default: model and mode)")
    parser.add_argument("--disputes", help="yaml of disputed marks (see config/mark_disputes.yaml)")
    parser.add_argument("--audit-pages", action="store_true",
                        help="add per-page boxes, matches, FN and FP to the JSON")
    parser.add_argument("--holdout", action="store_true",
                        help="one-shot holdout run (Rio Tinto, Volvo Group); writes holdout.json")
    parser.add_argument("--force", action="store_true", help="with --holdout: overwrite holdout.json")
    args = parser.parse_args(argv)
    if args.layout_model and args.mode == "pymupdf":
        parser.error("--layout-model does not apply to --mode pymupdf")
    if args.holdout and (args.reports or args.out or args.disputes):
        parser.error("--holdout takes no --reports, --out or --disputes")
    if args.holdout and (OUT / "holdout.json").exists() and not args.force:
        sys.exit(f"{OUT / 'holdout.json'} exists: the holdout is run once (use --force to overwrite)")

    if args.holdout:
        name = "holdout"
        jobs, dups = holdout_jobs()
        disputes = None
    else:
        base = args.layout_model or "baseline"
        name = args.out or (base if args.mode == "hybrid" else f"{base}-{args.mode}")
        wanted = set(args.reports.split(",")) if args.reports else None
        jobs, dups = dev_jobs(wanted)
        disputes = load_disputes(args.disputes) if args.disputes else None
    audit = args.audit_pages or args.holdout

    rows = []
    for set_name, report, pdf, marks in jobs:
        print(f"scoring {report} ({set_name}, {len(marks)} marked pages)", flush=True)
        rows.append(evaluate(set_name, report, pdf, marks, layout_model=args.layout_model,
                             disputes=disputes, mode=args.mode, audit=audit))

    sets = {
        set_name: summarise([r for r in rows if r["set"] == set_name])
        for set_name in ("visual", "audit", "holdout")
        if any(r["set"] == set_name and r["status"] == "ok" for r in rows)
    }
    overall = summarise(rows)

    lines = [cells_for(r["report"], r["set"], r["marked_pages"], r) for r in rows]
    lines += [cells_for(f"TOTAL {set_name}", set_name, "", s) for set_name, s in sets.items()]
    lines.append(cells_for("TOTAL overall", "all", "", overall))
    print(table_line([col for col, _ in COLUMNS]))
    for cells in lines:
        print(table_line(cells))
    print(f"duplicate (report, page) rows collapsed: {len(dups)}; "
          f"identical: {sum(d['identical'] for d in dups)}")
    for r in rows:
        if r["status"] == "pdf_mismatch":
            print(f"pdf_mismatch {r['report']}: marks up to page {r['range'][1]}, PDF has "
                  f"{r['pdf_pages']} pages; not scored, excluded from totals")
        if r["missing_pages"]:
            print(f"incomplete {r['set']} set {r['report']}: unmarked pages {r['missing_pages']}")

    OUT.mkdir(parents=True, exist_ok=True)
    settings = {"set": "holdout" if args.holdout else "dev", "mode": args.mode,
                "layout_model": None if args.mode == "pymupdf" else args.layout_model or "heron",
                "freeze_id": release_id(release_hashes()),
                "disputes": args.disputes}
    result = {"match_iou": MATCH_IOU, "correct_iou": CORRECT_IOU, "settings": settings, "rows": rows,
              "sets": sets, "overall": overall, "duplicates": dups}
    (OUT / f"{name}.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    md = [f"# {name} (tablefinder.detect vs eval marks)", "",
          f"Mode {args.mode}, layout {settings['layout_model']}, release id {settings['freeze_id']}.",
          "P and FP: complete sets only (visual, holdout). Audit rows are recall only (n/a).", "",
          "| " + " | ".join(col for col, _ in COLUMNS) + " |",
          "|" + "---|" * len(COLUMNS)]
    md += ["| " + " | ".join(str(c) for c in cells) + " |" for cells in lines]
    md += ["", f"Duplicate rows collapsed: {len(dups)}. Holdout (riotinto, volvo) dropped from dev sets.", ""]
    (OUT / f"{name}.md").write_text("\n".join(md), encoding="utf8")
    print(f"wrote {OUT / f'{name}.json'} and {OUT / f'{name}.md'}")


if __name__ == "__main__":
    main()
