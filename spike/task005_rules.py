"""Task 005 rejected candidate: rule (b), alignment proposal for borderless text tables.

Measured on all dev sets (out/score/task005_var_b.json): +3 TP (Holcim), visual FP 41 -> 79, precision
68.0% -> 53.3%; rejected. To re-measure: paste into tablefinder/detect.py (needs inside_fraction) and
call alignment_boxes(page, existing_boxes) after pair_page; spike/task005_runner.py patches it in.
"""

from tablefinder.detect import inside_fraction

ALIGN_ROWS = 3  # rule (b): minimum consecutive multi-cell rows
ALIGN_EDGES = 2  # minimum shared left edges...
ALIGN_EDGE_ROWS = 3  # ...each shared by this many rows
ALIGN_DIGITS = 0.25  # share of block words with a digit, or a ruled/filled drawing
ALIGN_RULE_WIDTH = 0.4  # share of the block width a drawing must span


def median(values):
    values = sorted(values)
    return values[len(values) // 2]


def alignment_boxes(page, existing):
    """Rule (b): boxes of borderless text tables, found from aligned word columns.

    Words are grouped to rows (centre within 3 pt of the row mean) and rows to cells (gap
    <= 2 median word heights). A block is >= ALIGN_ROWS consecutive rows (gap <= 2 median row
    heights) of >= 2 cells, with >= ALIGN_EDGES cell left edges (4 pt tolerance, >= 30 pt
    apart) each shared by >= ALIGN_EDGE_ROWS rows. Blocks >= 50% inside an existing box are
    skipped; others need digits in >= ALIGN_DIGITS of their words or a ruled/filled drawing
    (height < 3 pt, or filled and >= 3 pt high, within 3 pt vertically of the block) spanning
    >= ALIGN_RULE_WIDTH of its width. Returns the union boxes of the words of accepted blocks.
    """
    words = [w for w in page.get_text("words") if w[4].strip()]
    if len(words) < 6:
        return []
    cell_gap = 2 * median([w[3] - w[1] for w in words])
    rows = []
    for w in sorted(words, key=lambda w: (w[1] + w[3]) / 2):
        cy = (w[1] + w[3]) / 2
        if rows and abs(cy - rows[-1]["cy"] / len(rows[-1]["w"])) <= 3:
            rows[-1]["w"].append(w)
            rows[-1]["cy"] += cy
        else:
            rows.append({"w": [w], "cy": cy})
    for r in rows:
        r["w"].sort(key=lambda w: w[0])
        r["y0"], r["y1"] = min(w[1] for w in r["w"]), max(w[3] for w in r["w"])
        cells = [[r["w"][0][0], r["w"][0][2]]]
        for w in r["w"][1:]:
            if w[0] - cells[-1][1] <= cell_gap:
                cells[-1][1] = max(cells[-1][1], w[2])
            else:
                cells.append([w[0], w[2]])
        r["edges"] = [c[0] for c in cells]
    line_gap = 2 * median([r["y1"] - r["y0"] for r in rows])
    blocks, cur = [], []
    for r in rows:
        if len(r["edges"]) < 2 or (cur and r["y0"] - cur[-1]["y1"] > line_gap):
            if len(cur) >= ALIGN_ROWS:
                blocks.append(cur)
            cur = []
        if len(r["edges"]) >= 2:
            cur.append(r)
    if len(cur) >= ALIGN_ROWS:
        blocks.append(cur)

    out, drawings = [], None
    for block in blocks:
        clusters = []  # [centre, rows]
        for i, r in enumerate(block):
            for e in r["edges"]:
                for c in clusters:
                    if abs(c[0] - e) <= 4:
                        c[1].add(i)
                        break
                else:
                    clusters.append([e, {i}])
        shared = sorted(c[0] for c in clusters if len(c[1]) >= ALIGN_EDGE_ROWS)
        if len(shared) < ALIGN_EDGES or shared[-1] - shared[0] < 30:
            continue
        bw = [w for r in block for w in r["w"]]
        box = [min(w[0] for w in bw), min(w[1] for w in bw), max(w[2] for w in bw), max(w[3] for w in bw)]
        if any(inside_fraction(box, e) >= 0.5 for e in existing):
            continue
        if sum(any(ch.isdigit() for ch in w[4]) for w in bw) >= ALIGN_DIGITS * len(bw):
            out.append(box)
            continue
        if drawings is None:
            drawings = [d["rect"] for d in page.get_drawings()
                        if d["rect"].height < 3 or d.get("fill") is not None]
        for rect in drawings:
            if rect.y0 >= box[1] - 3 and rect.y1 <= box[3] + 3:
                width = min(rect.x1, box[2]) - max(rect.x0, box[0])
                if width >= ALIGN_RULE_WIDTH * (box[2] - box[0]):
                    out.append(box)
                    break
    return out
