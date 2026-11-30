"""What a drawn page breaches of the rules a technical drawing is read by, found on the page itself.

A page is read as it was drawn, whoever drew it (this package's code, or an assistant's own SVG made a PDF): its
texts with where each stands and how tall its capitals are, and every stroked line. Nothing here knows furniture.
The rules are a standard's, each a clause of a source the knowledge holds (sources/sp-46-2003, which restates the
ISO standards on dimensioning and lettering); this module holds only how each is found on a page, and what it
finds is said with the clause it breaches:

- a figure (a dimensional value) crossed or separated by a line of the drawing (clause dimensional-values);
- lettering whose capitals are lower than the smallest nominal size (clause lettering-sizes, its param
  smallest_nominal_size, which the caller reads from the tree and passes);
- lettering set over other lettering, which leaves no space between their characters (clause lettering-legibility);
- a unit's symbol printed on more than one value of a page: a drawing uses one unit for all its dimensions and
  says it once, in a note (clause one-unit).

A check is a fact about the page, not a verdict on the piece: what to do with it is the drawer's.
"""

from __future__ import annotations

import re

MM = 72 / 25.4            # points in a millimetre
CAP = 0.716               # a capital's height over the font size (Helvetica and its like)
INSET = 0.25              # mm: a line that only touches a figure's edge does not cross it
# a figure: numbers, with what a size is written with (a unit, a multiplication sign, a count's cross)
FIGURE = re.compile(r"[\d\s.,×x/+\-±°']*\d[\d\s.,×x/+\-±°']*(mm|cm|m|kg|°)?\s*[×x]?")
# a value that carries its unit's symbol: the number, then the symbol, and nothing else
WITH_UNIT = re.compile(r"[~≈±]?\s*\d+(?:[.,]\d+)?\s*(mm|cm|m)")
CLAUSES = {"crossed": "sources/sp-46-2003/dimensional-values", "small": "sources/sp-46-2003/lettering-sizes",
           "over": "sources/sp-46-2003/lettering-legibility", "unit": "sources/sp-46-2003/one-unit"}


def _clipped(a, b, box):
    """The part of the line from a to b inside the box (x0, y0, x1, y1), or None (Liang-Barsky)."""
    x0, y0, x1, y1 = box
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if p == 0:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (a[0] + dx * t0, a[1] + dy * t0), (a[0] + dx * t1, a[1] + dy * t1)


def _segments(page) -> list[tuple]:
    """Every stroked line of the page as a reader sees it, in straight pieces ((x0, y0), (x1, y1)) in mm from its
    top left: lines, the sides of rectangles and quads, curves by their chords, each cut to the areas it is
    clipped to (by their bounding boxes: a hatching drawn across a region and clipped to it stops at its edge).
    A white stroke is no line to a reader."""
    out, clips = [], []                                     # clips: (level, box in points) of the open clip paths
    for path in page.get_drawings(extended=True):
        level = path.get("level", 0)
        while clips and clips[-1][0] >= level:
            clips.pop()
        if path.get("type") == "clip":
            r = path["scissor"]
            clips.append((level, (r.x0, r.y0, r.x1, r.y1)))
            continue
        colour = path.get("color")
        if "s" not in (path.get("type") or "") or colour is None or min(colour) > 0.97:
            continue
        for item in path["items"]:
            kind = item[0]
            if kind == "l":
                pts = [item[1], item[2]]
            elif kind == "re":
                r = item[1]
                pts = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1), (r.x0, r.y0)]
            elif kind == "qu":
                q = item[1]
                pts = [q.ul, q.ur, q.lr, q.ll, q.ul]
            elif kind == "c":
                a, b, c, d = item[1:5]
                pts = [((1 - t) ** 3 * a[0] + 3 * (1 - t) ** 2 * t * b[0] + 3 * (1 - t) * t * t * c[0] + t ** 3 * d[0],
                        (1 - t) ** 3 * a[1] + 3 * (1 - t) ** 2 * t * b[1] + 3 * (1 - t) * t * t * c[1] + t ** 3 * d[1])
                       for t in (i / 8 for i in range(9))]
            else:
                continue
            for i in range(len(pts) - 1):
                seg = ((pts[i][0], pts[i][1]), (pts[i + 1][0], pts[i + 1][1]))
                for _, box in clips:
                    seg = seg and _clipped(seg[0], seg[1], box)
                if seg:
                    out.append(((seg[0][0] / MM, seg[0][1] / MM), (seg[1][0] / MM, seg[1][1] / MM)))
    return out


