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

The blocks: the marks, as sawing.sawing_frames draws them without a saw at work and without a saw's order
(frame 1); then, in half pages of their own, two to a half page, one frame per pass, in the order they are worked
(setups), each the machine with the board on it (the cuts before already made, this one in red), a red arrow the
way it is fed, one section with the values the machine is set to and the pads that hold the board, and the pass
seen from above. What keeps a pass safe is drawn as the Health and Safety Executive's sheet on vertical spindle
moulders says it (sources/hse-wis18): the fence one face across the cutter, the cutter turning against the feed,
the pads, the stop of a cut that stops short. A machine whose node states no settings, feed or cutting solid is not drawn at work (sawing.sawing_frames draws the marks as before)."""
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
    runs along `r`; its box. As a machine is set for it (setups), `t` is the axis square to the plane its depth
    is set from (the table) and `face` the side of the board on it, `a` the axis square to the plane its width
    is set from (the fence) and `edge` the side against it; `base` is how far from the depth's plane the cutter
    starts, when it does not start on it."""
    t: int
    face: float
    depth: float
    a: int
    edge: float
    width: float
    r: int
    box: tuple
    base: float = 0.0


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


def _section(q: Pass, box) -> tuple:
    """A box of the board in a pass's section: (from, to) from the pass's edge, (from, to) from its face."""
    lo, hi = box
    return (tuple(sorted((abs(lo[q.a] - q.edge), abs(hi[q.a] - q.edge)))),
            tuple(sorted((abs(lo[q.t] - q.face), abs(hi[q.t] - q.face)))))


def _way_in_is_open(q: Pass, before: list) -> bool:
    """Whether a cutter that comes out of the width's plane (a fence) reaches the pass's cut through no wood the
    board keeps: everything between that plane and the cut, over the cut's own height, is cut away already by
    the cuts `before` it (boxes)."""
    from shapely.geometry import box as rect
    from shapely.ops import unary_union
    (x0, _x1), (y0, y1) = _section(q, q.box)
    if x0 <= 0.05:
        return True
    gone = unary_union([rect(xs[0], ys[0], xs[1], ys[1]) for xs, ys in (_section(q, c) for c in before)]) \
        if before else None
    way = rect(0.0, y0, x0, y1)
    return (way.difference(gone).area if gone is not None else way.area) < 0.01


def _from_the_width_plane(tool: Tool) -> bool:
    """Whether the machine's cutter comes out of the plane its width is set from (a spindle moulder's cutter
    through its fence), its middle behind that plane, and not up out of the plane its depth is set from (a
    router's bit through its table)."""
    specs = tool.model.get("parts", [])
    cutter = la.solids(specs)[next(i for i, s_ in enumerate(specs) if s_.get("id") == tool.cuts_with)]
    mid = (cutter.v.min(axis=0) + cutter.v.max(axis=0)) / 2
    for s_, u in planes(tool):
        if s_["takes"] == "width":
            return float(u @ mid) < float(u @ np.asarray(s_["at"], float)) - 0.05
    return False


def setups(p: Part, tool: Tool) -> list[Pass]:
    """Each of the part's cuts as `tool` is set for it. A cutter that comes out of the fence removes everything
    between the fence and the cut's far side over its height: where the board keeps wood there (a groove beside a
    shallower rebate), the pass as passes() reads it would cut that wood away, so the board is stood on the edge
    the cut is measured from, the face the cut opens on against the fence: the cutter then stands out of the
    fence by the cut's depth, its top as high over the table as the cut's far side is from the edge, its
    underside (base) as high as the cut's near side. A pass no such setup opens the way to is left as read.
    The passes are in the order they are worked: as the part lists its cuts, a pass that stands the board on its
    edge before the others."""
    out = passes(p)
    if not _from_the_width_plane(tool):
        return out
    on_edge = []
    for k, q in enumerate(out):
        before = [c.box for c in out[:k]]
        if _way_in_is_open(q, before):
            continue
        (x0, x1), (_y0, y1) = _section(q, q.box)
        stood = Pass(q.a, q.edge, round(x1, 6), q.t, q.face, round(y1, 6), q.r, q.box, round(x0, 6))
        if _way_in_is_open(stood, before):
            out[k] = stood
            on_edge.append(k)
    # a board stood on its edge is held by that edge on the table and by its face on the fence: it is cut so
    # first, while both are whole, before the cuts that take them away (sources/hse-wis18/support), where the
    # cutter's way in is open without those cuts
    order: list[int] = []
    for k in on_edge:
        if _way_in_is_open(out[k], [out[j].box for j in order]):
            order.append(k)
    return [out[k] for k in order] + [q for k, q in enumerate(out) if k not in order]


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
    up: np.ndarray = None   # out of the plane the depth is set from (the table), toward the board
    out: np.ndarray = None  # out of the plane the width is set from (the fence), toward the board


