"""A drawn page is read by the rules technical drawings follow, and the pages this package draws breach none.

The rules are a standard's (sources/sp-46-2003, which restates ISO 129 on dimensioning and ISO 3098-0 on lettering):
a figure is not crossed by a line, lettering is not set over lettering, and capitals are no lower than the
smallest nominal size. The owner, 2026-11-30: "You should probably source packages on technical diagram
readability and make sure their rules are enforced. Maybe not blocking but at least breaches should be
communicated to the assistantd that draw, and our code should never breach."
"""
import pytest
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from furniture_design import drawings, readability
from furniture_design.knowledge import knowledge
from tests import test_cut_steps as cut_steps
from tests.test_drawings import BENCH, _tree, _with_a_makers_saw


def smallest() -> float:
    """The smallest nominal size of lettering, read from the standard's clause."""
    sources = next(n for n in knowledge() if n.id == "sources")
    standard = next(n for n in sources.children if n.id == "sp-46-2003")
    clause = next(n for n in standard.children if n.id == "lettering-sizes")
    return clause.params["smallest_nominal_size"].value


def page(tmp_path, draw) -> bytes:
    """A one-page A4 PDF drawn by `draw(canvas)`."""
    at = tmp_path / "page.pdf"
    c = Canvas(str(at), pagesize=(210 * mm, 297 * mm))
    draw(c)
    c.save()
    return at.read_bytes()


def said(pdf) -> list[str]:
    return [b["clause"].rpartition("/")[2] for b in readability.breaches(pdf, smallest())]


def test_the_smallest_lettering_is_the_standards():
    assert smallest() == 1.8


def test_a_figure_a_line_runs_through_is_found_and_one_beside_its_line_is_not(tmp_path):
    def crossed(c):
        c.setFont("Helvetica", 9)
        c.drawString(50 * mm, 100 * mm, "19.5 mm")
        c.line(55 * mm, 95 * mm, 55 * mm, 110 * mm)
    def clear(c):
        c.setFont("Helvetica", 9)
        c.drawString(50 * mm, 100 * mm, "19.5 mm")
        c.line(48 * mm, 95 * mm, 48 * mm, 110 * mm)          # beside it
        c.line(40 * mm, 99 * mm, 80 * mm, 99 * mm)           # its dimension line, under it
    assert said(page(tmp_path, crossed)) == ["dimensional-values"]
    assert said(page(tmp_path, clear)) == []


def test_a_line_cut_off_before_a_figure_does_not_cross_it(tmp_path):
    """A hatching drawn across a region and clipped to it stops at the region's edge: beyond, it is not there."""
    def hatched(c):
        c.setFont("Helvetica", 9)
        c.drawString(50 * mm, 100 * mm, "19")
        c.saveState()
        clip = c.beginPath()
        clip.rect(20 * mm, 90 * mm, 20 * mm, 20 * mm)
        c.clipPath(clip, stroke=0, fill=0)
        c.line(10 * mm, 101 * mm, 90 * mm, 101 * mm)
        c.restoreState()
    assert said(page(tmp_path, hatched)) == []


def test_lettering_set_over_lettering_is_found(tmp_path):
    def over(c):
        c.setFont("Helvetica", 9)
        c.drawString(50 * mm, 100 * mm, "913")
        c.drawString(52 * mm, 100.5 * mm, "24")
        c.drawString(50 * mm, 120 * mm, "apart")
    assert said(page(tmp_path, over)) == ["lettering-legibility"]


def test_lettering_under_the_smallest_size_is_found(tmp_path):
    def small(c):
        c.setFont("Helvetica", 6)                             # capitals 1.5 mm high
        c.drawString(50 * mm, 100 * mm, "III")
        c.setFont("Helvetica", 7.4)                           # capitals 1.87 mm high
        c.drawString(50 * mm, 120 * mm, "III")
    assert said(page(tmp_path, small)) == ["lettering-sizes"]


def test_a_unit_printed_on_more_than_one_value_is_found_and_one_said_in_a_note_is_not(tmp_path):
    """One unit for all the dimensions of a drawing, said once in a note, and not on each value (12.2.2.4)."""
    def on_each(c):
        c.setFont("Helvetica", 9)
        c.drawString(50 * mm, 100 * mm, "25 mm")
        c.drawString(50 * mm, 120 * mm, "19.5 mm")
    def once(c):
        c.setFont("Helvetica", 9)
        c.drawString(50 * mm, 100 * mm, "25")
        c.drawString(50 * mm, 120 * mm, "19.5")
        c.drawString(150 * mm, 250 * mm, "mm")
        c.drawString(50 * mm, 200 * mm, "Overall size: 1000 × 300 × 470 mm")     # a size said in a sentence
        c.drawString(50 * mm, 220 * mm, "45 mm")                                   # one value that carries it
    assert said(page(tmp_path, on_each)) == ["one-unit"]
    assert said(page(tmp_path, once)) == []


CASES = {"bench": lambda: (_tree(), BENCH),
         "lining": lambda: (cut_steps._tree(), cut_steps.PIECE),
         "lining with a skirting put together aside": lambda: (cut_steps._tree(cut_steps.BENCH, skirting=True), cut_steps.PIECE),
         "bench side sawn with a maker's saw": lambda: (_with_a_makers_saw(_tree()), "pieces/bench-side")}


@pytest.mark.parametrize("case", list(CASES))
def test_the_documents_this_package_draws_breach_none(case, tmp_path):
    """The instructions, the plans and the cutting sheet of each example piece, as this package draws them."""
    tree, piece = CASES[case]()
    docs = drawings.documents(tree, piece, tmp_path)
    for what in ("assembly", "design", "cutting"):
        got = readability.breaches(docs[what], smallest())
        assert got == [], (what, [b["says"] for b in got][:8])
