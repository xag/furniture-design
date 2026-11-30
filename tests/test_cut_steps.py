"""A step that cuts boards, drawn as the instructions draw it: what it prints, where, and what it leaves out.

The piece is made up to show what a reader found on a wall lining: two boards rebated in two passes each
along an edge (one with a notch at its top), each cut in a step of its own before any is put up, with a
panel saw that follows no hand-saw method (so the marks are drawn alone), and a last step bringing two long
parts whose middles nearly meet."""
import math

from quern import Quern
from quern.tree import Node
from reportlab.pdfbase.pdfmetrics import stringWidth

from furniture_design import sheets
from furniture_design.package import EXAMPLES, PACKAGE
from furniture_design.scene import scene
from furniture_design.sheets import assembly_instructions

PIECE = "pieces/lining"
PANEL = {"parts": [{"op": "box", "lo": [-450, -400, 0], "hi": [450, 400, 860]},
                   {"op": "cyl", "at": [0, -2, 796], "axis": "y", "h": 4, "r": 157.5}]}
STEPS = [{"cuts": ["left"]}, {"cuts": ["top"]},
         {"add": ["left"], "direction": {"left": "front"}},
         {"add": ["top"], "direction": {"top": "front"}},
         {"add": ["plate", "batten"], "direction": {"plate": "front", "batten": "front"}}]


def _tree(steps=None, skirting=False) -> Quern:
    """`skirting`: the plate and the batten are an assembly of their own, to put together aside."""
    t = Quern(vocabulary=PACKAGE.vocabulary, rules=PACKAGE.rules, solvers=PACKAGE.solvers)
    t.root.children = [n.model_copy(deep=True) for n in EXAMPLES]
    t.get("tools").children.append(Node(id="panel-saw", kind="tool", name="A panel saw",
                                        payload={"model": PANEL, "saw_kind": "panel saw"}))

    def part(id_, size, at, cuts=()):
        return Node(id=id_, kind="part", links={"uses": ["materials/birch-yellow"], "made_with": ["tools/panel-saw"]},
                    payload={"shape": {"op": "box", "size": size}, "transform": {"translate": at},
                             **({"cuts": [{"at": a, "size": s} for a, s in cuts]} if cuts else {})})
    wall = Node(id="wall", kind="part", payload={"shape": {"op": "box", "size": [1200, 100, 1700]},
                                                 "transform": {"translate": [0, 22, 0]}, "existing": "the wall"})
    # rebated from the back in two passes, 25 wide and 7.5 deep at the edge, then 19.5 wide and 19 deep beside
    # it; the first pass's inner side and the second's outer side are one line; a notch at the top
    left = part("left", [400, 22, 1500], [0, 0, 0],
                [([375, 14.5, 0], [25, 7.5, 1500]), ([355.5, 3, 0], [19.5, 19, 1500]),
                 ([375, 3, 1365.5], [25, 11.5, 134.5])])
    top = part("top", [1200, 22, 160], [0, 0, 1500],
               [([0, 14.5, 0], [1200, 7.5, 25]), ([0, 3, 25], [1200, 19, 31.5])])
    plate = part("plate", [1200, 2, 38], [0, -2, 0])
    batten = part("batten", [1080, 13, 25], [0, 0, 7])
    last = [Node(id="skirting", kind="assembly", name="Skirting", children=[plate, batten])] if skirting else [plate, batten]
    t.get("pieces").children.append(Node(id="lining", kind="piece", payload={"steps": steps or STEPS},
                                         children=[wall, left, top, *last]))
    return t