def at_work(p: Part, tool: Tool, k: int) -> AtWork:
    """The machine `tool` at work on the k-th cut of `p` (see the module's doc)."""
    model = tool.model
    specs = model.get("parts", [])
    meshes = la.solids(specs)
    ci = next(i for i, s in enumerate(specs) if s.get("id") == tool.cuts_with)
    cutter = meshes[ci]
    c = (cutter.v.min(axis=0) + cutter.v.max(axis=0)) / 2
    f = _unit(tool.feed)
    ps = setups(p, tool)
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
    return AtWork(solids, cutter, board, waste, to_machine, ps_, ps_.depth, ps_.width, settings, f, d, w)


def _within(cx, cy, r, x, y, label, size=2.6) -> float:
    """The middle x of a text set at (x, y), moved along so that it lies inside the circle (cx, cy, r)."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.lib.units import mm
    half = stringWidth(label, "Helvetica-Bold", size * mm) / mm / 2
    dy = max(abs(y - cy), abs(y + 0.72 * size - cy))
    room = math.sqrt(max(0.0, r * r - dy * dy)) - 0.6 - half
    return min(max(x, cx - room), cx + room) if room > 0 else cx


PICTURE, PANEL = 0.40, 0.33      # the shares of a frame's width its machine's picture and its section take
PAD = (0.93, 0.95, 0.97)


def _shown(q: Pass, size, ps: list[Pass], k: int) -> tuple[float, float]:
    """How much of the board a pass's section shows: out of the fence and up from the table, as much as the cuts
    made so far need, the whole board where that is nearly all of it."""
    reach = max(_section(q, c.box)[0][1] for c in ps[:k + 1])
    rise = max(_section(q, c.box)[1][1] for c in ps[:k + 1])
    out, up = reach * 1.4 + 5.0, rise * 1.4 + 5.0
    return (size[q.a] if size[q.a] <= 1.5 * out else out), (size[q.t] if size[q.t] <= 1.5 * up else up)


def pads(q: Pass, size, ps: list[Pass], k: int) -> list[str]:
    """The pressure pads a pass's section draws (sources/hse-wis18/pressure-pads): one over the board where the
    section shows its top, one beside it where the section shows its side away from the fence. A panel lying
    flat has the one over it; a panel on its edge the one beside it, which holds it to the fence."""
    X, T = _shown(q, size, ps, k)
    return (["top"] if T >= size[q.t] - 0.05 else []) + (["side"] if X >= size[q.a] - 0.05 else [])


def _pad(pen, x, y, w, h, to):
    """A pressure pad on paper, the rectangle (x, y, w, h), and its arm to the point `to` it is held from."""
    cx, cy = x + w / 2, y + h / 2
    if w >= h:                                   # over the board: the arm goes up, then across to the fence
        pen.line(cx, y + h, cx, to[1], 0.35, INK)
        pen.line(cx, to[1], to[0], to[1], 0.35, INK)
    else:                                        # beside it: the arm goes out, then down to the table
        pen.line(x, cy, to[0], cy, 0.35, INK)
        pen.line(to[0], cy, to[0], to[1], 0.35, INK)
    pen.rect(x, y, w, h, fill=Color(*PAD), stroke=INK, lw_=0.35)


def turn_of(aw: "AtWork") -> tuple[int, int]:
    """Seen from above with the fence at the top, the reader standing before it: the way the board is fed (+1 to
    the right, -1 to the left) and the way the cutter turns (+1 anticlockwise, -1 clockwise), which is against
    the feed where it cuts (sources/hse-wis18/against-rotation): fed to the left, its edge in the board moves to
    the right."""
    right = np.cross(-aw.out, aw.up)
    way = 1 if float(aw.feed @ right) > 0 else -1
    return way, -way


def stops(aw: "AtWork", size) -> list[str]:
    """The stops a pass needs (sources/hse-wis18/stopped-cut): none for a cut that runs the board's length; a
    front stop, which the board's leading end comes to, for one that starts at that end and stops short; a back
    stop, which the board's trailing end is set against before it is brought onto the cutter, for one that
    begins in the board and runs out at that end; both for a cut that reaches neither end."""
    q = aw.p
    L = size[q.r]
    at0, at1 = q.box[0][q.r] <= 0.05, q.box[1][q.r] >= L - 0.05
    if at0 and at1:
        return []
    e = [np.zeros(3), np.zeros(3)]
    e[1][q.r] = L
    leads_at_1 = float((aw.to_machine(e[1]) - aw.to_machine(e[0])) @ aw.feed) > 0
    lead, trail = (at1, at0) if leads_at_1 else (at0, at1)
    return ["front"] if lead else ["back"] if trail else ["back", "front"]


def _stop(pen, x, y, w, h):
    """A stop on paper: a dark block fixed to the fence, in the board's way."""
    pen.rect(x, y, w, h, fill=Color(0.25, 0.25, 0.25), stroke=INK, lw_=0.3)