def _texts(page) -> list[dict]:
    """Every text of the page set along the paper or up it: what it says, the box of its capitals in mm from the
    top left, and their height. A text set at another angle has its height alone (no box)."""
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            dx, dy = line["dir"]
            for span in line["spans"]:
                says = span["text"].strip()
                if not says:
                    continue
                x0, y0, x1, y1 = span["bbox"]
                (ox, oy), cap = span["origin"], CAP * span["size"]
                if abs(dx - 1) < 1e-3:
                    box = (x0, oy - cap, x1, oy)
                elif abs(dy + 1) < 1e-3:                    # read from the right-hand side, its baseline at the right
                    box = (ox - cap, y0, ox, y1)
                else:
                    box = None
                out.append({"says": says, "cap": cap / MM, "box": box and tuple(v / MM for v in box)})
    return out


def _through(box, a, b) -> bool:
    """Whether the line from a to b runs through the box (Liang-Barsky)."""
    x0, y0, x1, y1 = box
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if p == 0:
            if q <= 0:
                return False
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1:
            return False
    return True


def read(pdf) -> list[dict]:
    """The pages of a PDF (a path, or its bytes) as this module judges them: [{page, texts, lines}]."""
    import pymupdf

    doc = pymupdf.open(stream=pdf, filetype="pdf") if isinstance(pdf, (bytes, bytearray)) else pymupdf.open(str(pdf))
    try:
        return [{"page": n + 1, "texts": _texts(page), "lines": _segments(page)} for n, page in enumerate(doc)]
    finally:
        doc.close()


def crossed_figures(pages: list[dict]) -> list[dict]:
    """The figures a line of the drawing runs through: "dimensional values ... shall be placed in such a way
    that they are not crossed or separated by any other line on the drawing"."""
    out = []
    for p in pages:
        for t in p["texts"]:
            if not t["box"] or not FIGURE.fullmatch(t["says"]):
                continue
            x0, y0, x1, y1 = t["box"]
            box = (x0 + INSET, y0 + INSET, x1 - INSET, y1 - INSET)
            if box[0] < box[2] and box[1] < box[3] and any(_through(box, a, b) for a, b in p["lines"]):
                out.append({"page": p["page"], "figure": t["says"], "clause": CLAUSES["crossed"],
                            "says": f"page {p['page']}: a line runs through the figure \"{t['says']}\""})
    return out


def small_lettering(pages: list[dict], smallest: float) -> list[dict]:
    """The texts whose capitals are lower than `smallest` mm, the smallest nominal size of lettering."""
    out = []
    for p in pages:
        for t in p["texts"]:
            if t["cap"] < smallest - 0.05:
                out.append({"page": p["page"], "text": t["says"], "clause": CLAUSES["small"],
                            "says": f"page {p['page']}: \"{t['says'][:40]}\" is lettered {t['cap']:.1f} mm high, "
                                    f"under the smallest size of lettering, {smallest:g} mm"})
    return out


def lettering_over_lettering(pages: list[dict]) -> list[dict]:
    """The pairs of texts whose capitals stand on the same paper: lettering is legible by the space between its
    characters, and these leave none."""
    out = []
    for p in pages:
        boxed = [t for t in p["texts"] if t["box"]]
        for i, a in enumerate(boxed):
            ax0, ay0, ax1, ay1 = a["box"]
            for b in boxed[i + 1:]:
                bx0, by0, bx1, by1 = b["box"]
                if (min(ax1, bx1) - max(ax0, bx0) > INSET and min(ay1, by1) - max(ay0, by0) > INSET):
                    out.append({"page": p["page"], "texts": [a["says"], b["says"]], "clause": CLAUSES["over"],
                                "says": f"page {p['page']}: \"{a['says'][:30]}\" and \"{b['says'][:30]}\" are "
                                        "set over each other"})
    return out


def units_on_values(pages: list[dict]) -> list[dict]:
    """The pages where more than one value carries its unit's symbol: "each drawing shall use the same unit (for
    example, millimetres) for all dimensions but without showing the unit symbol", the unit said once in a note.
    A text is a value when it is a number and a unit of length and nothing else; a size said in a sentence or a
    table's cell with other words is not one."""
    out = []
    for p in pages:
        with_unit = [t["says"] for t in p["texts"] if WITH_UNIT.fullmatch(t["says"])]
        if len(with_unit) > 1:
            shown = ", ".join(f'"{s}"' for s in with_unit[:4]) + (", ..." if len(with_unit) > 4 else "")
            out.append({"page": p["page"], "values": with_unit, "clause": CLAUSES["unit"],
                        "says": f"page {p['page']}: {len(with_unit)} values carry their unit ({shown}): "
                                "say the unit once, in a note, and leave it off the values"})
    return out


def breaches(pdf, smallest: float) -> list[dict]:
    """What the pages of a PDF breach of the rules above, each {page, says, clause}."""
    pages = read(pdf)
    return (crossed_figures(pages) + lettering_over_lettering(pages) + small_lettering(pages, smallest)
            + units_on_values(pages))
