"""A machine that states how a cut sets it, drawn at work on each cut, as the instructions draw it.

The machine is made up: a table with a cutter standing up through it and a fence behind, whose node states
its settings as data (the height of the cutter above the table takes a cut's depth, the fence a cut's width,
each a point of its model), the way a part is fed and the solid of its model that cuts. The piece is made up
too: a side rebated along its right edge in two passes, made with that machine, and a shelf with a cut
made with a machine whose node states no settings, which is drawn as before."""
import numpy as np
import pytest
from quern import Quern
from quern.provenance import Quantity
from quern.tree import Node

from furniture_design import machining, sheets
from furniture_design.package import EXAMPLES, PACKAGE
from furniture_design.scene import scene
from furniture_design.sheets import assembly_instructions

PIECE = "pieces/rebated-case"
TABLE = {"op": "box", "lo": [-300, -200, 800], "hi": [300, 200, 840]}
CUTTER = {"id": "cutter", "op": "cyl", "at": [0, 0, 780], "axis": "z", "h": 80, "r": 15}
FENCE = {"op": "box", "lo": [-300, 100, 840], "hi": [300, 130, 900], "dark": True}
SETTINGS = [{"at": [0, 0, 840], "takes": "depth", "max": "cutter_reach"},
            {"at": [0, 100, 870], "takes": "width"}]


def _source(value):
    return Quantity(value=value, unit="mm", provenance="derived", derived_from=["sources/a-maker/table"])


def _tree(settings=SETTINGS, feed=(-1, 0, 0), cuts_with="cutter") -> Quern:
    t = Quern(vocabulary=PACKAGE.vocabulary, rules=PACKAGE.rules, solvers=PACKAGE.solvers)
    t.root.children = [n.model_copy(deep=True) for n in EXAMPLES]
    t.get("tools").children += [
        Node(id="router-table", kind="tool", name="A router table", params={"cutter_reach": _source(60)},
             payload={"maker": "a maker", "model": {"parts": [TABLE, CUTTER, FENCE]},
                      **({"settings": settings} if settings is not None else {}),
                      **({"feed": list(feed)} if feed is not None else {}), "cuts_with": cuts_with}),
        Node(id="plain-machine", kind="tool", name="A plain machine",
             payload={"maker": "a maker", "model": {"parts": [TABLE, CUTTER]}})]

    def part(id_, size, at, cuts, tool):
        return Node(id=id_, kind="part", links={"uses": ["materials/birch-yellow"], "made_with": [tool]},
                    payload={"shape": {"op": "box", "size": size}, "transform": {"translate": at},
                             "cuts": [{"at": a, "size": s} for a, s in cuts]})
    # rebated from the back along the right edge: 20 wide and 8 deep at the edge, then 15 wide and 14 deep beside it
    side = part("side", [300, 18, 900], [0, 0, 0], [([280, 10, 0], [20, 8, 900]), ([265, 4, 0], [15, 14, 900])],
                "tools/router-table")
    shelf = part("shelf", [600, 18, 300], [300, 0, 400], [([0, 10, 0], [600, 8, 20])], "tools/plain-machine")
    steps = [{"cuts": ["side"]}, {"cuts": ["shelf"]}, {"add": ["side", "shelf"]}]
    t.get("pieces").children.append(Node(id="rebated-case", kind="piece", payload={"steps": steps},
                                         children=[side, shelf]))
    return t


class Drawn:
    """The texts, the red arrowheads and the regions the instructions set."""

    def __init__(self, monkeypatch, tmp_path, tree=None):
        self.texts, self.arrows, self.regions = [], [], []
        real_text, real_arrow = sheets.Pen.text, sheets.Pen.arrowhead

        def text(pen, x, y, s, size=3.0, *a, **k):
            self.texts.append({"page": pen.c.getPageNumber() - 1, "s": str(s), "at": (x, y), "n": len(self.regions)})
            return real_text(pen, x, y, s, size, *a, **k)

        def arrowhead(pen, x, y, dx, dy, size=2.2, color=sheets.INK):
            self.arrows.append({"page": pen.c.getPageNumber() - 1, "at": (x, y), "color": color})
            return real_arrow(pen, x, y, dx, dy, size, color)
        monkeypatch.setattr(sheets.Pen, "text", text)
        monkeypatch.setattr(sheets.Pen, "arrowhead", arrowhead)
        self.sc = scene(tree or _tree(), PIECE)
        assembly_instructions(self.sc, tmp_path / "montage.pdf", "fr", self.regions)

    def frames(self, part):
        """The frames of a part's cut blocks, in order: (page, box from the page's bottom left)."""
        out, inside = [], False
        for r in self.regions:
            if r["kind"] in ("block", "step"):
                inside = r["kind"] == "block" and r.get("part") == part
            elif inside and r["kind"] == "frame":
                x0, t0, x1, t1 = r["box"]
                out.append((r["page"], (x0, 297 - t1, x1, 297 - t0)))
        assert out, part
        return out

    def inside(self, items, frame):
        page, (x0, y0, x1, y1) = frame
        return [t for t in items if t["page"] == page and x0 <= t["at"][0] <= x1 and y0 <= t["at"][1] <= y1]


