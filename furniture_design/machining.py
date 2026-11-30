"""A machine at work on a part's cuts, drawn from its model, as the grooving step draws the jointer
(grooving.py): no sentence, one cut a frame, the instructions' one viewpoint.

What is drawn is read from the machine's tool node, nothing of it from here. Its payload says how a cut sets
it: `settings`, each a point of its model (`at`) and the measure of a cut it takes (`takes`: depth, how far
into the board's thickness from the face the cut opens on; width, how far across the board's face from the
edge the cut is measured from, to the cut's far side); `feed`, the way a part is fed, a direction in its
model's frame; and `cuts_with`, the id of the solid of its model that cuts. Each setting is the plane of the
face of its model its point lies on (a table's top, a fence's face), square to the feed: the board lies with
the face its cut opens on against the depth's plane and the edge it is measured from against the width's,
its length along the feed, its middle at the cutter; the cutting solid is moved so that it reaches the
measure past each plane.

The blocks: the marks, as sawing.sawing_frames draws them without a saw at work (frame 1); then, in half pages
of their own, four to a half page, one frame per cut, in the order the part lists them, each the machine with
the board on it (the cuts before already made, this one in red), a red arrow the way it is fed, and a close-up
per setting, tied to its point on the machine: the board's end in section against that setting's plane and
the value it is set to for this cut. A machine whose node states no settings, feed or cutting solid is not drawn at work (sawing.sawing_frames draws the marks as before)."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from reportlab.lib.colors import Color, white

from . import lineart as la
from .grooving import SIDE, VIEW, WOOD, clip, closeup, frame, letter, proj, scene_box, side_spot
from .sawing import _covers, _local, _poly_fill, box_minus
from .scene import Part, Tool
from .sheets import DIM, INK, LETTERING, MARK, THIN, _fmt

LINE = 0.28
WASTE = (0.98, 0.78, 0.76)
MEASURES = ("depth", "width")


@dataclass
class Pass:
    """A cut as a machine takes it, in the board's own frame (from its lo): the thickness axis `t`, the face
    it opens on (0 or the thickness) and its depth from that face; the axis it is measured across `a`, the
    edge it is measured from (0 or the board's side) and its width from that edge to its far side; the axis it
    runs along `r`; its box."""
    t: int
    face: float
    depth: float
    a: int
    edge: float
    width: float
    r: int
    box: tuple


def _edge(a: int, lo, hi, size, every) -> float | None:
    """The edge of axis `a` a cut is measured from: the one it reaches, else the one a cut it opens onto (its
    side on that cut's side) reaches, as every cut beside it is measured from the same edge; None when it
    reaches neither, by itself or through such cuts."""
    reach = {0.0: lo[a] <= 0.05, size[a]: hi[a] >= size[a] - 0.05}
    if reach[0.0] != reach[size[a]]:
        return 0.0 if reach[0.0] else size[a]
    if reach[0.0]:
        return None
    for side in (0.0, size[a]):
        seen, todo = [(lo, hi)], [(lo, hi)]
        while todo:
            clo, chi = todo.pop()
            for olo, ohi in every:
                if (olo, ohi) in seen:
                    continue
                meets = all(olo[i] < chi[i] - 0.05 and clo[i] < ohi[i] - 0.05 for i in range(3) if i != a)
                beside = abs(ohi[a] - clo[a]) <= 0.05 if side == 0.0 else abs(olo[a] - chi[a]) <= 0.05
                if meets and beside:
                    if (olo[a] <= 0.05) if side == 0.0 else (ohi[a] >= size[a] - 0.05):
                        return side
                    seen.append((olo, ohi))
                    todo.append((olo, ohi))
    return None


def passes(p: Part) -> list[Pass]:
    """Each of the part's cuts as a pass, in the order it lists them."""
    plan, h, v, t, size, seen, boxes = _local(p)
    T = size[t]
    every = [(lo, hi) for lo, hi, _ in boxes]
    out = []
    for lo, hi in every:
        on_lo, on_hi = lo[t] <= 0.05, hi[t] >= T - 0.05
        if on_hi or (not on_lo and any(_covers((lo, hi), c, t, hi[t], T) for c in every if c != (lo, hi))):
            face, depth = T, T - lo[t]
        elif on_lo or any(_covers((lo, hi), c, t, 0.0, lo[t]) for c in every if c != (lo, hi)):
            face, depth = 0.0, hi[t]
        else:
            face, depth = T, T - lo[t]
        spans = [ax for ax in (h, v) if lo[ax] <= 0.05 and hi[ax] >= size[ax] - 0.05]
        if len(spans) == 1:
            r = spans[0]
        elif spans:
            r = max((h, v), key=lambda ax: size[ax])
        else:
            r = max((h, v), key=lambda ax: hi[ax] - lo[ax])
        a = h if r == v else v
        from_lo, from_hi = hi[a], size[a] - lo[a]
        edge = _edge(a, lo, hi, size, every)
        if edge is None:
            edge = 0.0 if from_lo <= from_hi else size[a]
        width = from_lo if edge == 0.0 else from_hi
        out.append(Pass(t, face, round(depth, 6), a, edge, round(width, 6), r, (lo, hi)))
    return out


def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else None


def _face_normal(meshes, skip: int, at, f) -> np.ndarray | None:
    """The outward normal of the face of a solid (not the one at `skip`) that the point `at` lies on, square to
    the feed `f`; None when it lies on none."""
    at = np.asarray(at, float)
    for i, m in enumerate(meshes):
        if i == skip:
            continue
        for tri in m.f:
            a, b, c = m.v[tri[0]], m.v[tri[1]], m.v[tri[2]]
            n = _unit(np.cross(b - a, c - a))
            if n is None or abs(n @ f) > 0.05 or abs(n @ (at - a)) > 0.5:
                continue
            v0, v1, v2 = c - a, b - a, at - a           # barycentric: inside the triangle, with a margin
            d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
            den = d00 * d11 - d01 * d01
            if abs(den) < 1e-12:
                continue
            p_ = (d11 * d20 - d01 * d21) / den
            q_ = (d00 * d21 - d01 * d20) / den
            if p_ >= -1e-3 and q_ >= -1e-3 and p_ + q_ <= 1 + 1e-3:
                return n
    return None


def planes(tool: Tool) -> list[tuple[dict, np.ndarray]]:
    """Each setting of the machine that is drawn, with its plane's direction: the outward normal of the face of
    its model its point lies on (where the board lies), square to the feed and to the settings before it; one
    setting per measure, the first; a setting whose point lies on no face of its model is left out."""
    specs = tool.model.get("parts", [])
    meshes = la.solids(specs)
    ci = next((i for i, s in enumerate(specs) if s.get("id") == tool.cuts_with), -1)
    f = _unit(tool.feed)
    out: list[tuple[dict, np.ndarray]] = []
    for s in tool.settings:
        if s.get("takes") not in MEASURES or s["takes"] in [x["takes"] for x, _ in out]:
            continue
        at = s.get("at")
        if not (isinstance(at, (list, tuple)) and len(at) == 3):
            continue
        n = _face_normal(meshes, ci, at, f)
        if n is None:
            continue
        for _, other in out:
            n = n - (n @ other) * other
        n = _unit(n)
        if n is not None:
            out.append((s, n))
    return out


@dataclass
class AtWork:
    """A machine at work on one pass: its solids (the cutting one moved to the cut), the cutting solid alone,
    the board as it is before the pass and the pass's waste, all in the machine's frame; the map from the
    board's own frame to it; the pass and its values; each setting with its plane's direction."""
    solids: list
    cutter: la.Mesh
    board: list
    waste: la.Mesh
    to_machine: object
    p: Pass
    depth: float
    width: float
    settings: list          # (setting, its direction, the value it is set to)
    feed: np.ndarray


def at_work(p: Part, tool: Tool, k: int) -> AtWork:
    """The machine `tool` at work on the k-th cut of `p` (see the module's doc)."""
    model = tool.model
    specs = model.get("parts", [])
    meshes = la.solids(specs)
    ci = next(i for i, s in enumerate(specs) if s.get("id") == tool.cuts_with)
    cutter = meshes[ci]
    c = (cutter.v.min(axis=0) + cutter.v.max(axis=0)) / 2
    f = _unit(tool.feed)
    ps = passes(p)
    ps_ = ps[k]
    plan, h, v, t, size, seen, boxes = _local(p)
    dirs: dict[str, np.ndarray] = {}
    kept = []
    for s, u in planes(tool):
        dirs[s["takes"]] = u
        kept.append((s, u))
    d = dirs.get("depth")
    w = dirs.get("width")
    if d is None:
        d = _unit(np.cross(f, w)) if w is not None else _unit(np.cross(f, (1.0, 0.0, 0.0))) \
            if abs(f[0]) < 0.9 else _unit(np.cross(f, (0.0, 1.0, 0.0)))
    if w is None:
        w = _unit(np.cross(d, f))
    # the board's axes in the machine's frame: into the board from the face the cut opens on is d, from the
    # edge it is measured from is w, its length along the feed, turned and not mirrored
    R = np.zeros((3, 3))
    R[:, ps_.t] = d if ps_.face == 0 else -d
    R[:, ps_.a] = w if ps_.edge == 0 else -w
    R[:, ps_.r] = f
    if np.linalg.det(R) < 0:
        R[:, ps_.r] = -f
    o = np.zeros(3)
    face_pt = np.zeros(3)
    face_pt[ps_.t], face_pt[ps_.a] = ps_.face, ps_.edge
    lo_c, hi_c = np.asarray(ps_.box[0]), np.asarray(ps_.box[1])
    mid = (lo_c + hi_c) / 2
    for u, value in ((d, "depth"), (w, "width"), (f, "feed")):
        setting = next((s for s, uu in kept if s["takes"] == value), None)
        if setting is not None:          # the face, or the edge, on the setting's plane
            target = u @ np.asarray(setting["at"], float) - u @ (R @ face_pt)
        else:                            # the cut's middle at the cutter
            q = mid.copy()
            if value == "feed":
                q[ps_.r] = size[ps_.r] / 2
            target = u @ c - u @ (R @ q)
        o += u * target

    def to_machine(q):
        return R @ np.asarray(q, float) + o
    values = {"depth": ps_.depth, "width": ps_.width}
    shift = np.zeros(3)
    settings = []
    for s, u in kept:
        value = values[s["takes"]]
        plane = u @ np.asarray(s["at"], float)
        shift += u * (plane + value - (cutter.v @ u).max())
        settings.append((s, u, value))
    cutter = cutter.moved(by=shift)
    solids = list(meshes)
    solids[ci] = cutter
    pieces = [((0.0, 0.0, 0.0), tuple(size))]
    for q in ps[:k + 1]:
        nb = []
        for blo, bhi in pieces:
            nb += box_minus(blo, bhi, q.box[0], q.box[1])
        pieces = nb
    board = [la.box(a, b, fill=WOOD).moved(R, o) for a, b in pieces]
    waste = la.box(tuple(ps_.box[0]), tuple(ps_.box[1]), fill=WASTE).moved(R, o)
    return AtWork(solids, cutter, board, waste, to_machine, ps_, ps_.depth, ps_.width, settings, f)


def _within(cx, cy, r, x, y, label, size=2.6) -> float:
    """The middle x of a text set at (x, y), moved along so that it lies inside the circle (cx, cy, r)."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.lib.units import mm
    half = stringWidth(label, "Helvetica-Bold", size * mm) / mm / 2
    dy = max(abs(y - cy), abs(y + 0.72 * size - cy))
    room = math.sqrt(max(0.0, r * r - dy * dy)) - 0.6 - half
    return min(max(x, cx - room), cx + room) if room > 0 else cx


def _section_inside(pen, cx, cy, r, p: Part, ps: list[Pass], k: int, takes: str):
    """Inside a close-up: the board's end in section, the face the cut opens on down against the depth's plane
    (a thick line), the edge it is measured from on the right against the width's (a thick line); the cuts
    before it white, this one hatched red, the value this setting is set to dimensioned from its plane."""
    q = ps[k]
    plan, h, v, t, size, seen, boxes = _local(p)
    T, A = size[q.t], size[q.a]

    def sec(lo, hi):           # a box of the board as (x0, x1) from the edge, (y0, y1) from the face
        xs = sorted((abs(lo[q.a] - q.edge), abs(hi[q.a] - q.edge)))
        ys = sorted((abs(lo[q.t] - q.face), abs(hi[q.t] - q.face)))
        return xs, ys
    reach = max(sec(*x.box)[0][1] for x in ps[:k + 1])
    X = min(A, reach * 1.3 + 4.0)
    k_ = min(1.15 * r / X, 0.9 * r / T)
    x_r = cx + 0.5 * r                  # the edge, on the right
    y_b = cy - 0.45 * T * k_            # the face, down

    def P(x, y):
        return x_r - x * k_, y_b + y * k_
    a0, a1 = P(X, 0), P(0, T)
    pen.rect(a0[0], a0[1], a1[0] - a0[0], a1[1] - a0[1], fill=Color(*WOOD), stroke=INK, lw_=0.3)
    for j, x in enumerate(ps[:k + 1]):
        (x0, x1), (y0, y1) = sec(*x.box)
        x1 = min(x1, X)
        pts = [P(x0, y0), P(x1, y0), P(x1, y1), P(x0, y1)]
        _poly_fill(pen, pts, fill=white, stroke=INK if j == k else None, w=0.25,
                   hatch=MARK if j == k else None, step=0.8)
    pen.line(x_r, y_b - 0.2 * r, x_r, y_b + 1.1 * T * k_, 1.0, INK)          # the width's plane
    pen.line(x_r - 1.6 * r, y_b, x_r + 0.6 * r, y_b, 1.0, INK)              # the depth's plane
    (x0, x1), (y0, y1) = sec(*q.box)
    if takes == "depth":
        xm = P((x0 + min(x1, X)) / 2, 0)[0]
        top = P(0, q.depth)[1]
        over = P(0, T)[1] + 1.6             # the value over the board, a thin line down to the arrow's head
        pen.line(xm, y_b, xm, top, 0.25, DIM)
        pen.arrowhead(xm, top, 0, 1, 1.4, DIM)
        pen.arrowhead(xm, y_b, 0, -1, 1.4, DIM)
        pen.line(xm, top, xm, over - 0.4, 0.12, DIM)
        pen.text(_within(cx, cy, r, xm, over, _fmt(q.depth)), over, _fmt(q.depth), 2.6, DIM,
                 "middle", bold=True)
    else:
        yy = P(0, T)[1] + 2.2
        xl = P(q.width, 0)[0]
        pen.line(xl, yy, x_r, yy, 0.25, DIM)
        pen.arrowhead(xl, yy, -1, 0, 1.4, DIM)
        pen.arrowhead(x_r, yy, 1, 0, 1.4, DIM)
        pen.text(_within(cx, cy, r, (xl + x_r) / 2, yy + 1.4, _fmt(q.width)), yy + 1.4,
                 _fmt(q.width), 2.6, DIM, "middle", bold=True)


def f_pass(pen, b, p: Part, tool: Tool, k: int):
    """The machine at work on the k-th cut: its model, the board on it, the way it is fed, a close-up per
    setting."""
    aw = at_work(p, tool, k)
    meshes = aw.solids + aw.board + [aw.waste]
    # what the cut uses: the cutter, the planes its settings are read from (the table, the fence) and the board
    # round the cutter, NEAR times the larger of its thickness and of the cutter on each side of the cutter along
    # its length and from the edge the cut is measured from across its width; the rest of the board and of the
    # machine runs off the frame (feedback xmkScTBjwHsv1NhSXOHf:
    # "frame the cutter, the board and the fence, and leave out or crop what the cut doesn't use")
    (r0, r1), (w0, w1), near = window(aw, _local(p)[4])
    lo_, hi_ = near.min(axis=0), near.max(axis=0)
    pad = 0.15 * float((hi_ - lo_).max())
    every = np.vstack([m.v for m in meshes])
    lo_ = np.maximum(lo_ - pad, every.min(axis=0))
    hi_ = np.minimum(hi_ + pad, every.max(axis=0))
    focus = [(a, b, c) for a in (lo_[0], hi_[0]) for b in (lo_[1], hi_[1]) for c in (lo_[2], hi_[2])]
    dr = la.draw(meshes, VIEW, px=1800)
    pts = [proj(q) for q in focus]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    sb = scene_box(b)
    clip(pen, *b)
    P, _ = la.render(pen, dr, (sb[0] + 3, sb[1] + 3, sb[2] - 4, sb[3] - 9), line=LINE,
                     fit=(min(xs), min(ys), max(xs), max(ys)))
    pen.c.restoreState()

    def W(q):
        return P(*proj(q))
    plan, h, v, t, size, seen, boxes = _local(p)
    q = aw.p
    top = np.zeros(3)                   # the board's face away from the machine, its middle
    top[q.t] = size[q.t] - q.face
    top[q.a] = (w0 + w1) / 2
    clip(pen, *b)
    a0, a1 = top.copy(), top.copy()       # the way it is fed, and its letter, on the part of the board in the frame
    a0[q.r], a1[q.r] = r0 + (r1 - r0) * 0.12, r0 + (r1 - r0) * 0.42
    m0, m1 = aw.to_machine(a0), aw.to_machine(a1)
    if (m1 - m0) @ aw.feed < 0:
        m0, m1 = m1, m0
    s0, s1 = W(m0), W(m1)
    pen.line(s0[0], s0[1], s1[0], s1[1], 0.8, MARK)
    pen.arrowhead(s1[0], s1[1], s1[0] - s0[0], s1[1] - s0[1], 2.6, MARK)
    lt = top.copy()
    lt[q.r] = r0 + (r1 - r0) * 0.85
    letter(pen, W(aw.to_machine(lt)), p.mark)
    pen.c.restoreState()
    ps = passes(p)
    n = len(aw.settings)
    x, y, w, h = b
    r = min(10.5, (h - 8) / (2 * n) - 1)         # the close-ups down the side column, each in its share of it
    for i, (s, u, value) in enumerate(aw.settings):
        at = (x + w - SIDE / 2 - 1, y + h - 3 - (h - 6) * (2 * i + 1) / (2 * n))
        closeup(pen, at, r, W(s["at"]),
                lambda cx, cy, r, s=s: _section_inside(pen, cx, cy, r, p, ps, k, s["takes"]))


def machine_at_work(p: Part) -> Tool | None:
    """The machine the part's cuts are drawn at work on: the first it is made with that states how a cut sets
    it (Tool.sets)."""
    return next((t for t in p.tools if t.sets), None)


PER_BLOCK = 4      # the cuts drawn in a half page, two by two


NEAR = 2.5    # how much of the board a frame shows on each side of the cutter, in times the larger of the
              # board's thickness and of the cutter


def window(aw: "AtWork", size) -> tuple:
    """What a frame of the machine at work shows: the part of the board (of size `size` in its own frame) round
    the cutter, as (from, to) along its length and across its width, and the points in the machine's frame that
    the frame is fitted to: that part's corners, the cutter and the points its settings are read from."""
    q = aw.p
    ends = [np.zeros(3), np.zeros(3)]
    ends[1][q.r] = size[q.r]
    e0, e1 = aw.to_machine(ends[0]), aw.to_machine(ends[1])
    cutter_mid = (aw.cutter.v.min(axis=0) + aw.cutter.v.max(axis=0)) / 2
    along = float((cutter_mid - e0) @ (e1 - e0) / ((e1 - e0) @ (e1 - e0))) * size[q.r]     # the cutter, along the board
    reach = NEAR * max(size[q.t], float((aw.cutter.v.max(axis=0) - aw.cutter.v.min(axis=0)).max()))
    r0, r1 = max(0.0, along - reach), min(size[q.r], along + reach)
    w0, w1 = max(0.0, q.edge - reach), min(size[q.a], q.edge + reach)
    corners = []
    for r_ in (r0, r1):
        for t_ in (0.0, size[q.t]):
            for a_ in (w0, w1):
                c_ = np.zeros(3)
                c_[q.r], c_[q.t], c_[q.a] = r_, t_, a_
                corners.append(aw.to_machine(c_))
    near = np.vstack([np.array(corners), aw.cutter.v] + [np.asarray(s_["at"], float)[None, :] for s_, _u, _v in aw.settings])
    return (r0, r1), (w0, w1), near


def machining_frames(pen, box, p: Part, tool: Tool, first: int = 0):
    """The machine at work on the part's cuts from the `first`, up to PER_BLOCK of them, in a half page, two by
    two; each frame numbered after the marks' (1), in the order the part lists its cuts."""
    x, y, w, h = box
    ks = list(range(first, min(first + PER_BLOCK, len(p.cuts))))
    rows = math.ceil(len(ks) / 2)
    fw, fh = (w - 4) / 2, (h - 4) / 2
    for i, k in enumerate(ks):
        bx = (x + (i % 2) * (fw + 4), y + h - (i // 2 + 1) * fh - (i // 2) * 4, fw, fh)
        f_pass(pen, bx, p, tool, k)
        frame(pen, bx, k + 2)
        # the unit of the frame's settings, said once (sources/sp-46-2003/one-unit), beside its number
        pen.text(bx[0] + 9, bx[1] + bx[3] - 5.5, "(mm)", LETTERING, THIN)
    return rows
