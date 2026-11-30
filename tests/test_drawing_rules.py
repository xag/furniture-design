"""The rules of a technical drawing that a page alone does not decide, held on what this package draws.

A page says what is set on it, not which shape is the part a letter names, what scale a picture is drawn to or
which mark is which fastener; the drawing code knows, so these are held here, on the example pieces. The rules
are the standard's (sources/sp-46-2003): a part's letter outside its outline, tied to it by a leader line that
crosses no other (item-references); pictures set side by side drawn to one scale, a drawing saying its scale
(scales-stated); a fastener told from another by its designation (fastener-designation). The owner, 2026-11-30:
"our code should never breach".
"""
import re

import pytest
from quern.tree import Node

from furniture_design import callout, drawings, readability, sheets, views
from furniture_design.scene import scene
from furniture_design.sheets import LABELS, assembly_instructions
from tests import test_cut_steps as cut_steps
from tests.test_drawings import BENCH, _tree

CASES = {"bench": lambda: (_tree(), BENCH),
         "lining": lambda: (cut_steps._tree(), cut_steps.PIECE),
         "lining with a skirting put together aside": lambda: (cut_steps._tree(cut_steps.BENCH, skirting=True), cut_steps.PIECE)}


@pytest.fixture
def placed(monkeypatch):
    """Every letter placed while drawing: (the part's outline, the circles and lines already there, the answer)."""
    seen, real = [], callout.beside

    def beside(own, others=(), taken=(), lines=(), box=None, r=3.2, prefer=None):
        got = real(own, others, taken, lines, box, r, prefer)
        seen.append({"own": own, "lines": list(lines), "taken": list(taken), "r": r, "got": got, "others": list(others)})
        return got
    monkeypatch.setattr(callout, "beside", beside)
    return seen


def _letters(placed) -> list[dict]:
    """The letters as set: for each, the last place asked for it (a letter is asked again with fewer outlines
    to keep clear of when the first asking finds no place)."""
    out = []
    for call in placed:
        if out and out[-1]["own"] == call["own"] and out[-1]["got"] is None:
            out[-1] = call
        else:
            out.append(call)
    return out


def test_a_letter_goes_outside_its_outline_and_its_leader_ends_inside():
    square = callout.hull([(0, 0), (40, 0), (40, 20), (0, 20)])
    centre, foot = callout.beside(square, r=3.2)
    assert not callout.within(square, centre, 3.2) and callout.within(square, foot)
    other = callout.hull([(-10, 20), (50, 20), (50, 60), (-10, 60)])        # another part over its top edge
    centre, foot = callout.beside(square, [other], r=3.2)
    assert not callout.within(other, centre, 3.2) and not callout.within(square, centre, 3.2)
    first = callout.beside(square, r=3.2, prefer=(20, 30))
    line = (callout.nearest(square, first[0]), first[1])
    second = callout.beside(square, taken=[(first[0], 3.2)], lines=[(first[0], first[1])], r=3.2, prefer=(20, 30))
    assert second[0] != first[0] and not callout.cross(second[0], second[1], *line)
    assert callout.beside(square, box=(10, 5, 20, 10), r=3.2) is None       # no room outside it within the box


@pytest.mark.parametrize("case", list(CASES))
def test_each_letter_of_the_instructions_stands_outside_its_part_with_a_leader_line(case, placed, tmp_path):
    """In the steps' pictures and in the frames of a cut's marks, a part's letter stands outside the part's
    outline, tied to it by a leader line, and no two leader lines cross (2.3.3 to 2.3.5)."""
    tree, piece = CASES[case]()
    assembly_instructions(scene(tree, piece), tmp_path / "montage.pdf", "fr")
    letters = _letters(placed)
    assert letters
    for one in letters:
        assert one["got"] is not None, "a letter found no place outside its part"
        centre, foot = one["got"]
        assert not callout.within(one["own"], centre, one["r"])
        assert callout.within(one["own"], foot)
        assert not any(callout.cross(centre, foot, a, b) for a, b in one["lines"])