def _false_fence(pen, x0, x1, y):
    """The fence on a plan, one unbroken face across the cutter (sources/hse-wis18/false-fence)."""
    pen.line(x0, y, x1, y, 1.0, INK)


def _turn_arrow(pen, cx, cy, r, turn):
    """The way the cutter turns, an arc round the half of it behind the fence, ending in an arrowhead."""
    a0, a1 = (30.0, 150.0) if turn > 0 else (150.0, 30.0)
    pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / 12)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / 12)))
           for i in range(13)]
    for a, b in zip(pts, pts[1:]):
        pen.line(a[0], a[1], b[0], b[1], 0.45, INK)
    t = math.radians(a1)
    pen.arrowhead(pts[-1][0], pts[-1][1], -math.sin(t) * turn, math.cos(t) * turn, 2.4, INK)


def _break(pen, x, y0, y1):
    """A board that goes on past what is drawn, at x between y0 and y1."""
    pen.line(x, y0 - 0.8, x, y1 + 0.8, 0.7, white)
    pen.line(x, y0 - 0.8, x, y1 + 0.8, 0.2, INK, [0.8, 0.6])


def _plan(pen, box, aw: "AtWork", size, pads_: list[str]):
    """A pass seen from above, in `box` (x, y, w, h), not to scale: the fence at the top, one face across the
    cutter; the cutter coming through it and the way it turns; the board against the fence and the way it is
    fed, in red; the pad beside it when the pass has one; and, for a cut that stops short, its stop on the fence,
    the cut hatched from the board's end to where the cutter stands in it, with its length."""
    x, y, w, h = box
    way, turn = turn_of(aw)
    need = stops(aw, size)
    cx, yf = x + w / 2, y + h * 0.56
    R, OUT, BAND, END = 6.5, 3.5, 9.0, 15.0      # the cutter's radius, how far it stands out, the board, its end
    half = math.sqrt(R * R - (R - OUT) ** 2)     # half the length the cutter takes of the fence's face
    x0, x1 = x + 2.5, x + w - 2.5
    ends = {"front": cx + way * END, "back": cx - way * END}
    b0, b1 = x0, x1                               # the board, from the left to the right
    one = need[0] if len(need) == 1 else None
    if one == "front":
        b0, b1 = (x0, ends["front"]) if way > 0 else (ends["front"], x1)
    elif one == "back":
        b0, b1 = (ends["back"], x1) if way > 0 else (x0, ends["back"])
    pen.rect(b0, yf - BAND, b1 - b0, BAND, fill=Color(*WOOD), stroke=INK, lw_=0.35)
    for at in (b0, b1):
        if at in (x0, x1):
            _break(pen, at, yf - BAND, yf)
    if one:                                       # the cut, from the board's end to the cutter's far side in it
        e = ends[one]
        c = cx - way * half if one == "front" else cx + way * half
        lo_, hi_ = min(e, c), max(e, c)
        _poly_fill(pen, [(lo_, yf - OUT), (hi_, yf - OUT), (hi_, yf), (lo_, yf)], fill=white, stroke=INK, w=0.3,
                   hatch=MARK, step=1.0)
        yy = yf - BAND - 3.5
        for at in (lo_, hi_):
            pen.line(at, yf - BAND - 0.8, at, yy - 1.2, 0.13, DIM)
        pen.line(lo_, yy, hi_, yy, 0.25, DIM)
        pen.arrowhead(lo_, yy, -1, 0, 1.6, DIM)
        pen.arrowhead(hi_, yy, 1, 0, 1.6, DIM)
        run = abs(aw.p.box[1][aw.p.r] - aw.p.box[0][aw.p.r])
        pen.text((lo_ + hi_) / 2, yy - 4.2, _fmt(run), 3.2, DIM, "middle", bold=True)
    pen.circle(cx, yf + R - OUT, R, fill=Color(0.72, 0.72, 0.72), stroke=INK, w=0.35)
    pen.circle(cx, yf + R - OUT, 0.5, fill=INK, stroke=INK, w=0.1)
    _false_fence(pen, x0, x1, yf)
    _turn_arrow(pen, cx, yf + R - OUT, R + 2.6, turn)
    for name in need:                             # a stop, on the fence, the board's end against it
        e = ends[name]
        out = way if name == "front" else -way
        _stop(pen, min(e, e + out * 3.0), yf - 6.0, 3.0, 6.0)
    if "side" in pads_:
        _pad(pen, cx - 7.0, yf - BAND - 2.6, 14.0, 2.3, (cx, yf - BAND - 2.6)) if not one else None
    if "back" in need:                            # brought onto the cutter first, its end against the back stop
        ax = cx + way * 10.5
        pen.line(ax, yf - BAND - 6.5, ax, yf - BAND - 1.6, 1.1, MARK)
        pen.arrowhead(ax, yf - BAND - 1.6, 0, 1, 3.2, MARK)
    # the way it is fed, on the board, clear of the cut
    side = way if one == "back" else -way
    a, b_ = cx + side * 19.0, cx + side * 9.5
    if (b_ - a) * way < 0:
        a, b_ = b_, a
    a, b_ = max(x0 + 1.5, min(x1 - 1.5, a)), max(x0 + 1.5, min(x1 - 1.5, b_))
    ya = yf - BAND + 2.8
    pen.line(a, ya, b_, ya, 1.1, MARK)
    pen.arrowhead(b_, ya, way, 0, 3.2, MARK)