class Drawn:
    """What the instructions set on each page: texts with their boxes and circles, each with how many regions
    were noted before it (so a block's are those drawn between its note and the next block's or step's), the
    regions noted, and the parts each step's picture brings in."""

    def __init__(self, monkeypatch, tmp_path, tree=None):
        self.texts, self.circles, self.regions, self.pictures, self.lines = [], [], [], [], []
        real_text, real_circle, real_picture = sheets.Pen.text, sheets.Pen.circle, sheets._assembly_picture
        real_line = sheets.Pen.line

        def line(pen, x1, y1, x2, y2, w=0.25, color=sheets.INK, dash=None):
            self.lines.append({"page": pen.c.getPageNumber() - 1, "a": (x1, y1), "b": (x2, y2), "color": color,
                               "dash": dash, "n": len(self.regions)})
            return real_line(pen, x1, y1, x2, y2, w, color, dash)
        monkeypatch.setattr(sheets.Pen, "line", line)

        def text(pen, x, y, s, size=3.0, color=sheets.INK, anchor="start", bold=False, angle=0, **k):
            if not angle and str(s).strip():
                long = stringWidth(str(s), "Helvetica-Bold" if bold else "Helvetica", size * 2.8346) / 2.8346
                x0 = x + {"start": 0, "middle": -long / 2, "end": -long}[anchor]
                self.texts.append({"page": pen.c.getPageNumber() - 1, "s": str(s), "n": len(self.regions),
                                   "color": color, "box": (x0, y - 0.2 * size, x0 + long, y + 0.72 * size)})
            return real_text(pen, x, y, s, size, color, anchor, bold, angle, **k)

        def circle(pen, x, y, r, *a, **k):
            self.circles.append({"page": pen.c.getPageNumber() - 1, "at": (x, y), "r": r, "n": len(self.regions)})
            return real_circle(pen, x, y, r, *a, **k)

        def picture(pen, sc, placed_ids, new_ids, *a, **k):
            self.pictures.append(list(new_ids))
            return real_picture(pen, sc, placed_ids, new_ids, *a, **k)
        monkeypatch.setattr(sheets.Pen, "text", text)
        monkeypatch.setattr(sheets.Pen, "circle", circle)
        monkeypatch.setattr(sheets, "_assembly_picture", picture)
        self.sc = scene(tree or _tree(), PIECE)
        assembly_instructions(self.sc, tmp_path / "montage.pdf", "fr", self.regions)

    def block(self, part):
        """The cut block of a part: its page, its frames ([x0, y0, x1, y1] from the page's bottom left), and the
        texts and circles drawn in it before its last frame is noted (a frame is noted once drawn)."""
        i = next(k for k, r in enumerate(self.regions) if r["kind"] == "block" and r.get("part") == part)
        j = next((k for k in range(i + 1, len(self.regions)) if self.regions[k]["kind"] in ("block", "step")),
                 len(self.regions))
        frames = []
        for k in range(i + 1, j):
            if self.regions[k]["kind"] == "frame":
                x0, t0, x1, t1 = self.regions[k]["box"]
                frames.append((x0, 297 - t1, x1, 297 - t0))
                j = k + 1
        self.block_lines = [ln for ln in self.lines if i < ln["n"] < j]
        return (self.regions[i]["page"], frames, [t for t in self.texts if i < t["n"] < j],
                [c for c in self.circles if i < c["n"] < j])