def test_a_view_letters_each_part_outside_it(placed, tmp_path):
    """The view a person's assistant draws of some parts (views.view) letters them the same way."""
    views.view(scene(_tree(), BENCH), tmp_path / "view.pdf", side="front-left", apart=120)
    letters = _letters(placed)
    assert len(letters) == 3 and all(one["got"] and not callout.within(one["own"], one["got"][0], one["r"]) for one in letters)


def test_a_step_names_each_thing_that_fastens_it(tmp_path):
    """A step's mark of what fastens it carries the fastener's name: two kinds drawn alike are told apart by
    their designations (16.2.1, note 1)."""
    regions, words = [], []
    assembly_instructions(scene(_tree(), BENCH), tmp_path / "montage.pdf", "en", regions, words)
    steps = {r["page"] for r in regions if r["kind"] == "step"}
    marks = [r for r in regions if r["kind"] == "fastening" and r["page"] in steps]
    assert marks
    for mark in marks:
        named = [w for w in words if w["page"] == mark["page"] and (w.get("says") or {}).get("connector") == mark["joints"]]
        assert named and all(w["text"].strip() for w in named), mark


def _with_a_block(tree):
    """The lining with a small block among its long boards."""
    lining = tree.get(cut_steps.PIECE)
    lining.children.append(Node(id="block", kind="part",
                                links={"uses": ["materials/birch-yellow"], "made_with": ["tools/panel-saw"]},
                                payload={"shape": {"op": "box", "size": [40, 22, 60]},
                                         "transform": {"translate": [600, -40, 300]}}))
    return tree


def test_the_parts_needed_are_drawn_to_one_scale_and_a_part_too_small_says_it_is_drawn_larger(tmp_path):
    """The pictures of the parts say which is the larger: one scale for all; a part too small to read at it is
    drawn a whole number of times larger and says so (5.4.2, 5.4.3, 10.3.8.2)."""
    regions = []
    assembly_instructions(scene(cut_steps._tree(), cut_steps.PIECE), tmp_path / "a.pdf", "en", regions)
    boards = [r for r in regions if r["kind"] == "board"]
    assert len(boards) == 4 and len({r["scale"] for r in boards}) == 1 and {r["times"] for r in boards} == {1}
    regions, words = [], []
    assembly_instructions(scene(_with_a_block(cut_steps._tree()), cut_steps.PIECE), tmp_path / "b.pdf", "en", regions, words)
    boards = [r for r in regions if r["kind"] == "board"]
    small = [r for r in boards if r["times"] > 1]
    assert len(small) == 1 and len({r["scale"] for r in boards if r["times"] == 1}) == 1
    assert small[0]["scale"] == pytest.approx(small[0]["times"] * boards[0]["scale"], rel=1e-3)
    assert LABELS["en"]["larger"].format(n=small[0]["times"]) in [w["text"] for w in words]


@pytest.mark.parametrize("case", list(CASES))
def test_the_plans_say_the_scale_of_each_parts_drawing(case, tmp_path):
    """Each part's drawing on the plans says the scale it is made to, one of the drawings' own, and the sheet's
    title block says the scales of its drawings (1.5, 5.3)."""
    tree, piece = CASES[case]()
    sc = scene(tree, piece)
    docs = drawings.documents(tree, piece, tmp_path)
    sheet = readability.read(docs["design"])[1]
    scales = [t["says"] for t in sheet["texts"] if re.fullmatch(r"1:\d+(\.\d+)?(, 1:\d+(\.\d+)?)*", t["says"])]
    distinct = len({p.mark for p in sc.parts})
    assert len(scales) == distinct + 1, scales
    assert all(float(s.split(":")[1]) in sheets.SCALES for one in scales for s in one.split(", "))
    assert set(scales[-1].split(", ")) == set(scales[:-1]) or set(max(scales, key=len).split(", ")) == set(s for s in scales if "," not in s)
