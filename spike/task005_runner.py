"""Task 005 (historic: rule (a) is now always on in detect.py, rule (b) lives in task005_rules.py): score variants of the candidate rules (a)/(b) by patching tablefinder.detect.

Usage: .venv/Scripts/python.exe spike/task005_runner.py a|b|ab   (writes out/score/task005_var_<v>.json)
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import score

from tablefinder import detect as det

variant = sys.argv[1]
det.RULE_A, det.RULE_B = "a" in variant, "b" in variant
cost = {"a": 0.0, "b": 0.0}


def timed(name, fn):
    def wrapper(*args):
        t = time.perf_counter()
        try:
            return fn(*args)
        finally:
            cost[name] += time.perf_counter() - t
    return wrapper


det.reject_subsuming = timed("a", det.reject_subsuming)
det.alignment_boxes = timed("b", det.alignment_boxes)
jobs, _ = score.dev_jobs(None)
rows = []
for set_name, report, pdf, marks in jobs:
    print("scoring", report, flush=True)
    before = dict(cost)
    row = score.evaluate(set_name, report, pdf, marks)
    row["rule_s"] = {k: round(cost[k] - before[k], 2) for k in cost}
    row["pages_scored"] = len(marks)
    rows.append(row)
(ROOT / "out" / "score" / f"task005_var_{variant}.json").write_text(
    json.dumps({"rows": rows, "sets": {n: score.summarise([r for r in rows if r["set"] == n])
                                       for n in ("visual", "audit")},
                "overall": score.summarise(rows), "cost": cost}, indent=1), encoding="utf8")
print("done", cost)
