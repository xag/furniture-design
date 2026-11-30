"""A machine's pass is drawn as the safety sheet for vertical spindle moulders says it is worked.

The person, 2026-11-30, of the passes drawn on their spindle moulder: "Honestly I still don't understand anything
about the cutting instructions. It even seems utterly dangerous". Found on their pages: a board stood on an edge a
rebate had already narrowed, a cut that stops short drawn with no stop, the cutter bare in every frame, nothing
saying which way it turns, and the marks numbered I, II, III beside frames numbered 2, 3, 4.

The rules are the Health and Safety Executive's (sources/hse-wis18): the work fed against the cutter's rotation,
the gap between the fences closed by a false fence, pressure pads over and beside the work, stops for a cut that
stops short, and the work supported.
"""
import pytest

from furniture_design import machining, sawing
from furniture_design.knowledge import knowledge
from furniture_design.scene import scene
from furniture_design.sheets import assembly_instructions
from tests import test_machine_at_work as at_work
from tests.test_pass_setups import _moulder


def _stopped():
    """The moulder's piece, its side rebated 20 wide and 8 deep along its edge, then notched 14 deep over the
    last 100 of its length."""
    tree = _moulder()
    side = tree.get(f"{at_work.PIECE}/side")
    side.payload["cuts"] = [{"at": [280, 10, 0], "size": [20, 8, 900]}, {"at": [280, 4, 800], "size": [20, 6, 100]}]
    return tree


def test_the_safety_sheet_is_a_source_with_the_clauses_the_frames_keep():
    sources = next(n for n in knowledge() if n.id == "sources")
    sheet = next(n for n in sources.children if n.id == "hse-wis18")
    assert {"against-rotation", "false-fence", "pressure-pads", "stopped-cut", "support"} <= {c.id for c in sheet.children}
    assert all(c.payload["locator"] for c in sheet.children)


def test_a_board_stood_on_edge_is_cut_before_the_cut_that_narrows_that_edge():
    """The groove that stands the board on its edge comes first, while that edge is whole and the face bears on
    the fence over all its height; the rebate at the edge, face down, after it."""
    sc = scene(_moulder(), at_work.PIECE)
    side = sc.part("side")
    first, second = machining.setups(side, side.tools[0])
    assert (first.depth, first.width, first.base) == (35, 14, 20)
    assert (second.depth, second.width, second.base) == (8, 20, 0)


def test_the_cutter_turns_against_the_way_the_board_is_fed():
    """Seen from above with the fence at the top, the board is fed to the left (the node's feed, -x, the reader
    standing before the fence): the cutter turns anticlockwise, its edge in the board moving to the right."""
    sc = scene(_moulder(), at_work.PIECE)
    side = sc.part("side")
    way, turn = machining.turn_of(machining.at_work(side, side.tools[0], 0))
    assert (way, turn) == (-1, 1)


def test_a_cut_that_stops_short_has_its_stop_and_a_whole_one_none():
    sc = scene(_stopped(), at_work.PIECE)
    side = sc.part("side")
    tool = side.tools[0]
    size = sawing._local(side)[4]
    assert machining.stops(machining.at_work(side, tool, 0), size) == []
    assert len(machining.stops(machining.at_work(side, tool, 1), size)) == 1


def test_each_pass_frame_draws_the_pads_the_fence_the_rotation_and_the_stop(monkeypatch, tmp_path):
    drawn = []
    for name in ("_pad", "_stop", "_turn_arrow", "_false_fence"):
        real = getattr(machining, name)

        def record(*a, _real=real, _name=name, **k):
            drawn.append(_name)
            return _real(*a, **k)
        monkeypatch.setattr(machining, name, record)
    sc = scene(_stopped(), at_work.PIECE)
    assembly_instructions(sc, tmp_path / "a.pdf", "fr")
    assert drawn.count("_turn_arrow") == 2 and drawn.count("_false_fence") == 2       # one a pass
    assert drawn.count("_pad") >= 2 and drawn.count("_stop") == 1


def test_the_marks_of_a_board_cut_on_a_machine_carry_no_saw_order(monkeypatch, tmp_path):
    """The marks frame of a board whose cuts a machine's frames show numbers no line: I, II, III were the order
    a saw takes them in, and stood beside frames numbered 2, 3, 4 that they did not name."""
    d = at_work.Drawn(monkeypatch, tmp_path, _moulder())
    marks, *_ = d.frames("side")
    assert not [t["s"] for t in d.inside(d.texts, marks) if t["s"] in sawing.ROMAN]
