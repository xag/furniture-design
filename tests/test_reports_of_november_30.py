"""Four faults a person reported on 2026-11-30 (feedback CR4YMvv0r8iB3X7f4dOm and xmkScTBjwHsv1NhSXOHf), each held.

"The plans ignore the stock a part is cut from"; "The "Vue 3/4" label overlaps another view"; "When a machine is
drawn at work on a cut, Soban frames the whole machine"; "A step that brings in a very small part draws it at
the scale of the whole piece, so it's a dot".
"""
import numpy as np
from quern.tree import Node

from furniture_design import drawings, machining, readability, sheets
from furniture_design.scene import scene
from furniture_design.sheets import LABELS, assembly_instructions
from tests import test_cut_steps as cut_steps
from tests import test_machine_at_work as at_work
from tests.test_cutting import _shim
from tests.test_drawings import BENCH


def test_the_plans_read_a_parts_thickness_from_the_stock_it_is_cut_from(tmp_path):
    """A shim 18 x 20 x 35 cut from 20 mm stock is 35 by 18, 20 thick, on the plans as on the cutting sheet
    ("The plans' parts list still gives it as 18 mm thick, taking the box's smallest side. The two documents
    disagree"); with no stock stated it is 35 by 20, 18 thick."""
    for stock, said in ((20, ["35", "18", "20"]), (None, ["35", "20", "18"])):
        tree = _shim(stock)
        sc = scene(tree, BENCH)
        shim = sc.part("shim")
        words = []
        sheets.design_document(sc, tmp_path / f"{stock}.pdf", [], "fr", words=words)
        sizes = [w["text"] for w in words if (w.get("says") or {}).get("size") == [shim.path]]
        assert sizes[:3] == said, sizes
        u, v, t = sheets._part_face_axes(shim)
        assert [shim.size[u], shim.size[v], shim.size[t]] == [float(x) for x in said]
        assert f"{LABELS['fr']['thick']} {said[2]}" in sizes


def _deep_lining():
    """The lining with a shelf 500 deep: seen from the left it is wide, and reaches where the three-quarter
    view's label was set."""
    tree = cut_steps._tree()
    tree.get(cut_steps.PIECE).children.append(Node(
        id="shelf", kind="part", links={"uses": ["materials/birch-yellow"], "made_with": ["tools/panel-saw"]},
        payload={"shape": {"op": "box", "size": [1200, 500, 22]}, "transform": {"translate": [0, -500, 800]}}))
    return tree


def test_the_three_quarter_views_label_stands_clear_of_the_other_views(tmp_path):
    """The label of the three-quarter view is set over its own picture, to the right of the view from the left
    and of its dimensions, whatever the piece's depth ("the label is drawn on top of the left-side view instead of
    next to its own 3/4 picture")."""
    tree = _deep_lining()
    docs = drawings.documents(tree, cut_steps.PIECE, tmp_path)
    sheet = readability.read(docs["design"])[0]
    label = next(t for t in sheet["texts"] if t["says"] == LABELS["fr"]["axo"])
    left = next(t for t in sheet["texts"] if t["says"] == LABELS["fr"]["left"])
    x0, y0, x1, y1 = label["box"]
    assert not [1 for a, b in sheet["lines"] if readability._through((x0 - 1, y0 - 1, x1 + 1, y1 + 1), a, b)]
    assert x0 > left["box"][2] + 50          # past the view from the left, which is 50 mm wide here
    figures = [t for t in sheet["texts"] if t["box"] and readability.FIGURE.fullmatch(t["says"])]
    assert not [t["says"] for t in figures if t["box"][0] < x1 and x0 < t["box"][2] and t["box"][1] < y1 and y0 < t["box"][3]]


def test_a_machine_at_work_is_framed_on_the_cutter_and_the_board_round_it():
    """The frame is fitted to the cutter, the points its settings are read from and the board near the cutter;
    the rest of a long board and of the machine runs off it ("frame the cutter, the board and the fence, and
    leave out or crop what the cut doesn't use")."""
    sc = scene(at_work._tree(), at_work.PIECE)
    side = sc.part("side")
    tool = machining.machine_at_work(side)
    aw = machining.at_work(side, tool, 0)
    (r0, r1), (w0, w1), near = machining.window(aw, [300, 18, 900])
    reach = machining.NEAR * 80          # the cutter is 80 high, the board 18 thick
    assert r1 - r0 == 2 * reach < 900 and w1 - w0 == reach < 300
    lo, hi = near.min(axis=0), near.max(axis=0)
    for pt in list(aw.cutter.v) + [np.asarray(s["at"], float) for s, _u, _v in aw.settings]:
        assert (lo - 1e-6 <= pt).all() and (pt <= hi + 1e-6).all()
    table = np.array([[-300, -200, 800], [300, 200, 840]], float)
    assert (hi - lo)[0] < (table[1] - table[0])[0]          # less than the table's length is in the frame


def test_a_step_that_brings_in_a_very_small_part_draws_where_it_goes_larger(tmp_path):
    """A part the picture of the whole would draw as a dot gets a close-up of where it goes; a step that brings
    in a long part gets none, and a step that says its own close-ups keeps them ("a 35 x 22 x 18 mm shim placed at
    the bottom corner of a 1.6 m window surround. Expected: a close-up of where the small part goes")."""
    tree = cut_steps._tree()
    lining = tree.get(cut_steps.PIECE)
    lining.children.append(Node(id="shim", kind="part",
                                links={"uses": ["materials/birch-yellow"], "made_with": ["tools/panel-saw"]},
                                payload={"shape": {"op": "box", "size": [35, 18, 22]}, "stock_thickness": 22,
                                         "transform": {"translate": [0, 0, -22]}}))
    lining.payload["steps"] = list(cut_steps.STEPS) + [{"add": ["shim"], "direction": {"shim": "front"}}]
    regions = []
    assembly_instructions(scene(tree, cut_steps.PIECE), tmp_path / "a.pdf", "fr", regions)
    steps = {r["step"]: r for r in regions if r["kind"] == "step"}
    assert steps[6]["closeups"] == ["shim"]
    assert all("closeups" not in steps[n] for n in (3, 4, 5))
    lining.payload["steps"][-1]["picture"] = {"closeups": []}
    regions = []
    assembly_instructions(scene(tree, cut_steps.PIECE), tmp_path / "b.pdf", "fr", regions)
    assert "closeups" not in next(r for r in regions if r["kind"] == "step" and r["step"] == 6)
