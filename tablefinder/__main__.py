"""CLI: python -m tablefinder <pdf> [--pages 10-40] [--mode hybrid|docling|pymupdf] [--out DIR]"""

import argparse
import time
from collections import Counter
from pathlib import Path

from tablefinder.annotate import write_outputs
from tablefinder.detect import LAYOUT_PRESETS, MODES, ROOT, detect


def parse_pages(text):
    first, sep, last = text.partition("-")
    if not sep or not first.isdigit() or not last.isdigit() or int(first) < 1:
        raise argparse.ArgumentTypeError("expected A-B with 1 <= A <= B")
    if int(first) > int(last):
        raise argparse.ArgumentTypeError("expected A-B with 1 <= A <= B")
    return int(first), int(last)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tablefinder", description=__doc__.splitlines()[0])
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--pages", type=parse_pages, metavar="A-B", help="1-based, inclusive")
    parser.add_argument("--mode", choices=MODES, default="hybrid",
                        help="hybrid (default): Docling + PyMuPDF; docling or pymupdf: one detector")
    parser.add_argument("--layout-model", choices=sorted(LAYOUT_PRESETS),
                        help="Docling layout model (default heron); not with --mode pymupdf")
    parser.add_argument("--out", type=Path,
                        help="output folder (default out/<pdf stem>, or out/<pdf stem>-<mode>)")
    args = parser.parse_args(argv)

    stem = args.pdf.stem if args.mode == "hybrid" else f"{args.pdf.stem}-{args.mode}"
    out = args.out or ROOT / "out" / stem
    t0 = time.perf_counter()
    tables = detect(args.pdf, args.pages, args.layout_model, mode=args.mode)
    write_outputs(args.pdf, tables, out)
    counts = Counter(t["found_by"] for t in tables)
    print(
        f"{args.pdf.stem} [{args.mode}]: {len(tables)} tables (both {counts['both']}, "
        f"docling {counts['docling']}, pymupdf {counts['pymupdf']}), "
        f"{time.perf_counter() - t0:.1f} s -> {out}"
    )


if __name__ == "__main__":
    main()
