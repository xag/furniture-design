"""A machine's pass is set up so that its cutter removes the cut and nothing the board keeps, its frame says what
to set in one section, and the parts to start with are drawn as they are before the instructions cut them.

The person, 2026-11-30: "I still understand nothing about the cutting instructions with the Felder. And the
piece's to start with are inconsistent because that's after cutting and cutting is shown after". Found on their
pages: a groove 19 deep beside a rebate 7.5 deep was drawn with the spindle moulder's cutter 44.5 out of the fence
and 19 high, which cuts away the wood left over the rebate.
"""
import numpy as np
import pytest

from furniture_design import machining, sheets
from furniture_design.scene import scene
from furniture_design.sheets import assembly_instructions
from tests import test_machine_at_work as at_work

# a spindle moulder made up: its cutter stands behind the fence and comes out through it, over the table
TABLE = {"op": "box", "lo": [-300, -200, 800], "hi": [300, 200, 840]}
FENCE = {"op": "box", "lo": [-300, 100, 840], "hi": [300, 130, 900], "dark": True}
THROUGH = {"id": "cutter", "op": "cyl", "at": [0, 140, 840], "axis": "z", "h": 30, "r": 60}


def _moulder():
    tree = at_work._tree()
    tree.get("tools/router-table").payload["model"] = {"parts": [TABLE, THROUGH, FENCE]}
    return tree


def test_a_cutter_from_the_table_takes_a_groove_beside_a_rebate_face_down():
    """A router's bit comes up out of the table: the board stays face down for both passes, as read."""
    sc = scene(at_work._tree(), at_work.PIECE)
    side = sc.part("side")
    assert machining.setups(side, side.tools[0]) == machining.passes(side)


def test_a_cutter_from_the_fence_takes_a_groove_beside_a_shallower_rebate_with_the_board_on_edge():
    """The side is rebated 20 wide and 8 deep at its edge, then 15 wide and 14 deep beside it. A cutter out of
    the fence, 35 out and 14 high, would cut away the 6 mm left over the first rebate: the board stands on the
    edge, the face the cut opens on against the fence, the cutter 14 out of the fence, from 20 to 35 over the
    table. That pass is worked first, while the edge it stands on is whole; the pass at the edge, face down,
    after it."""
    sc = scene(_moulder(), at_work.PIECE)
    side = sc.part("side")
    tool = side.tools[0]
    read, second, first = machining.passes(side), *machining.setups(side, tool)
    assert first == read[0] and (first.depth, first.width, first.base) == (8, 20, 0)
    assert (second.t, second.a) == (read[1].a, read[1].t)
    assert (second.depth, second.width, second.base) == (35, 14, 20)
    aw = machining.at_work(side, tool, 0)
    board = np.vstack([m.v for m in aw.board])
    assert np.ptp(board[:, 2]) == pytest.approx(300)                 # on its edge: its width stands up
    assert board[:, 2].min() == pytest.approx(840) and board[:, 1].max() == pytest.approx(100)
    assert aw.cutter.v[:, 2].max() == pytest.approx(840 + 35)        # the cutter's top, over the table
    assert aw.cutter.v[:, 1].min() == pytest.approx(100 - 14)        # and how far it stands out of the fence


def test_a_pass_says_each_setting_once_in_its_frame(monkeypatch, tmp_path):
    """Each pass's frame prints what the machine takes, each value once: the second pass of the moulder its
    cutter's top and underside over the table and how far it stands out of the fence."""
    d = at_work.Drawn(monkeypatch, tmp_path, _moulder())
    _, second, first = d.frames("side")
    said = [t["s"] for t in d.inside(d.texts, second)]
    assert sorted(s for s in said if s.replace(".", "").isdigit() and s != "2") == ["14", "20", "35"]
    assert sorted(s for s in [t["s"] for t in d.inside(d.texts, first)] if s.isdigit() and s != "3") == ["20", "8"]


def test_the_parts_to_start_with_are_drawn_before_the_cuts_the_instructions_make(monkeypatch, tmp_path):
    """The page of what is needed draws a part a step cuts as it is before that step, whole; the steps' pictures
    draw it cut."""
    drawn, real = [], sheets.draw_parts

    def draw_parts(pen, placed, parts, **k):
        drawn.append((pen.c.getPageNumber(), [(p.id, len(p.cuts)) for p in parts]))
        return real(pen, placed, parts, **k)
    monkeypatch.setattr(sheets, "draw_parts", draw_parts)
    sc = scene(at_work._tree(), at_work.PIECE)
    assert {p.id: len(p.cuts) for p in sc.parts} == {"side": 2, "shelf": 1}
    assembly_instructions(sc, tmp_path / "a.pdf", "fr")
    needed = [parts for page, parts in drawn if page == 2]
    assert sorted(x for parts in needed for x in parts) == [("shelf", 0), ("side", 0)]
    later = [x for page, parts in drawn if page > 2 for x in parts]
    assert ("side", 2) in later and ("shelf", 1) in later