def _settings_section(pen, box, p: Part, ps: list[Pass], k: int, takes: set):
    """What a pass sets, in one section of the board seen along the way it is fed, in `box` (x, y, w, h): the
    board's end, the face the cut opens on down on the depth's plane (the table, a thick line), the edge it is
    measured from on the right against the width's plane (the fence, a thick line); the cuts before it white,
    this one hatched red, and the cutter that makes it coming out of the fence over the table, in grey. Each
    value the machine takes (`takes`: depth, width) is dimensioned from its plane, outside the board: how high
    the cutter stands over the table, at the right; how far it stands out of the fence, under the table."""
    x, y, w, h = box
    q = ps[k]
    plan, h_, v_, t_, size, seen, boxes = _local(p)
    A = size[q.a]

    def sec(lo, hi):           # a box of the board as (x0, x1) from the edge, (y0, y1) from the face
        return _section(q, (lo, hi))
    X, T = _shown(q, size, ps, k)                        # as much of the board as the cuts need
    held = pads(q, size, ps, k)
    # room behind the fence, left, under, over
    BACK, LEFT, UNDER, OVER = (22.0 if q.base else 16.0), (9.0 if "side" in held else 3.0), 11.0, \
        (9.0 if "top" in held else 5.0)
    k_ = min((w - BACK - LEFT) / X, (h - UNDER - OVER) / (T * 1.2))
    x_r = x + w - BACK                                   # the fence
    y_b = y + UNDER + (h - UNDER - OVER - T * 1.2 * k_) / 2          # the table

    def P(a_, b_):
        return x_r - a_ * k_, y_b + b_ * k_
    a0, a1 = P(X, 0), P(0, T)
    pen.rect(a0[0], a0[1], a1[0] - a0[0], a1[1] - a0[1], fill=Color(*WOOD), stroke=INK, lw_=0.35)
    if X < A - 0.05:                                     # the board goes on past the section
        pen.line(a0[0], a0[1] - 0.8, a0[0], a1[1] + 0.8, 0.7, white)
        pen.line(a0[0], a0[1] - 0.8, a0[0], a1[1] + 0.8, 0.2, INK, [0.8, 0.6])
    if T < size[q.t] - 0.05:                             # and up past it
        pen.line(a0[0] - 0.8, a1[1], a1[0] + 0.8, a1[1], 0.7, white)
        pen.line(a0[0] - 0.8, a1[1], a1[0] + 0.8, a1[1], 0.2, INK, [0.8, 0.6])
    for j, c in enumerate(ps[:k + 1]):
        (x0, x1), (y0, y1) = sec(*c.box)
        x1 = min(x1, X)
        _poly_fill(pen, [P(x0, y0), P(x1, y0), P(x1, y1), P(x0, y1)], fill=white, stroke=INK if j == k else None,
                   w=0.3, hatch=MARK if j == k else None, step=1.0)
    (x0, x1), (y0, y1) = sec(*q.box)
    top = P(0, q.depth)[1]
    far = P(q.width, 0)[0]
    # the cutter: behind the fence, from its underside (on the table, or `base` over it) to as high as the cut goes
    under = P(0, q.base)[1]
    pen.rect(x_r, under, 8.0, top - under, fill=Color(0.72, 0.72, 0.72), stroke=INK, lw_=0.35)
    pen.line(x_r + 8.0, y_b - 1.5, x_r + 8.0, max(top, y_b + T * k_) + 2.5, 0.2, INK, [2.0, 0.8])   # its axis
    pen.line(x + 1.5, y_b, x + w - 1.5, y_b, 1.0, INK)                                   # the table
    pen.line(x_r, top, x_r, y_b + T * 1.2 * k_, 1.0, INK)                                # the fence, over the cutter
    if q.base:
        pen.line(x_r, y_b, x_r, under, 1.0, INK)                                         # and under it
    if "top" in held:                                    # the pad over the board, held from the fence
        wide = min(13.0, (x_r - a0[0]) * 0.8)
        _pad(pen, x_r - 0.8 - wide, a1[1] + 0.4, wide, 2.6, (x_r, a1[1] + 5.6))
    if "side" in held:                                   # the pad beside it, held from the table
        tall = min(12.0, (a1[1] - a0[1]) * 0.8)
        _pad(pen, a0[0] - 3.0, y_b + 0.8, 2.6, tall, (a0[0] - 6.0, y_b))

    def rise_of(xd, upto, value, clear_of=None):
        """How high over the table something stands, dimensioned on a line at xd, its value along the line, over
        the height `clear_of` when given (where another dimension's line runs across)."""
        pen.line(x_r + 8.6, upto, xd + 1.2, upto, 0.13, DIM)
        pen.line(xd, y_b, xd, upto, 0.25, DIM)
        if upto - y_b >= 5:
            pen.arrowhead(xd, upto, 0, 1, 1.6, DIM)
            pen.arrowhead(xd, y_b, 0, -1, 1.6, DIM)
            low = y_b if clear_of is None else clear_of
            pen.text(xd - 0.9, (low + upto) / 2, value, 3.2, DIM, "middle", bold=True, angle=90)
        else:                                            # too short for arrows inside: one from over it, pointing down
            pen.line(xd, upto, xd, upto + 4.5, 0.25, DIM)
            pen.arrowhead(xd, upto, 0, -1, 1.6, DIM)
            pen.text(xd - 0.9, upto + 5.5, value, 3.2, DIM, "start", bold=True, angle=90)
    if "depth" in takes:
        if q.base:        # the underside on the line nearer the cutter, the top on the outer one, its value over it
            rise_of(x_r + 13.0, under, _fmt(q.base))
            rise_of(x_r + 18.5, top, _fmt(q.depth), clear_of=under + 0.6)
        else:
            rise_of(x_r + 13.0, top, _fmt(q.depth))
    if "width" in takes:
        yy = y_b - 4.0
        for at in (far, x_r):
            pen.line(at, y_b - 0.8, at, yy - 1.2, 0.13, DIM)
        pen.line(far, yy, x_r, yy, 0.25, DIM)
        if x_r - far >= 5:
            pen.arrowhead(far, yy, -1, 0, 1.6, DIM)
            pen.arrowhead(x_r, yy, 1, 0, 1.6, DIM)
        else:
            pen.line(far - 4.5, yy, far, yy, 0.25, DIM)
            pen.arrowhead(far, yy, 1, 0, 1.6, DIM)
        pen.text((far + x_r) / 2, yy - 4.2, _fmt(q.width), 3.2, DIM, "middle", bold=True)
    return (x_r, y_b)