def test_each_cut_is_a_frame_of_the_machine_at_work_after_the_marks(monkeypatch, tmp_path):
    """A board cut on a machine that states its settings is the marks, then a block with one frame per cut, in
    the order the part lists its cuts, numbered after the marks; both blocks are noted with the machine."""
    d = Drawn(monkeypatch, tmp_path)
    assert len(d.frames("side")) == 3
    blocks = [r for r in d.regions if r["kind"] == "block" and r.get("part") == "side"]
    assert len(blocks) == 2 and all(b.get("tool") == "tools/router-table" for b in blocks)
    numbers = [r["n"] for r in d.regions if r["kind"] == "frame" and r.get("n")]
    assert numbers[:3] == [1, 2, 3]


def test_each_frame_prints_each_settings_value_for_its_cut(monkeypatch, tmp_path):
    """The first pass sets the cutter 8 above the table and the fence 20 from it; the second, 14 deep from the
    same face and 35 from the edge to its far side."""
    d = Drawn(monkeypatch, tmp_path)
    _, first, second = d.frames("side")
    assert {"8", "20", "(mm)"} <= {t["s"] for t in d.inside(d.texts, first)}
    assert {"14", "35", "(mm)"} <= {t["s"] for t in d.inside(d.texts, second)}


def test_each_frame_shows_the_way_the_part_is_fed(monkeypatch, tmp_path):
    """A red arrow on the board in each pass's frame: the way it is fed."""
    d = Drawn(monkeypatch, tmp_path)
    _, *passes = d.frames("side")
    assert len(passes) == 2
    for frame in passes:
        assert [a for a in d.inside(d.arrows, frame) if a["color"] == sheets.MARK]


def test_the_board_lies_on_the_settings_and_the_cutter_reaches_the_cut():
    """The board's face the cut opens on lies on the table and the edge it is measured from on the fence; the
    cutter stands the cut's depth above the table and reaches the cut's width out from the fence; the board is
    fed along the machine's feed."""
    sc = scene(_tree(), PIECE)
    side = sc.part("side")
    tool = side.tools[0]
    for k, (depth, width) in enumerate(((8, 20), (14, 35))):
        at = machining.at_work(side, tool, k)
        assert (at.depth, at.width) == (depth, width)
        board = np.vstack([m.v for m in at.board])
        assert board[:, 2].min() == pytest.approx(840) and board[:, 1].max() == pytest.approx(100)
        assert at.cutter.v[:, 2].max() == pytest.approx(840 + depth)
        assert at.cutter.v[:, 1].min() == pytest.approx(100 - width)
        assert np.ptp(board[:, 0]) == pytest.approx(900)      # its length runs along the feed


def test_the_step_names_the_machine_it_shows_at_work(monkeypatch, tmp_path):
    d = Drawn(monkeypatch, tmp_path)
    step = next(r for r in d.regions if r["kind"] == "step" and r["step"] == 1)
    assert "A router table" in [t["s"] for t in d.texts if t["page"] == step["page"]]
    assert "A router table" in d.sc.steps[0].tools and "A plain machine" not in d.sc.steps[1].tools


def test_a_machine_that_states_no_settings_is_drawn_as_before(monkeypatch, tmp_path):
    """The shelf's machine states no settings: its cut is the marks alone, as before; so is the side's when its
    machine states settings but no feed."""
    d = Drawn(monkeypatch, tmp_path)
    assert len(d.frames("shelf")) == 1
    d = Drawn(monkeypatch, tmp_path, _tree(feed=None))
    assert len(d.frames("side")) == 1


def test_a_cut_beside_another_is_measured_from_the_same_edge():
    """A board 50 wide rebated from its left edge, 20 wide, then 12 more beside it: the second pass is measured
    from the left edge too, 32, though its far side is nearer the right edge (30), so the fence is not moved to
    the other edge between two passes of one rebate (the owner's right board, 2026-11-29: 25 then 36.5 from the
    other edge)."""
    from furniture_design.scene import Part
    p = Part("pieces/x/b", "b", "b", "A", (0, 0, 0), (50, 18, 900), "birch", "birch",
             cuts=[((0, 10, 0), (20, 18, 900)), ((20, 4, 0), (32, 18, 900))])
    assert [(q.edge, q.width) for q in machining.passes(p)] == [(0.0, 20), (0.0, 32)]
