"""Where an item reference goes on a drawing: outside the outline of the item it names, tied to it by a leader
line that crosses no other (sources/sp-46-2003/item-references: 2.3.3 to 2.3.5; its end within the outline is a
dot, sources/sp-46-2003/leader-lines). Geometry on paper only: outlines are convex polygons, lengths in mm.
"""

from __future__ import annotations

import math

LEADER = 0.25      # mm: a leader line's width, a continuous narrow line
DOT = 5 * LEADER   # mm: the diameter of the dot a leader ends with inside an outline, five line widths
INSIDE = 1.2       # mm: how far inside the outline the leader ends


def hull(points) -> list[tuple]:
    """The convex outline of the points, counter-clockwise."""
    pts = sorted({(round(x, 4), round(y, 4)) for x, y in points})
    if len(pts) < 3:
        return pts

    def turn(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and turn(out[-2], out[-1], p) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(reversed(pts))


def nearest(poly, q) -> tuple:
    """The point of the outline's edge nearest to q."""
    best, at = None, q
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
        p = (a[0] + dx * t, a[1] + dy * t)
        d = math.dist(p, q)
        if best is None or d < best:
            best, at = d, p
    return at


def within(poly, q, margin: float = 0.0) -> bool:
    """Whether q is inside the outline, or nearer than `margin` to it."""
    if len(poly) < 3:
        return bool(poly) and math.dist(nearest(poly, q), q) < margin
    inside = all((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]) >= 0
                 for a, b in zip(poly, poly[1:] + poly[:1]))
    return inside or math.dist(nearest(poly, q), q) < margin


def cross(a, b, c, d) -> bool:
    """Whether the segments a-b and c-d cross."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def _near(a, b, q) -> float:
    """How far q is from the segment a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
    return math.dist((a[0] + dx * t, a[1] + dy * t), q)


def beside(own, others=(), taken=(), lines=(), box=None, r: float = 3.2, prefer=None):
    """Where the reference of the item outlined by `own` goes: (centre, foot), the centre of its circle of radius
    `r`, outside `own` and every outline of `others`, clear of the circles `taken` [(centre, radius)] and of the
    `lines` [(a, b)] already drawn (other leaders, the lines things come in along), inside `box` (x, y, w, h)
    when given; and the foot of its leader line, just inside `own` and inside no other outline. The shortest
    leader that does; among equals the one nearest `prefer` (a point), when given. None when there is no such place."""
    if len(own) < 3:
        return None
    cx, cy = sum(p[0] for p in own) / len(own), sum(p[1] for p in own) / len(own)
    feet = []
    for a, b in zip(own, own[1:] + own[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy)
        if n < 1e-6:
            continue
        ox, oy = dy / n, -dx / n                      # outward of a counter-clockwise outline
        for t in (0.5, 0.25, 0.75, 0.1, 0.9):
            feet.append(((a[0] + dx * t, a[1] + dy * t), (ox, oy)))
    if prefer is not None:
        feet.sort(key=lambda f: math.dist(f[0], prefer))
    for reach in (2.0, 4.0, 7.0, 11.0, 16.0, 22.0, 30.0):
        for (ex, ey), (ox, oy) in feet:
            c = (ex + ox * (reach + r), ey + oy * (reach + r))
            deep = max((ex - p[0]) * ox + (ey - p[1]) * oy for p in own)     # how far the outline goes behind this edge
            foot = (ex - ox * min(INSIDE, deep / 2), ey - oy * min(INSIDE, deep / 2))
            if box and not (box[0] + r <= c[0] <= box[0] + box[2] - r and box[1] + r <= c[1] <= box[1] + box[3] - r):
                continue
            if within(own, c, r + 0.8) or any(within(o, c, r + 0.8) or within(o, foot) for o in others):
                continue
            if any(math.dist(c, q) < r + rr + 0.8 for q, rr in taken):
                continue
            edge = (c[0] - ox * r, c[1] - oy * r)     # where the leader leaves the circle, towards its centre
            if any(cross(edge, foot, a, b) or _near(a, b, c) < r + 0.6 for a, b in lines):
                continue
            if any(within(o, ((edge[0] + foot[0]) / 2, (edge[1] + foot[1]) / 2)) for o in others):
                continue
            return c, foot
    return None


def leader(pen, centre, foot, r: float, color) -> tuple:
    """Draw the leader line from the circle at `centre` to `foot`, directed towards the circle's centre, ending
    with a dot; returns the segment drawn."""
    d = math.dist(centre, foot) or 1
    edge = (centre[0] + (foot[0] - centre[0]) / d * r, centre[1] + (foot[1] - centre[1]) / d * r)
    pen.line(edge[0], edge[1], foot[0], foot[1], LEADER, color)
    pen.circle(foot[0], foot[1], DOT / 2, fill=color, stroke=color, w=0)
    return edge, foot