def f_pass(pen, b, p: Part, tool: Tool, k: int):
    """The machine at work on the k-th pass, in a frame as wide as the page: at the left the machine round its
    cutter, the board on it and the way it is fed; in the middle what the pass sets, in one section
    (_settings_section) with the pads that hold the board, tied to the cutter in the picture by a dotted line; at
    the right the pass seen from above (_plan): the fence in one face, the way the cutter turns against the feed,
    and the stop of a cut that stops short."""
    aw = at_work(p, tool, k)
    meshes = aw.solids + aw.board + [aw.waste]
    # what the cut uses: the cutter, the planes its settings are read from (the table, the fence) and the board
    # round the cutter, NEAR times the larger of its thickness and of the cutter on each side of the cutter along
    # its length and from the edge the cut is measured from across its width; the rest of the board and of the
    # machine runs off the frame (feedback xmkScTBjwHsv1NhSXOHf:
    # "frame the cutter, the board and the fence, and leave out or crop what the cut doesn't use")
    size = _local(p)[4]
    (r0, r1), (w0, w1), near = window(aw, size)
    lo_, hi_ = near.min(axis=0), near.max(axis=0)
    pad = 0.15 * float((hi_ - lo_).max())
    every = np.vstack([m.v for m in meshes])
    lo_ = np.maximum(lo_ - pad, every.min(axis=0))
    hi_ = np.minimum(hi_ + pad, every.max(axis=0))
    focus = [(a, b_, c) for a in (lo_[0], hi_[0]) for b_ in (lo_[1], hi_[1]) for c in (lo_[2], hi_[2])]
    dr = la.draw(meshes, VIEW, px=1800)
    pts = [proj(q) for q in focus]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    x, y, w, h = b
    left = (x + 1, y + 1, PICTURE * w - 2, h - 2)             # the machine's picture
    with pen.cut_to(*left):
        P, _ = la.render(pen, dr, (left[0] + 2, left[1] + 2, left[2] - 4, left[3] - 10), line=LINE,
                         fit=(min(xs), min(ys), max(xs), max(ys)))

        def W(q):
            return P(*proj(q))
        q = aw.p
        top = np.zeros(3)                   # the board's side away from the fence, the middle of what is shown
        top[q.a] = size[q.a] - q.edge if size[q.a] <= size[q.t] else (w0 + w1) / 2
        top[q.t] = size[q.t] - q.face if size[q.t] < size[q.a] else min(size[q.t], q.face + reach_of(aw, size)) / 2
        a0, a1 = top.copy(), top.copy()       # the way it is fed, and its letter, on the part of the board in the frame
        a0[q.r], a1[q.r] = r0 + (r1 - r0) * 0.10, r0 + (r1 - r0) * 0.42
        m0, m1 = aw.to_machine(a0), aw.to_machine(a1)
        if (m1 - m0) @ aw.feed < 0:
            m0, m1 = m1, m0
        s0, s1 = W(m0), W(m1)
        pen.line(s0[0], s0[1], s1[0], s1[1], 1.1, MARK)
        pen.arrowhead(s1[0], s1[1], s1[0] - s0[0], s1[1] - s0[1], 3.6, MARK)
        lt = top.copy()
        lt[q.r] = r0 + (r1 - r0) * 0.85
        letter(pen, W(aw.to_machine(lt)), p.mark)
        spot = W((aw.cutter.v.min(axis=0) + aw.cutter.v.max(axis=0)) / 2)
    ps = setups(p, tool)
    run = abs(aw.p.box[1][aw.p.r] - aw.p.box[0][aw.p.r])
    if len(stops(aw, size)) == 2:
        # a cut that reaches neither end of the board: in the frame's head, the way it is fed up to a bar, and how
        # long the cut is (the plan draws its two stops)
        hx, hy = x + 24, y + h - 4.4
        pen.line(hx, hy, hx + 7, hy, 0.9, MARK)
        pen.arrowhead(hx + 7, hy, 1, 0, 2.6, MARK)
        pen.line(hx + 7.6, hy - 2.2, hx + 7.6, hy + 2.2, 0.9, MARK)
        pen.text(hx + 10, hy - 1.1, _fmt(run), 3.2, DIM, bold=True)
    panel = (x + PICTURE * w, y + 2, PANEL * w, h - 10)
    corner = _settings_section(pen, panel, p, ps, k, {s["takes"] for s, _u, _v in aw.settings})
    pen.line(panel[0] + 1.5, corner[1] + 3, spot[0], spot[1], 0.15, INK, [1.0, 0.8])
    pen.circle(spot[0], spot[1], 0.7, fill=INK, stroke=INK, w=0.1)
    _plan(pen, (x + (PICTURE + PANEL) * w, y + 2, (1 - PICTURE - PANEL) * w - 2, h - 10), aw, size, pads(ps[k], size, ps, k))


