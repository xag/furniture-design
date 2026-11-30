"""What a step says of its own picture (payload steps, key picture), drawn as it says.

No drawing states these yet (the repo's ledger holds decisions, no model of a page), so they are tests: each
reads what the instructions set on the page (the regions noted, the rectangles, rings and arrowheads drawn)."""
from furniture_design import sheets
from furniture_design.guidance import guidance
from furniture_design.scene import scene
from furniture_design.sheets import CLOSEUP, LOCATOR, assembly_instructions
from test_seats import _tree

PIECE = "pieces/cabinet"


class Drawn:
    """The cabinet's instructions with the sides in first, then the top with `picture`: the step's region, the
    red rectangles, the rings and the arrowheads set on the page."""

    def __init__(self, monkeypatch, tmp_path, picture=None):
        self.regions, self.marks, self.rings, self.arrows = [], [], [], []
        rect, ring, arrow = sheets.Pen.rect, sheets.Pen.ring, sheets.Pen.arrowhead

        def rect_(pen, x, y, w, h, fill=None, stroke=sheets.INK, *a, **k):
            if stroke == sheets.MARK:
                self.marks.append((x, y, w, h))
            return rect(pen, x, y, w, h, fill, stroke, *a, **k)

        def ring_(pen, x, y, r, *a, **k):
            self.rings.append((x, y, r))
            return ring(pen, x, y, r, *a, **k)

        def arrow_(pen, x, y, dx, dy, *a, **k):
            self.arrows.append((x, y, dx, dy))
            return arrow(pen, x, y, dx, dy, *a, **k)
        monkeypatch.setattr(sheets.Pen, "rect", rect_)
        monkeypatch.setattr(sheets.Pen, "ring", ring_)
        monkeypatch.setattr(sheets.Pen, "arrowhead", arrow_)
        tree = _tree()
        top = {"add": ["top"], "joints": ["top-left", "top-right"], **({"picture": picture} if picture else {})}
        tree.get(PIECE).payload["steps"] = [{"add": ["left", "right"]}, top, {"add": ["shelf"]}]
        self.sc = scene(tree, PIECE)
        assembly_instructions(self.sc, tmp_path / "montage.pdf", "fr", self.regions)
        self.step = next(r for r in self.regions if r["kind"] == "step" and r.get("step") == 2 and "brings" in r)


def test_a_step_that_says_nothing_of_its_picture_is_drawn_as_before(monkeypatch, tmp_path):
    d = Drawn(monkeypatch, tmp_path)
    assert "framed" not in d.step and "closeups" not in d.step
    assert not d.marks and not d.rings
    assert d.step["shows"] == ["left", "right"] and d.step["brings"] == ["top"]


def test_a_picture_cut_to_a_part_draws_the_whole_small_beside_it_with_the_frame_marked(monkeypatch, tmp_path):
    d = Drawn(monkeypatch, tmp_path, {"frame": {"on": ["top"], "margin": 40}})
    assert d.step["framed"] == ["top"]
    x0, t0, x1, t1 = d.step["box"]                      # the step's picture, from the page's top left
    (mx, my, mw, mh), = d.marks                          # one red rectangle: the frame, on the small whole
    assert 0 < mw <= LOCATOR[0] and 0 < mh <= LOCATOR[1]
    assert x0 <= mx and mx + mw <= x0 + LOCATOR[0] + 0.01 and t0 <= 297 - (my + mh) <= t0 + LOCATOR[1]
    # a frame on nothing the picture shows frames nothing
    assert "framed" not in Drawn(monkeypatch, tmp_path, {"frame": {"on": ["no-such-part"]}}).step


def test_a_close_up_is_a_circle_tied_to_its_place_and_none_for_what_the_piece_does_not_hold(monkeypatch, tmp_path):
    d = Drawn(monkeypatch, tmp_path, {"closeups": [{"of": "top-left", "radius": 50}, {"of": "nothing"},
                                                    {"of": "top", "radius": 80}]})
    assert d.step["closeups"] == ["top-left", "top"]
    assert len(d.rings) == 4                             # a circle and a ring on its place, twice
    circles = d.rings[0::2]
    assert circles[0][2] == circles[1][2] <= CLOSEUP
    x0, t0, x1, t1 = d.step["box"]
    for x, y, r in circles:                              # each whole inside the step's picture
        assert x0 <= x - r and x + r <= x1 + 0.01 and t0 <= 297 - (y + r) and 297 - (y - r) <= t1 + 0.01
    assert abs(circles[0][1] - circles[1][1]) >= 2 * circles[0][2]    # one under the other, clear of it
    one = Drawn(monkeypatch, tmp_path, {"closeups": [{"of": "top"}]})
    assert one.rings[0][2] == CLOSEUP                    # one alone has its full size


def test_apart_sets_how_far_what_comes_in_is_drawn_and_hides_leaves_a_part_out(monkeypatch, tmp_path):
    def shaft(picture):
        """How long the longest line to where a part goes is: the top's, drawn further apart than the others."""
        lines, line = [], sheets.Pen.line

        def line_(pen, x0, y0, x1, y1, w=0.3, color=sheets.INK, dash=None, *a, **k):
            if dash == [2, 1.2]:                          # the line from what comes in to where it goes
                lines.append(abs(x1 - x0) + abs(y1 - y0))
            return line(pen, x0, y0, x1, y1, w, color, dash, *a, **k)
        monkeypatch.setattr(sheets.Pen, "line", line_)
        d = Drawn(monkeypatch, tmp_path, picture)
        monkeypatch.setattr(sheets.Pen, "line", line)
        return max(lines), d
    near, _ = shaft({"apart": 300, "frame": {"on": ["left", "right"]}})
    far, _ = shaft({"apart": 900, "frame": {"on": ["left", "right"]}})       # the same frame, so the same scale
    assert abs(far / near - 3) < 0.05
    hidden = Drawn(monkeypatch, tmp_path, {"hides": ["left"]})
    assert hidden.step["shows"] == ["right"] and hidden.step["brings"] == ["top"]


def test_from_sets_where_the_picture_is_seen_from(monkeypatch, tmp_path):
    calls, real = [], sheets.lw.axonometric

    def axonometric(*a):
        calls.append(a)
        return real(*a)
    monkeypatch.setattr(sheets.lw, "axonometric", axonometric)
    Drawn(monkeypatch, tmp_path, {"from": [120, 20]})
    assert (120, 20) in calls


def test_the_guidance_names_every_key_a_picture_reads():
    said = next(n for n in guidance().children if n.id == "a-steps-picture").payload["text"]
    for key in ("picture", "frame", "on", "margin", "closeups", "of", "radius", "apart", "hides", "from"):
        assert '"%s"' % key in said, key