def _overlap(a, b, gap=0.0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def test_a_step_that_only_cuts_draws_no_picture_of_the_piece(monkeypatch, tmp_path):
    """A step that cuts a board and brings in nothing draws no picture of what is there: it would show the
    piece as the step before left it, half a page that says nothing of the cut. Its number heads the half
    page its cut is drawn in, and its screen has no picture of its own."""
    d = Drawn(monkeypatch, tmp_path)
    assert d.pictures == [["left"], ["top"], ["plate", "batten"]]
    for n, part in ((1, "left"), (2, "top")):
        step = next(r for r in d.regions if r["kind"] == "step" and r["step"] == n)
        assert step.get("picture") is False
        assert d.block(part)[0] == step["page"]


def test_a_cuts_measures_are_all_printed_inside_its_frame_and_none_over_another(monkeypatch, tmp_path):
    """Every distance of a cut is printed, inside the frame it belongs to, and none is set over another text
    of the frame or over a line's number. The frame says its unit once, in a note, and no value carries it
    (sources/sp-46-2003/one-unit)."""
    d = Drawn(monkeypatch, tmp_path)
    for part, said in (("left", {"25", "19.5", "134.5"}), ("top", {"25", "31.5"})):
        _, frames, texts, circles = d.block(part)
        x0, y0, x1, y1 = frames[0]
        assert said <= {t["s"] for t in texts}, part
        assert [t["s"] for t in texts].count("mm") == 1 and not [t["s"] for t in texts if t["s"].endswith(" mm")]
        for t in texts:
            assert x0 <= t["box"][0] and t["box"][2] <= x1 and y0 <= t["box"][1] and t["box"][3] <= y1, (part, t)
        for a in (t for t in texts if t["color"] == sheets.DIM):
            for b in texts:
                assert b is a or not _overlap(a["box"], b["box"]), (part, a["s"], b["s"])
            for c in circles:
                (cx, cy), r = c["at"], c["r"]
                assert not _overlap(a["box"], (cx - r, cy - r, cx + r, cy + r)), (part, a["s"])


def test_each_pass_says_how_deep_it_goes(monkeypatch, tmp_path):
    """A cut that does not go through the board is a pass of a given depth, the setting that makes a rebate:
    each one's depth is printed in its frame, 7.5 then 19 mm for the rebate."""
    d = Drawn(monkeypatch, tmp_path)
    for part, depths in (("left", ["7.5", "19"]), ("top", ["7.5", "19"])):
        said = [t["s"] for t in d.block(part)[2]]
        assert all(x in said for x in depths), (part, said)


def test_the_lines_are_numbered_from_one_each_number_seen(monkeypatch, tmp_path):
    """The saw lines are numbered I, II, III... with no number missing: a line two cuts share is one line, as is
    a notch's side that runs on a longer cut's, and no number is set over another."""
    d = Drawn(monkeypatch, tmp_path)
    from furniture_design.sawing import ROMAN
    for part, lines in (("left", 3), ("top", 2)):
        _, _, texts, circles = d.block(part)
        said = [t for t in texts if t["s"] in ROMAN]
        assert sorted(t["s"] for t in said) == sorted(ROMAN[:lines]), part
        circles = [c for c in circles if c["r"] == 2.6]
        for i, a in enumerate(circles):
            for b in circles[i + 1:]:
                assert math.dist(a["at"], b["at"]) >= a["r"] + b["r"], part


def test_no_two_letters_of_a_step_are_set_over_each_other(monkeypatch, tmp_path):
    """Two parts brought in together, their middles close on paper, carry their letters side by side."""
    d = Drawn(monkeypatch, tmp_path)
    step = next(r for r in d.regions if r["kind"] == "step" and r["step"] == 5)
    letters = [c for c in d.circles if c["page"] == step["page"] and c["r"] == 3.2]
    assert len(letters) >= 2
    for i, a in enumerate(letters):
        for b in letters[i + 1:]:
            assert math.dist(a["at"], b["at"]) >= a["r"] + b["r"] + 0.5


def test_a_cuts_frame_is_as_wide_and_as_tall_as_what_it_shows(monkeypatch, tmp_path):
    """A frame holding a tall board is narrow, one holding a long low board is low: its picture fills it, and a
    screen cut from it is not a sliver of board in white. A block of one board says no count."""
    d = Drawn(monkeypatch, tmp_path)
    [(x0, y0, x1, y1)], [(a0, b0, a1, b1)] = d.block("left")[1], d.block("top")[1]
    assert (x1 - x0) < 0.6 * 180 and (x1 - x0) < (y1 - y0)
    assert (b1 - b0) < 0.75 * 118 and (b1 - b0) < (a1 - a0)
    assert not [r for r in d.regions if r["kind"] == "block" and "count" in r]


def _through(box, a, b):
    """Whether the line from a to b runs through the box."""
    n = max(2, int(math.dist(a, b) / 0.2) + 1)
    return any(box[0] < a[0] + (b[0] - a[0]) * i / n < box[2] and box[1] < a[1] + (b[1] - a[1]) * i / n < box[3]
               for i in range(n + 1))


def test_no_line_of_a_distance_runs_through_a_distance(monkeypatch, tmp_path):
    """A distance or a depth is read whole: no dimension line, extension line or depth arrow of its frame runs
    through its text (feedback mIu2nV7QNA7lANyjEYEr, 2026-11-29: "quelques cotes se chevauchent encore sur les
    pièces étroites et longues"; on a board 400 wide rebated along an edge, the extension lines of 25 mm ran
    through 19.5 mm, and each depth's arrow ran up through its own figure)."""
    d = Drawn(monkeypatch, tmp_path)
    for part in ("left", "top"):
        _, _, texts, _ = d.block(part)
        sizes = [t for t in texts if t["color"] == sheets.DIM]
        thin = [ln for ln in d.block_lines if ln["color"] == sheets.DIM]
        assert sizes and thin
        for t in sizes:
            for ln in thin:
                assert not _through(t["box"], ln["a"], ln["b"]), (part, t["s"], ln["a"], ln["b"])


BENCH = [{"cuts": ["left"]}, {"cuts": ["top"]}, {"add": ["left"], "direction": {"left": "front"}},
         {"add": ["top"], "direction": {"top": "front"}},
         {"add": ["plate"], "builds": "skirting"},
         {"add": ["batten"], "builds": "skirting", "direction": {"batten": "back"}},
         {"add": ["skirting"], "direction": {"skirting": "front"}}]


def _arrows(d, step):
    """The dashed lines a step's picture draws from what comes in to where it goes."""
    i = next(k for k, r in enumerate(d.regions) if r["kind"] == "step" and r["step"] == step)
    return [ln for ln in d.lines if ln["n"] == i and ln["dash"] == [2, 1.2]]


def test_the_first_part_of_an_assembly_put_together_aside_has_no_arrow(monkeypatch, tmp_path):
    """The step that lays down the first part of an assembly put together aside has nothing to bring it to: the
    part is drawn where it lies, with its letter and no arrow; the next part of the assembly has its arrow
    (feedback mIu2nV7QNA7lANyjEYEr: "la première étape (celle qui ne pose qu'une pièce) montre la pièce seule
    avec une flèche vers le haut qui ne mène nulle part")."""
    d = Drawn(monkeypatch, tmp_path, _tree(BENCH, skirting=True))
    first = next(r for r in d.regions if r["kind"] == "step" and r["step"] == 5)
    assert first["brings"] == ["plate"] and first["shows"] == [] and first["guided"] == []
    assert len(first["lettered"]) == 1 and not _arrows(d, 5)
    second = next(r for r in d.regions if r["kind"] == "step" and r["step"] == 6)
    assert second["guided"] == ["batten"] and len(_arrows(d, 6)) == 1


def test_an_assembly_brought_in_whole_shows_its_parts_letters(monkeypatch, tmp_path):
    """An assembly put in place in one piece is drawn with the letters of its parts beside it, which say what
    the thing coming in is, and one arrow (feedback mIu2nV7QNA7lANyjEYEr: "quand un sous-ensemble est posé
    d'un bloc, il n'a pas de lettre dans le dessin")."""
    d = Drawn(monkeypatch, tmp_path, _tree(BENCH, skirting=True))
    marks = {p.id: p.mark for p in d.sc.parts}
    whole = next(r for r in d.regions if r["kind"] == "step" and r["step"] == 7)
    assert whole["wholes"] == ["skirting"] and sorted(whole["brings"]) == ["batten", "plate"]
    assert sorted(whole["lettered"]) == sorted({marks["plate"], marks["batten"]}) and len(whole["lettered"]) == 2
    assert len(_arrows(d, 7)) == 1

