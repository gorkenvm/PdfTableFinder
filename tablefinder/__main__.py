"""CLI: python -m tablefinder <pdf> [--pages 10-40] [--out out/<name>]"""

import argparse
import time
from collections import Counter
from pathlib import Path

from tablefinder.annotate import write_outputs
from tablefinder.detect import ROOT, detect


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
    parser.add_argument("--out", type=Path, help="output folder (default out/<pdf stem>)")
    args = parser.parse_args(argv)

    out = args.out or ROOT / "out" / args.pdf.stem
    t0 = time.perf_counter()
    tables = detect(args.pdf, args.pages)
    write_outputs(args.pdf, tables, out)
    counts = Counter(t["found_by"] for t in tables)
    print(
        f"{args.pdf.stem}: {len(tables)} tables (both {counts['both']}, "
        f"docling {counts['docling']}, pymupdf {counts['pymupdf']}), "
        f"{time.perf_counter() - t0:.1f} s -> {out}"
    )


if __name__ == "__main__":
    main()