def machine_at_work(p: Part) -> Tool | None:
    """The machine the part's cuts are drawn at work on: the first it is made with that states how a cut sets
    it (Tool.sets)."""
    return next((t for t in p.tools if t.sets), None)


PER_BLOCK = 2      # the passes drawn in a half page, one over the other, each as wide as the page


NEAR = 2.5    # how much of the board a frame shows on each side of the cutter, in times the larger of the
              # board's thickness and of the cutter


def reach_of(aw: "AtWork", size) -> float:
    """How much of the board a frame shows on each side of the cutter."""
    q = aw.p
    return NEAR * max(min(size[q.t], size[q.a]), float((aw.cutter.v.max(axis=0) - aw.cutter.v.min(axis=0)).max()))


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
    reach = NEAR * max(min(size[q.t], size[q.a]), float((aw.cutter.v.max(axis=0) - aw.cutter.v.min(axis=0)).max()))
    r0, r1 = max(0.0, along - reach), min(size[q.r], along + reach)
    w0, w1 = max(0.0, q.edge - reach), min(size[q.a], q.edge + reach)
    t0, t1 = max(0.0, q.face - reach), min(size[q.t], q.face + reach)
    corners = []
    for r_ in (r0, r1):
        for t_ in (t0, t1):
            for a_ in (w0, w1):
                c_ = np.zeros(3)
                c_[q.r], c_[q.t], c_[q.a] = r_, t_, a_
                corners.append(aw.to_machine(c_))
    near = np.vstack([np.array(corners), aw.cutter.v] + [np.asarray(s_["at"], float)[None, :] for s_, _u, _v in aw.settings])
    return (r0, r1), (w0, w1), near


def machining_frames(pen, box, p: Part, tool: Tool, first: int = 0):
    """The machine at work on the part's passes from the `first`, up to PER_BLOCK of them, in a half page, one
    over the other; each frame numbered after the marks' (1), in the order the passes are worked (setups)."""
    x, y, w, h = box
    ks = list(range(first, min(first + PER_BLOCK, len(p.cuts))))
    fh = (h - 4) / 2
    for i, k in enumerate(ks):
        bx = (x, y + h - (i + 1) * fh - i * 4, w, fh)
        f_pass(pen, bx, p, tool, k)
        frame(pen, bx, k + 2)
        # the unit of the frame's settings, said once (sources/sp-46-2003/one-unit), beside its number
        pen.text(bx[0] + 9, bx[1] + bx[3] - 5.5, "(mm)", LETTERING, THIN)
    return len(ks)
