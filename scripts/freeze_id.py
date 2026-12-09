"""Release identifier: sha256 of the release files, layout model revisions, eval marks hashes.

Usage (repo root): .venv/Scripts/python.exe scripts/freeze_id.py [--out PATH] [--no-marks]
Prints one sha256 per release file (CRLF read as LF), one combined 12-char release id, the
weight revisions of the layout models and the LF-normalised hashes of the eval marks files.
Writes nothing unless --out PATH (a JSON file). --no-marks skips the eval marks hashes.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tablefinder.detect import LAYOUT_PRESETS, model_identity

RELEASE_PATTERNS = ["tablefinder/*.py", "scripts/score.py", "config/reports.yaml",
                    "config/mark_disputes.yaml", "requirements.txt"]
MARKS_FILES = ["eval/visual_inventory_marks.jsonl", "eval/table_audit_marks.jsonl"]


def lf_sha256(path):
    """sha256 of the file bytes with CRLF turned into LF."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def release_files():
    return [p for pattern in RELEASE_PATTERNS for p in sorted(ROOT.glob(pattern))]


def release_hashes():
    """{repo-relative path: sha256} of the release files."""
    return {p.relative_to(ROOT).as_posix(): lf_sha256(p) for p in release_files()}


def release_id(hashes):
    """12-char id over the sorted per-file hashes."""
    text = "".join(f"{name} {digest}\n" for name, digest in sorted(hashes.items()))
    return hashlib.sha256(text.encode("utf8")).hexdigest()[:12]


def model_revisions():
    out = {}
    for layout in [None, *LAYOUT_PRESETS]:
        name = layout or "heron"
        try:
            out[name] = model_identity(layout)
        except (RuntimeError, OSError, ValueError) as err:
            out[name] = {"error": str(err)}
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", help="write the result as JSON to this path")
    parser.add_argument("--no-marks", action="store_true", help="skip the eval marks hashes")
    args = parser.parse_args(argv)

    hashes = release_hashes()
    for name, digest in hashes.items():
        print(f"{digest}  {name}")
    release = release_id(hashes)
    print(f"release id {release}")
    models = model_revisions()
    for name, ident in models.items():
        print(f"model {name}: {ident}")
    marks = {} if args.no_marks else {p: lf_sha256(ROOT / p) for p in MARKS_FILES}
    for name, digest in marks.items():
        print(f"{digest}  {name} (eval marks, LF)")
    if args.no_marks:
        print("eval marks: skipped (--no-marks)")
    if args.out:
        result = {"release_id": release, "files": hashes, "models": models, "marks": marks}
        Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf8")
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
