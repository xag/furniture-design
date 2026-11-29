"""furniture-standards@: what a tool's entry is held to, for each use it may be put to.

A standard is knowledge like the rest: rules, and in the tree the criteria that group them
and the levels that say which criteria a use requires (kinds `criterion` and `level`, read by
quern.certify.certificate, which knows nothing of tools). It is a package of its own, beside
furniture-design@: its rules grade an entry and refuse none, so they are not among the rules
every design and every node of the knowledge is held to. A tool is certified by running this
package on it; a better standard is a new version of this file, and nothing that reads
certificates changes.

The figures' reliability is quern's grounding contracts (thinly_witnessed, disagreeing): a
figure rests on the observations its lineage reaches, and is closed when two that could each
be wrong on their own agree. The four contracts here are what needs a tool's own data: its
model drawn, its model against its figures, its figures against each other, and the
languages it says itself in.
"""

from __future__ import annotations

from pathlib import Path

import quern.grounding  # noqa: F401 - registers the grounding contracts the rules call
from quern.certify import register_explainer
from quern.grounding import agree
from quern.library import CounterExample, Library, Package, PackageRef, cache_dir, require
from quern.provenance import Quantity
from quern.solver import SolverDef
from quern.tree import Demonstration, KindDef, Node, Quern, Rule, get_node, register_native

from . import standards_pages as drawn
from . import standards_piece as piece
from . import standards_words as words

STANDARDS = "standards"
# The criteria judged on a piece's assembly instructions as they were drawn (pages.model): until they are
# drawn these cannot hold, so whoever offers to draw them asks every other criterion of the level first.
ON_THE_PAGES = ("pages-are-drawn-not-written", "steps-show-how-parts-attach", "steps-show-their-parts")


# --- the contracts ------------------------------------------------------------------------

def _tool(tree: Quern, path: str) -> Node:
    node = get_node(tree, path)
    if node is None:
        raise ValueError(f"no node at '{path}'")
    return node


def _solids(model) -> list[dict]:
    if not isinstance(model, dict):
        return []
    return list(model.get("parts") or []) + [s for pose in (model.get("poses") or {}).values() for s in pose]


def model_draws(tree: Quern, tool: str) -> float:
    """1 when the tool's payload model draws as line art (its parts, and its flat pose), else 0."""
    from . import lineart

    model = _tool(tree, tool).payload.get("model")
    if not isinstance(model, dict) or not model.get("parts"):
        return 0.0
    try:
        solids = list(model["parts"]) + list((model.get("poses") or {}).get("flat") or [])
        return 1.0 if lineart.draw(lineart.solids(solids), lineart.View.axo(), px=300).lines else 0.0
    except Exception:  # noqa: BLE001 - a model that does not draw is one that does not draw
        return 0.0


def _measure(solid: dict, of: str) -> float | None:
    op = solid.get("op")
    try:
        if op == "cyl":
            return {"diameter": 2.0 * solid["r"], "height": float(solid["h"]), "length": float(solid["h"])}.get(of)
        if op in ("box", "rbox"):
            ext = [abs(h - lo) for lo, h in zip(solid["lo"], solid["hi"])]
            return {"x": ext[0], "y": ext[1], "z": ext[2], "length": max(ext), "thickness": min(ext),
                    "width": sorted(ext)[1]}.get(of)
        if op == "prism":
            return {"x": abs(solid["x"][1] - solid["x"][0])}.get(of)
    except (KeyError, TypeError, IndexError):
        return None
    return None


def _mismatches(tree: Quern, tool: str) -> list[str]:
    node = _tool(tree, tool)
    out = []
    for s in _solids(node.payload.get("model")):
        tag = s.get("shows") if isinstance(s, dict) else None
        if not isinstance(tag, dict):
            continue
        q = node.params.get(tag.get("param"))
        got = _measure(s, str(tag.get("of", "")))
        if q is None or got is None:
            out.append(f"{tag.get('param')}: a solid is tagged as showing it, and it is not a figure "
                       f"of the tool that a {s.get('op')} measures as {tag.get('of')}")
        elif not agree(Quantity(value=got, unit=q.unit, provenance="derived", grounded=False), q):
            out.append(f"{tag['param']}: the model's solid measures {got:g}, the figure is {q.value:g}")
    return out


def model_mismatches(tree: Quern, tool: str) -> float:
    """How many solids of the tool's model, tagged "shows": {"param", "of"}, do not measure the
    figure they are tagged with (of: diameter, length, width, thickness, height, x, y or z)."""
    return float(len(_mismatches(tree, tool)))


def model_shown(tree: Quern, tool: str) -> float:
    """How many of the tool's figures a solid of its model is tagged as showing."""
    node = _tool(tree, tool)
    return float(len({s["shows"].get("param") for s in _solids(node.payload.get("model"))
                      if isinstance(s, dict) and isinstance(s.get("shows"), dict)} & set(node.params)))


def _out_of_order(tree: Quern, tool: str) -> list[str]:
    p = {k: q.value for k, q in _tool(tree, tool).params.items()}
    out = [f"{k} ({p[k]:g}) is above {k[:-4]}_max ({p[k[:-4] + '_max']:g})"
           for k in sorted(p) if k.endswith("_min") and k[:-4] + "_max" in p and p[k] > p[k[:-4] + "_max"]]
    for low, high in (("blade_thickness", "kerf"), ("kerf", "max_kerf")):
        if low in p and high in p and p[low] > p[high]:
            out.append(f"{low} ({p[low]:g}) is above {high} ({p[high]:g})")
    return out


def figures_out_of_order(tree: Quern, tool: str) -> float:
    """How many pairs of the tool's figures contradict each other: a minimum above its maximum
    (<x>_min, <x>_max), a blade's body thicker than its cut, a cut wider than the widest blade."""
    return float(len(_out_of_order(tree, tool)))


def _languages() -> list[str]:
    """The languages furniture-design writes its documents in."""
    from . import drawings, report, sheets, viewer
    return sorted(set(report.TEXT) & set(drawings.LABELS) & set(sheets.LABELS) & set(viewer.WORDS))


def _unsaid(tree: Quern, tool: str) -> list[str]:
    say = _tool(tree, tool).payload.get("say") or {}
    return [lang for lang in _languages()
            if not ((say.get(lang) or {}).get("name") and (say.get(lang) or {}).get("method"))]


def unsaid_languages(tree: Quern, tool: str) -> float:
    """How many of the languages the documents are written in the tool does not say its name and
    its method in (payload say.<language>.name and .method)."""
    return float(len(_unsaid(tree, tool)))


NATIVES = {
    "furniture/model_draws": model_draws,
    "furniture/model_mismatches": model_mismatches,
    "furniture/model_shown": model_shown,
    "furniture/figures_out_of_order": figures_out_of_order,
    "furniture/unsaid_languages": unsaid_languages,
}

EXPLAINERS = {
    "furniture/model_mismatches": _mismatches,
    "furniture/figures_out_of_order": _out_of_order,
    "furniture/unsaid_languages": lambda tree, tool: [f"not said in {lang}" for lang in _unsaid(tree, tool)],
}


# --- the criteria and the levels --------------------------------------------------------------

def _criterion(id_: str, name: str, measures: str, *rules: str, of: str = "tool", per: tuple = ()) -> Node:
    """`per`: the clauses of the knowledge the criterion is held for, when it rests on a publication."""
    return Node(id=id_, kind="criterion", name=name, links={"per": list(per)} if per else {},
                payload={"applies_to": of, "measures": measures, "rules": list(rules), "say": words.SAY[id_]})


def _level(id_: str, name: str, *criteria: str, of: str = "tool", allows: tuple = ()) -> Node:
    return Node(id=id_, kind="level", name=name, payload={"of": of, "allows": list(allows), "say": words.SAY[id_]},
                links={"requires": [f"{STANDARDS}/{c}" for c in criteria]})


def guidance() -> Node:
    """What whoever writes a tool or a piece is told of the standards: a branch to merge beside the
    knowledge's own guidance."""
    from .guidance import branch, say

    return branch(
        say("certifying-a-tool", "A tool is certified, not only written", """
            A tool is not done when it is written: it is certified against the standards (their criteria, and
            the uses each level stands for). Its certificate says the uses it is fit for and, for each it is
            not yet, what to do, in the standards' own words: go on until it is certified, in the same
            conversation, without being asked. A value counts as observed only when the words printed are found
            in its source's document with that value: give each clause payload rows ({param: the words as
            printed}) and an address the document can be fetched from. A figure derived_from two documents, or
            from a document and the figure of another tool it must equal ("tools/<id>/<param>": the disc a
            sander takes), rests on two observations."""),
        say("certifying-a-pieces-design", "A piece's design is certified with its ledger", """
            What is hinged is a motion too (type turn: the line it turns about, where that line is, and how
            far it turns, in degrees): a turning part is held when that line lies on it and on the part that
            carries its hinges, and must cross nothing through its travel.
            A piece's design is certified against the same standards (the criteria and levels of a piece): its
            certificate says the uses the design is fit for and, for each it is not yet, what to do. It reads
            the piece and its ledger together. Every sentence of the purpose is answered by a decision of the
            ledger whose payload answers quotes the words it answers, and which links realised_by to the parts,
            assemblies, joints or motions of the piece that realise it ("pieces/<piece>/..."); a quantity the
            ledger states in words is a figure of that decision (payload figures: [{"says": the words, "value",
            "unit", "tolerance"?, "is": an expression over the piece's params}]) the model must give. Every
            part is held: by a joint that joins it (links joins) to another part, or by a motion that moves
            it. What the piece is fixed to or must clear (a wall, a lintel, the top of the chest it stands on)
            is a part that is already there: kind part with payload existing saying what it is, placed and
            sized as measured, joined by the joints that fix the piece to it; a joint never says in words what
            it is fixed to. A motion holds what it moves as a whole: the parts it moves together are each
            joined to another of them. What moves is a node of kind motion
            beneath the piece (its kind says what it states); a sliding part is held when its guides stop it on
            both sides, and must cross nothing along its travel. When the certificate asks how the piece works
            and the person has not said (which part runs in which, what is fixed to what), ask them: do not
            decide it for them and do not write a decision they did not make."""),
        say("instructions-at-their-level", "When a piece's assembly instructions are shown", """
            A piece's assembly instructions are shown to the person only once its design reaches the level that
            allows them (the level whose payload allows names assembly). Until then, say so to the person when
            they ask for the instructions, and do what the certificate says is left.""",
            f"{STANDARDS}/piece-instructions"),
    )


def knowledge() -> list[Node]:
    """The branch a tree mounts beside the knowledge: the criteria a tool is judged by and the levels
    it may reach, most demanding last."""
    return [Node(id=STANDARDS, kind="", children=[
        _criterion("tool-is-identified", "The tool names its maker and the clauses it is read from", "completeness",
                   "a-tool-names-its-maker", "a-tool-rests-on-clauses"),
        _criterion("tool-is-drawn", "The tool has a model that draws", "presentation", "a-tool-has-a-model-that-draws"),
        _criterion("tool-drawing-is-true", "The model shows the tool's figures", "consistency",
                   "a-tools-model-shows-its-figures"),
        _criterion("tool-is-said", "The tool says its name and method in every language", "completeness",
                   "a-tool-says-itself-in-every-language"),
        _criterion("saw-states-its-cut", "A saw states its cut and its depth", "completeness",
                   "a-saw-states-its-cut", "a-saw-states-its-depth"),
        _criterion("tool-figures-are-consistent", "The tool's figures do not contradict each other", "consistency",
                   "a-tools-figures-are-in-order", "a-tools-figures-agree-with-what-they-are-read-from"),
        _criterion("tool-figures-are-observed", "Every figure was found printed in a document", "reliability",
                   "a-tools-figures-each-rest-on-an-observation"),
        _criterion("tool-figures-are-closed", "Every figure rests on two observations that agree", "reliability",
                   "a-tools-figures-each-rest-on-two-observations"),
        _level("tool-listed", "Shown, drawn, in a person's tools", "tool-is-identified", "tool-is-drawn"),
        _level("tool-cuts-parts", "Its figures are read by a piece's checks", "tool-is-identified", "saw-states-its-cut",
               "tool-figures-are-consistent", "tool-figures-are-observed"),
        _level("tool-in-instructions", "Drawn at work in assembly instructions", "tool-is-identified",
               "tool-is-drawn", "tool-drawing-is-true", "tool-is-said", "tool-figures-are-consistent"),
        _level("tool-shared", "Taken into the shared packages", "tool-is-identified", "tool-is-drawn",
               "tool-drawing-is-true", "tool-is-said", "saw-states-its-cut", "tool-figures-are-consistent",
               "tool-figures-are-observed", "tool-figures-are-closed"),
        _criterion("piece-is-explained", "Every sentence of the piece's purpose is answered by a decision that names "
                   "what realises it", "completeness", "a-pieces-purpose-is-answered",
                   "a-pieces-decisions-name-what-realises-them", of="piece"),
        _criterion("piece-agrees-with-its-ledger", "The model gives the numbers the piece's ledger states",
                   "consistency", "a-pieces-stated-numbers-are-checked", "a-pieces-figures-are-those-of-its-model",
                   of="piece"),
        _criterion("piece-holds-together", "Every part is fixed by a joint or moved by a motion, and every "
                   "joint joins parts of the model", "completeness",
                   "a-pieces-parts-are-fixed-or-guided", "a-pieces-joints-join-what-is-modelled", of="piece"),
        _criterion("piece-mechanisms-work", "What slides is held on both sides, what turns is carried, and each "
                   "has room along its travel", "consistency", "a-pieces-motions-are-stated",
                   "a-pieces-sliding-parts-are-held", "a-pieces-sliding-parts-have-room",
                   "a-pieces-turning-parts-are-carried", "a-pieces-turning-parts-have-room", of="piece"),
        _criterion("piece-parts-fit", "No two parts fill the same space, and nothing already there stands in front "
                   "of them", "consistency", "a-pieces-parts-fill-their-own-space",
                   "a-pieces-front-is-clear-of-what-is-there", of="piece"),
        _criterion("piece-steps-build-it", "The assembly steps bring in every part, make every part's cuts and "
                   "close every joint, each once its parts are in, and no part crosses another on its way in",
                   "completeness", "a-pieces-steps-bring-in-every-part", "a-pieces-steps-make-every-cut",
                   "a-pieces-steps-close-every-joint",
                   "a-pieces-parts-reach-their-place", of="piece"),
        _criterion("piece-can-be-made", "Every part says what it is cut from and with, and every joint what "
                   "fastens it and how many", "completeness", "a-pieces-parts-say-what-they-are-cut-from",
                   "a-pieces-parts-say-how-they-are-cut",
                   "a-pieces-joints-say-what-fastens-them", of="piece"),
        _criterion("pages-are-drawn-not-written", "No page of the instructions says in a sentence what it could draw",
                   "presentation", "a-pieces-pages-carry-no-sentence", of="piece",
                   per=("sources/ikea-why-only-pictures/pictures-not-words",)),
        _criterion("steps-show-how-parts-attach", "Each step attaches one kind of part, drawn apart with a line "
                   "to where it goes, and shows what fastens each joint it closes", "presentation",
                   "a-pieces-steps-attach-one-kind-of-part", "a-pieces-new-parts-are-drawn-apart-with-a-line",
                   "a-pieces-fastenings-are-shown", of="piece",
                   per=("sources/agrawala-2003/grouping", "sources/agrawala-2003/step-by-step",
                        "sources/agrawala-2003/action-diagrams")),
        _criterion("steps-show-their-parts", "Each step's picture shows the parts it brings in, each kind "
                   "with its letter, and enough of those already there to place them", "presentation",
                   "a-pieces-new-parts-are-visible", "a-pieces-steps-keep-their-context", of="piece",
                   per=("sources/agrawala-2003/visibility", "sources/agrawala-2003/visibility-scores")),
        _criterion("constraint-is-verified", "A rule that judges the piece verifies the constraint", "completeness",
                   "a-constraint-is-verified-by-a-rule-that-judges-the-piece", of="constraint"),
        _criterion("constraint-is-met", "The piece meets the constraint", "consistency", "a-constraint-is-met",
                   of="constraint"),
        _level("constraint-holds", "Verified by a rule, and met", "constraint-is-verified", "constraint-is-met",
               of="constraint"),
        _criterion("discipline-is-proven", "Each of its rules holds on an example and refuses a counter-example",
                   "completeness", "a-discipline-is-proven", of="discipline"),
        _criterion("discipline-is-sourced", "The discipline names the clauses it is taken from", "completeness",
                   "a-discipline-rests-on-clauses", of="discipline"),
        _criterion("discipline-reads-its-figures", "Its rules read their figures and carry none of their own",
                   "consistency", "a-disciplines-rules-carry-no-figure",
                   "a-disciplines-figures-agree-with-what-they-are-read-from", of="discipline"),
        _criterion("discipline-figures-are-observed", "Every figure is stated by a source the server fetched",
                   "reliability", "a-disciplines-figures-each-rest-on-an-observation", of="discipline"),
        _criterion("discipline-figures-are-closed", "Every figure is stated by two sources the server fetched, "
                   "which agree", "reliability", "a-disciplines-figures-each-rest-on-two-observations",
                   of="discipline"),
        _criterion("discipline-formulas-are-sourced", "Every formula gives back a value that a source the server "
                   "fetched states", "reliability", "a-disciplines-formulas-each-give-back-a-stated-value",
                   of="discipline"),
        _criterion("discipline-formulas-are-proven", "Every formula is proven", "reliability",
                   "a-disciplines-formulas-are-each-proven", of="discipline"),
        _criterion("discipline-is-said", "Its rules say what is wrong in every language", "presentation",
                   "a-discipline-says-itself-in-every-language", of="discipline"),
        _level("discipline-judges", "Its rules judge the person's pieces", "discipline-is-proven", of="discipline"),
        _level("discipline-grounded", "Its figures are stated by sources the server fetched", "discipline-is-proven",
               "discipline-is-sourced", "discipline-reads-its-figures", "discipline-figures-are-observed",
               of="discipline"),
        _level("discipline-formulas-sourced", "Its formulas give back values that sources the server fetched state",
               "discipline-is-proven", "discipline-formulas-are-sourced", of="discipline"),
        _level("discipline-formulas-proven", "Its formulas are proven", "discipline-is-proven",
               "discipline-formulas-are-proven", of="discipline"),
        _level("discipline-shared", "Taken into the shared packages", "discipline-is-proven", "discipline-is-sourced",
               "discipline-reads-its-figures", "discipline-figures-are-observed", "discipline-figures-are-closed",
               "discipline-formulas-are-sourced", "discipline-is-said", of="discipline"),
        _criterion("piece-meets-its-constraints", "The design meets every constraint its notes state", "consistency",
                   "a-pieces-constraints-are-met", of="piece"),
        _level("piece-settled", "Its design says what the person asked for", "piece-is-explained",
               "piece-agrees-with-its-ledger", "piece-meets-its-constraints", of="piece"),
        _level("piece-works", "It holds together and what moves in it works", "piece-is-explained",
               "piece-agrees-with-its-ledger", "piece-meets-its-constraints", "piece-holds-together", "piece-parts-fit",
               "piece-mechanisms-work", of="piece"),
        _level("piece-buildable", "It can be cut and fastened from what it states", "piece-is-explained",
               "piece-agrees-with-its-ledger", "piece-meets-its-constraints", "piece-holds-together", "piece-parts-fit",
               "piece-mechanisms-work", "piece-can-be-made", of="piece"),
        _level("piece-instructions", "Its assembly instructions are shown", "piece-is-explained",
               "piece-agrees-with-its-ledger", "piece-meets-its-constraints", "piece-holds-together", "piece-parts-fit",
               "piece-mechanisms-work",
               "piece-can-be-made", "piece-steps-build-it", "pages-are-drawn-not-written", "steps-show-how-parts-attach",
               "steps-show-their-parts", of="piece",
               allows=("assembly",)),
    ])]


# --- a tool that meets the standard, and the ways one does not ------------------------------

def _printed(value: float, unit: str, where: str) -> Quantity:
    return Quantity(value=value, unit=unit, provenance="published", grounded=True, source=where)


def _read(value: float, unit: str, *refs: str) -> Quantity:
    return Quantity(value=value, unit=unit, provenance="derived", grounded=False, derived_from=list(refs))


def _document(id_: str, pad: float = 125.0, grounded: bool = True) -> Node:
    q = _printed(pad, "mm", "Technical data")
    return Node(id=id_, kind="source", name=f"An example maker's {id_}",
                payload={"publisher": "An example maker", "authority": "maker", "licence": "copyrighted"},
                children=[Node(id="data", kind="clause", payload={"locator": "Technical data"},
                               params={"pad_diameter": q if grounded else q.model_copy(update={"grounded": False}),
                                       "speed_min": _printed(6000, "1/min", "Technical data"),
                                       "speed_max": _printed(12000, "1/min", "Technical data"),
                                       "kerf": _printed(2.0, "mm", "Technical data"),
                                       "max_cut_depth": _printed(50.0, "mm", "Technical data")})])


_PAD = {"op": "cyl", "r": 62.5, "h": 10, "axis": "z", "at": [0, 0, 0],
        "shows": {"param": "pad_diameter", "of": "diameter"}}
_BODY = {"op": "rbox", "lo": [-40, -60, 10], "hi": [40, 60, 120], "r": 12, "axis": "z"}
_SAY = {lang: {"name": "Example sander", "method": ["Sand."]} for lang in ("fr", "en")}


def example_tool(*, documents: tuple[str, ...] = ("manual", "page"), pad: float = 125.0, maker: str = "An example maker",
                 model: dict | None = None, say: dict | None = None, per: bool = True, saw: bool = False,
                 speed_min: float = 6000, drop: tuple[str, ...] = ()) -> Node:
    """An example sander (or, with saw, a saw) read from the documents named."""
    def refs(name: str) -> list[str]:
        return [f"sources/{d}/data/{name}" for d in documents]
    params = {"pad_diameter": _read(pad, "mm", *refs("pad_diameter")),
              "speed_min": _read(speed_min, "1/min", *refs("speed_min")),
              "speed_max": _read(12000, "1/min", *refs("speed_max"))}
    payload = {"maker": maker, "does": "sands wood", "say": _SAY if say is None else say,
               "model": {"parts": [_PAD, _BODY]} if model is None else model}
    if saw:
        payload["saw_kind"] = "pull saw"
        params |= {"kerf": _read(2.0, "mm", *refs("kerf")), "max_cut_depth": _read(50.0, "mm", *refs("max_cut_depth"))}
    return Node(id="example-sander", kind="tool", name="Example sander", payload=payload,
                params={k: v for k, v in params.items() if k not in drop},
                links={"per": [f"sources/{d}/data" for d in documents]} if per else {})


def example_discipline(*, documents: tuple[str, ...] = ("manual", "page"), per: bool = True,
                       rules: tuple[str, ...] = ("a-disc-fits-its-pad",), numbers: tuple[float, ...] = (0, 1),
                       unsaid: tuple[str, ...] = (), formulas: list[dict] | None = None) -> Node:
    """An example discipline, kept: one figure read from the documents named, and what whoever kept it saw
    of its rules and of its formulas (by default one solver, which gives back a stated value and is proven)."""
    seen = [{"name": "example/fit", "is": "solver", "reproduces": 1, "proven": 1}] if formulas is None else formulas
    return Node(id="example-discipline", kind="discipline", name="An example discipline",
                payload={"judges": "whether a disc is the size of the pad it goes on",
                         "observed": {"rules": list(rules), "numbers": list(numbers), "unsaid": list(unsaid),
                                      "formulas": seen}},
                params={"pad_diameter": _read(125.0, "mm", *[f"sources/{d}/data/pad_diameter" for d in documents])},
                links={"per": [f"sources/{d}/data" for d in documents]} if per else {})


def example_constraint(*, verified_by: tuple[str, ...] = ("a-disc-fits-its-pad",), judged: int = 1, broken: int = 0,
                       untold: int = 0, observed: bool = True) -> Node:
    """An example constraint of a piece's ledger, as whoever certifies the piece reads it: what each rule it
    names found on the piece."""
    seen = [{"rule": r, "defined": True, "judged": judged, "holds": judged - broken, "broken": broken,
             "untold": untold} for r in verified_by]
    return Node(id="the-disc-fits", kind="constraint", name="The disc is the size of the pad.",
                payload={"verified_by": list(verified_by)} | ({"observed": seen} if observed else {}))


def _world(tool: Node | None = None, *, documents: list[Node] | None = None, standards: Node | None = None,
           discipline: Node | None = None, constraint: Node | None = None) -> list[Node]:
    from .knowledge import instruction_sources

    return [Node(id="sources", kind="", children=(documents or [_document("manual"), _document("page")])
                 + instruction_sources()),
            Node(id="tools", kind="", children=[tool or example_tool(), example_tool(saw=True).model_copy(
                update={"id": "example-saw", "name": "Example saw"})]),
            Node(id="disciplines", kind="", children=[discipline or example_discipline()]),
            Node(id="example-constraints", kind="", children=[constraint or example_constraint()]),
            standards or knowledge()[0]]


SPEC = {
    "furniture/model_draws": [
        Demonstration(contract="furniture/model_draws", nodes=_world(), args=["tools/example-sander"], expect=1,
                      because="a pad and a body: it draws"),
        Demonstration(contract="furniture/model_draws", nodes=_world(example_tool(model={})),
                      args=["tools/example-sander"], expect=0, because="a tool with no model has no drawing"),
        Demonstration(contract="furniture/model_draws",
                      nodes=_world(example_tool(model={"parts": [{"op": "sphere", "r": 10}]})),
                      args=["tools/example-sander"], expect=0, because="a solid line art has no op for draws nothing"),
    ],
    "furniture/model_mismatches": [
        Demonstration(contract="furniture/model_mismatches", nodes=_world(), args=["tools/example-sander"], expect=0,
                      because="the solid tagged as the pad measures the pad's diameter"),
        Demonstration(contract="furniture/model_mismatches", nodes=_world(example_tool(pad=150.0)),
                      args=["tools/example-sander"], expect=1,
                      because="the pad drawn is 125 and the figure says 150: one of them is wrong"),
    ],
    "furniture/model_shown": [
        Demonstration(contract="furniture/model_shown", nodes=_world(), args=["tools/example-sander"], expect=1,
                      because="one figure, the pad's diameter, is shown by a solid"),
        Demonstration(contract="furniture/model_shown", nodes=_world(example_tool(model={"parts": [_BODY]})),
                      args=["tools/example-sander"], expect=0, because="a model none of whose solids is tagged"),
    ],
    "furniture/figures_out_of_order": [
        Demonstration(contract="furniture/figures_out_of_order", nodes=_world(), args=["tools/example-sander"],
                      expect=0, because="the slowest speed is under the fastest"),
        Demonstration(contract="furniture/figures_out_of_order", nodes=_world(example_tool(speed_min=20000)),
                      args=["tools/example-sander"], expect=1, because="a minimum above its maximum"),
    ],
    "furniture/unsaid_languages": [
        Demonstration(contract="furniture/unsaid_languages", nodes=_world(), args=["tools/example-sander"], expect=0,
                      because="its name and method in French and in English"),
        Demonstration(contract="furniture/unsaid_languages", nodes=_world(example_tool(say={"en": _SAY["en"]})),
                      args=["tools/example-sander"], expect=1, because="said in English only"),
    ],
}


NATIVES |= piece.NATIVES | drawn.NATIVES
EXPLAINERS |= piece.EXPLAINERS | drawn.EXPLAINERS
SPEC |= piece.SPEC | drawn.SPEC


def register() -> None:
    for name, fn in NATIVES.items():
        register_native(name, fn, SPEC[name])
    for name, fn in EXPLAINERS.items():
        register_explainer(name, fn)


# --- the package: kinds, rules, criteria and levels ------------------------------------------

VOCABULARY = [
    KindDef(kind="motion", description=(
        "Something of a piece that moves, beneath the piece: payload type (slide, or turn for what is hinged), "
        "axis (x, y or z: the way it slides, or the line it turns about) and travel ([from, to] from where the "
        "parts are modelled, in mm for a slide and in degrees for a turn, anticlockwise positive seen with the "
        "two other axes in their order; numbers or expressions over the piece's params); for a turn, pivot "
        "([a, b]: where the line it turns about is, in the plane across the axis, in the piece's frame); the "
        "link moves to the parts or assemblies that move, and guided_by to the parts that guide them or that "
        "carry their hinges. It places and weighs nothing."),
        links={"moves": "the parts or assemblies that move",
               "guided_by": "the parts that guide them, or that carry their hinges"}),
    KindDef(kind="discipline", description=(
        "A field of knowledge the installed packages do not hold, which a package of a person's own adds so "
        "that their pieces are judged by it: its kinds, its rules and what its rules calculate with, written "
        "by whoever adds it, and kept once each rule holds on an example and refuses a counter-example. The "
        "node says what the field is (name) and what it judges (payload judges, a sentence); its params are "
        "the figures its rules read (a limit, a coefficient), each derived_from the param of a clause that "
        "prints it; it links per to the clauses it is taken from. payload observed is written by whoever "
        "keeps it, never by its author: rules (the names of its rules, each proven), numbers (the numbers "
        "its rules' expressions carry), unsaid (the languages one of its rules does not say itself in) and "
        "formulas (each solver, and each rule that calculates in its own expression: {name, is: solver or "
        "rule, reproduces: how many values stated by a source the server fetched it gives back, proven: "
        "how many proofs of it were verified}). A formula no source backs is kept all the same: what it "
        "rests on is a level of the discipline's certificate."),
        params={"<figure>": "a value its rules read, in its unit, derived_from the clause that prints it"},
        links={"per": "the clauses it is taken from"}),
]

_MEASURES = ("completeness", "reliability", "consistency", "presentation")

RULES = [
    Rule(name="a-criterion-measures-one-of-the-four-qualities", kind="criterion",
         expr=" or ".join(f"payload(self, 'measures', '') == '{m}'" for m in _MEASURES),
         description="A criterion of these standards measures completeness, reliability, consistency or "
                     "presentation."),
    Rule(name="a-constraint-is-verified-by-a-rule-that-judges-the-piece", kind="constraint",
         expr="superseded(self) or (len(payload(self, 'verified_by', '')) > 0 "
              "and len(payload(self, 'observed', '')) > 0 "
              "and every(o, payload(self, 'observed', ''), field(o, 'judged', 0) > 0))",
         description="Name in the constraint's payload verified_by the rules that verify it, each a rule that "
                     "is defined and judges something in the piece: an installed rule, or one of a discipline "
                     "added to the person's own package for what no installed rule judges."),
    Rule(name="a-pieces-constraints-are-met", kind="piece",
         expr="every(c, nodes('constraint'), superseded(c) or every(o, payload(c, 'observed', ''), "
              "field(o, 'broken', 0) == 0 and field(o, 'untold', 0) == 0))",
         description="Change the design until every rule that a constraint of the piece's notes names holds on "
                     "the piece, and can tell; or, when the constraint no longer stands, supersede it."),
    Rule(name="a-disciplines-formulas-each-give-back-a-stated-value", kind="discipline",
         expr="every(f, payload(self, 'observed.formulas', ''), field(f, 'reproduces', 0) > 0)",
         description="Hold every formula of the discipline to a value a source states: write a calculation as a "
                     "solver, add the source's worked case as a clause (its answer as a param, with the words it "
                     "is stated in and an address that can be fetched), and give the solver a demonstration that "
                     "names that param as what it expects. A formula no source backs is kept all the same."),
    Rule(name="a-disciplines-formulas-are-each-proven", kind="discipline",
         expr="every(f, payload(self, 'observed.formulas', ''), field(f, 'proven', 0) > 0)",
         description="Prove every formula of the discipline: write the calculation as a solver and give its "
                     "derivation, from equations that sources the server can fetch state (each in its clause, "
                     "with the source's own words) to the formula, each step an equality whoever keeps the "
                     "discipline checks, the solver then answering the derived formula over the range stated."),
    Rule(name="a-constraint-is-met", kind="constraint",
         expr="superseded(self) or every(o, payload(self, 'observed', ''), "
              "field(o, 'broken', 0) == 0 and field(o, 'untold', 0) == 0)",
         description="Change the design until every rule the constraint names holds on the piece, and can tell."),
    Rule(name="a-discipline-is-proven", kind="discipline", expr="len(payload(self, 'observed.rules', '')) > 0",
         description="Give the discipline at least one rule, with an example it holds on and a counter-example "
                     "it must refuse."),
    Rule(name="a-discipline-rests-on-clauses", kind="discipline",
         expr="len(linked(self, 'per')) > 0 and every(c, linked(self, 'per'), kind(c) == 'clause')",
         description="Link the discipline per to the clauses of the publications it is taken from, each under "
                     "its source."),
    Rule(name="a-disciplines-rules-carry-no-figure", kind="discipline",
         expr="every(n, payload(self, 'observed.numbers', ''), n == 0 or n == 1)",
         description="A rule carries no number a source states: state each figure as a param of the discipline, "
                     "derived_from the clause that prints it, and have the rule read it (param('disciplines/<id>', "
                     "'<figure>')). Only 0 and 1 are written in an expression."),
    Rule(name="a-disciplines-figures-each-rest-on-an-observation", kind="discipline",
         expr="solve('grounding/thinly_witnessed', self, 1) == 0",
         description="Derive every figure of the discipline from a clause of a source the server can fetch, which "
                     "states that value: give the words exactly as the source states them (the clause's payload "
                     "rows) and the source's address."),
    Rule(name="a-disciplines-figures-each-rest-on-two-observations", kind="discipline",
         expr="solve('grounding/thinly_witnessed', self) == 0",
         description="Close every figure of the discipline: derive it from a second source the server can fetch, "
                     "which states the same value."),
    Rule(name="a-disciplines-figures-agree-with-what-they-are-read-from", kind="discipline",
         expr="solve('grounding/disagreeing', self) == 0",
         description="A figure of the discipline and a value it is derived from differ: find which is right (a "
                     "unit, another case of the publication) and correct it."),
    Rule(name="a-discipline-says-itself-in-every-language", kind="discipline",
         expr="len(payload(self, 'observed.unsaid', '')) == 0",
         description="Give every rule of the discipline its messages (red: what is wrong when it does not hold) "
                     "in every language a piece is made in."),
    Rule(name="a-tool-names-its-maker", kind="tool", expr="len(payload(self, 'maker', '')) > 0",
         description="Name the tool's maker (payload maker)."),
    Rule(name="a-tool-rests-on-clauses", kind="tool",
         expr="len(linked(self, 'per')) > 0 and every(c, linked(self, 'per'), kind(c) == 'clause')",
         description="Link the tool per to the clauses of its maker's documents it is read from."),
    Rule(name="a-tool-says-itself-in-every-language", kind="tool",
         expr="solve('furniture/unsaid_languages', self) == 0",
         description="Say the tool's name and method (payload say.<language>.name and .method) in every "
                     "language the documents are written in."),
    Rule(name="a-tool-has-a-model-that-draws", kind="tool", expr="solve('furniture/model_draws', self) == 1",
         description='Give the tool its model (payload model {"parts": [solid, ...]}, mm, Z up, built from the '
                     "maker's dimensions and photos): it is drawn from it."),
    Rule(name="a-tools-model-shows-its-figures", kind="tool",
         expr="solve('furniture/model_mismatches', self) == 0 and solve('furniture/model_shown', self) > 0",
         description='Tag the solids of the model that show a figure ("shows": {"param", "of"}), each measuring '
                     "the figure it shows, so the drawing is held to the figures."),
    Rule(name="a-tools-figures-are-in-order", kind="tool", expr="solve('furniture/figures_out_of_order', self) == 0",
         description="A tool's figures do not contradict each other: correct the one that is wrong."),
    Rule(name="a-tools-figures-each-rest-on-an-observation", kind="tool",
         expr="solve('grounding/thinly_witnessed', self, 1) == 0",
         description="Derive every figure from a clause whose value was found printed in its document: give the "
                     "words exactly as printed (the clause's payload rows) and an address that can be fetched."),
    Rule(name="a-tools-figures-each-rest-on-two-observations", kind="tool",
         expr="solve('grounding/thinly_witnessed', self) == 0",
         description="Close every figure: derive it from a second document of its maker that prints it (the "
                     "product page, the data sheet, a parts or accessories list), or from the figure of "
                     "another tool it must equal (the disc a sander takes, the hose a port takes)."),
    Rule(name="a-tools-figures-agree-with-what-they-are-read-from", kind="tool",
         expr="solve('grounding/disagreeing', self) == 0",
         description="A figure and a value it is derived from differ: find which is right (a unit, another "
                     "variant of the tool) and correct it."),
    Rule(name="a-saw-states-its-cut", kind="tool",
         expr="len(payload(self, 'saw_kind', '')) == 0 or states(self, 'kerf') or states(self, 'max_kerf')",
         description="State the cut of the saw's blade (kerf, or max_kerf), from its maker's document."),
    Rule(name="a-pieces-purpose-is-answered", kind="piece", expr="solve('furniture/purpose_uncovered', self) == 0",
         description="Answer every sentence of the piece's purpose with a decision in its ledger whose payload "
                     "answers quotes the words it answers; ask the person what you do not know, and do not "
                     "decide for them how the piece works."),
    Rule(name="a-pieces-decisions-name-what-realises-them", kind="piece",
         expr="solve('furniture/unrealised_decisions', self) == 0",
         description="Link each decision of the piece's ledger realised_by to the parts, assemblies, joints or "
                     "motions of the piece that realise it."),
    Rule(name="a-pieces-stated-numbers-are-checked", kind="piece", expr="solve('furniture/unchecked_numbers', self) == 0",
         description='Hold the model to every quantity the ledger states in words: a figure of the decision '
                     '(payload figures: {"says", "value", "is": an expression over the piece\'s params}).'),
    Rule(name="a-pieces-figures-are-those-of-its-model", kind="piece", expr="solve('furniture/figures_off', self) == 0",
         description="The model does not give a number the ledger states: change the model, or ask the person "
                     "and change the decision."),
    Rule(name="a-pieces-parts-are-fixed-or-guided", kind="piece", expr="solve('furniture/loose_parts', self) == 0",
         description="Say what holds every part: a joint that joins it to another part, or a motion that moves "
                     "it. A motion holds what it moves as a "
                     "whole: when it moves several parts together (an assembly), join each of them to another of "
                     "them."),
    Rule(name="a-pieces-joints-join-what-is-modelled", kind="piece", expr="solve('furniture/joints_in_words', self) == 0",
         description="A joint joins two parts of the model. What the piece is fixed to (a wall, a lintel, the top "
                     "of the chest it stands on) is a part that is already there: add it (kind part, payload "
                     "existing: what it is; its shape and place as measured), link the joint joins to it, and "
                     "take the words out of the joint's payload to. Ask the person where it is and how thick "
                     "when they have not said."),
    Rule(name="a-pieces-parts-fill-their-own-space", kind="piece", expr="solve('furniture/parts_overlapping', self) == 0",
         description="Two parts fill the same space: move one, or model each as what it is. A profile states its "
                     "section (payload section), so what sits in its hollow is not in its material; a notch is a "
                     "cut (payload cuts)."),
    Rule(name="a-pieces-front-is-clear-of-what-is-there", kind="piece",
         expr="solve('furniture/parts_behind_what_is_there', self) == 0",
         description="Something already there (a wall) stands in front of the piece's parts, so every drawing, seen "
                     "from the front, shows it and not them: y runs from the front (smallest y) to the back, and a "
                     "wall the piece is fixed against has a larger y than the parts against it. Place it behind "
                     "them, or turn the model round so that its front faces the room."),
    Rule(name="a-pieces-motions-are-stated", kind="piece", expr="solve('furniture/motions_unstated', self) == 0",
         description="State each motion whole: type slide or turn, its axis, its travel [from, to], for a turn "
                     "its pivot, what moves and what it is guided by."),
    Rule(name="a-pieces-turning-parts-are-carried", kind="piece", expr="solve('furniture/unheld_turns', self) == 0",
         description="A turning part turns about a line on itself and on what carries it: put its pivot where its "
                     "hinge is, and name the part the hinge is fixed to (guided_by)."),
    Rule(name="a-pieces-turning-parts-have-room", kind="piece", expr="solve('furniture/turn_crossings', self) == 0",
         description="A turning part crosses another part through its travel: move the pivot or the part, or turn "
                     "it the other way, so it swings clear."),
    Rule(name="a-pieces-sliding-parts-are-held", kind="piece", expr="solve('furniture/unheld_slides', self) == 0",
         description="A sliding part needs a wall on both sides, of the parts its motion says guide it: place a "
                     "guide there, or name the part that is."),
    Rule(name="a-pieces-sliding-parts-have-room", kind="piece", expr="solve('furniture/slide_crossings', self) == 0",
         description="A sliding part crosses another part along its travel: move one of them, so it runs clear."),
    Rule(name="a-pieces-steps-bring-in-every-part", kind="piece", expr="solve('furniture/steps_unplaced', self) == 0",
         description="Bring every part in by an assembly step (payload steps, a step's add: the part's id, or "
                     "the id of an assembly that comes in whole)."),
    Rule(name="a-pieces-steps-make-every-cut", kind="piece",
         expr="solve('furniture/found', where(p, nodes('part', self), len(payload(p, 'cuts', '')) > 0 "
              "and payload(p, 'existing', '') == '' "
              "and not some(s, payload(self, 'steps'), some(c, field(s, 'cuts'), parent(p) + '/' + c == p)))) == 0",
         description="List every part that has cuts (payload cuts) in the cuts of the assembly step that makes "
                     "them (a step's cuts: the part's id): that step's picture draws the cuts, and the cutting "
                     "sheet sends the reader to it. A cut made before the part goes in is a preparation step "
                     "(prepare: true) that lists the part in add and in cuts."),
    Rule(name="a-pieces-steps-close-every-joint", kind="piece", expr="solve('furniture/joints_misclosed', self) == 0",
         description="Close every joint in an assembly step (a step's joints), no sooner than the step that "
                     "brings in the last part it joins."),
    Rule(name="a-pieces-parts-reach-their-place", kind="piece", expr="solve('furniture/arrivals_blocked', self) == 0",
         description="A part a step brings in crosses a part already there on its way, or the screws of a "
                     "joint it closes are driven through one: say the side it really comes in from (the step's "
                     "direction: up, down, left, right, front, back, the side it comes from), or bring it in, or "
                     "close the joint, before the part in its way. What is put together away from the "
                     "piece (a door, a drawer) is a step that says so (payload builds: the assembly's id), and the "
                     "step that brings it in names the assembly whole (add and direction: its id). A part that "
                     "cannot come in from any side once the others are there does not fit: change the design."),
    Rule(name="a-pieces-parts-say-what-they-are-cut-from", kind="piece",
         expr="solve('furniture/parts_unsourced', self) == 0",
         description="Link every part uses to the material it is cut from: ask the person what they buy."),
    Rule(name="a-pieces-parts-say-how-they-are-cut", kind="piece", expr="solve('furniture/parts_unsawn', self) == 0",
         description="Link every part sawn_with to the saw, or the shop's cutting service, that cuts it out: ask "
                     "the person what they cut with, or which shop cuts for them. A part bought cut to its size says "
                     "who sells it so instead (payload bought_to_size)."),
    Rule(name="a-pieces-joints-say-what-fastens-them", kind="piece",
         expr="solve('furniture/found', where(j, nodes('joint', self), len(linked(j, 'uses')) + dangling(j, 'uses') == 0 "
              "or ((dangling(j, 'uses') > 0 or some(u, linked(j, 'uses'), payload(u, 'counted', 'pieces') == 'pieces')) "
              "and not some(c, where(c, nodes('joint', self), c == j and states(c, 'count')), "
              "param(c, 'count') >= 1)))) == 0",
         description="Link every joint uses to what fastens it (a connector, screws, a plug, a glue: a node of "
                     "the knowledge, or of the person's own package) and, when one of them is counted in pieces "
                     "(its payload counted: pieces, or none stated), state how many it takes (param count). A "
                     "glue or a mastic that bonds the faces in contact is not counted (counted: none): a joint "
                     "it alone fastens states no count."),
    Rule(name="a-pieces-pages-carry-no-sentence", kind="piece", expr="solve('furniture/pages_worded', self) == 0",
         description="Draw what each text on the instructions' pages says, and take the text off: a count, a "
                     "size, a part's letter, the piece's name, the headings, and the names of the tools and the "
                     "hardware stay, and so does the sentence of a step that brings in, cuts and closes nothing "
                     "(finishing, a check), which no picture says yet (IKEA: pictures, because the instructions "
                     "are read in every language)."),
    Rule(name="a-pieces-steps-attach-one-kind-of-part", kind="piece",
         expr="solve('furniture/steps_mixing_kinds', self) == 0",
         description="Give each kind of part its own step: parts that carry the same letter come in together, "
                     "another kind in the next step (Agrawala 2003, step-by-step instructions)."),
    Rule(name="a-pieces-new-parts-are-drawn-apart-with-a-line", kind="piece",
         expr="solve('furniture/parts_without_a_line', self) == 0",
         description="Say which way each part comes in (a step's direction), so it is drawn apart from where "
                     "it goes with a line leading there (Agrawala 2003, action diagrams)."),
    Rule(name="a-pieces-fastenings-are-shown", kind="piece", expr="solve('furniture/fastenings_not_shown', self) == 0",
         description="State where the connectors of each joint a step closes sit (the joint's positions, or a "
                     "connector that gives them), so the step's picture draws what fastens it (Agrawala 2003, "
                     "action diagrams: the attachment operations depicted)."),
    Rule(name="a-pieces-new-parts-are-visible", kind="piece",
         expr="solve('furniture/parts_hidden', self, param('sources/agrawala-2003/visibility-scores', 'current_parts')) == 0",
         description="A part a step brings in is hidden behind another: bring it in in a step of its own, or "
                     "from the side it shows from (Agrawala 2003, visibility)."),
    Rule(name="a-pieces-steps-keep-their-context", kind="piece",
         expr="solve('furniture/steps_without_context', self, param('sources/agrawala-2003/visibility-scores', 'previous_parts')) == 0",
         description="The parts a step brings in cover those already there: bring fewer in at once, so what "
                     "they attach to still shows (Agrawala 2003, visibility)."),
    Rule(name="a-saw-states-its-depth", kind="tool",
         expr="len(payload(self, 'saw_kind', '')) == 0 or states(self, 'max_cut_depth')",
         description="State the thickest board the saw cuts (max_cut_depth), from its maker's document."),
]

# what each rule says to people when it does not hold, per language (standards_words.RED): every rule says it
RULES = [r.model_copy(update={"messages": words.messages(r.name)}) for r in RULES]

# What a standard is made of, the kinds criterion and level and the two rules that keep them well formed,
# is certification@, which the public registry holds: this package requires it by its pin and defines
# neither kind. A reader judges a tree with both: VOCABULARY and RULES are certification@'s then ours.
CERTIFICATION = PackageRef(name="certification", version="0.1.0",
                           sha256="db7a6e57beb60d8bdf24afef04a1be05c9fc8cb8293c06391d7ecc1a30d6f7b6")
_CERTIFICATION = require(CERTIFICATION)


def library() -> Library:
    """The packages this one requires, as a library the publish gate resolves them from: quern's cache,
    which require filled."""
    return Library(cache_dir())


OWN_VOCABULARY, OWN_RULES = VOCABULARY, RULES
VOCABULARY = list(_CERTIFICATION.vocabulary) + OWN_VOCABULARY
RULES = list(_CERTIFICATION.rules) + OWN_RULES

register()


def _examples() -> list[Node]:
    return (_world() + piece.piece_world(piece=piece.example_piece(notch="listed")) + drawn.example_knowledge()
            + [drawn.example_pages()])


def _piece_case(pages: dict | None = None, **kw) -> list[Node]:
    """The example piece in its world, with its instructions as drawn (`pages`: example_pages' knobs)."""
    return _world() + piece.piece_world(**kw) + drawn.example_knowledge() + [drawn.example_pages(**(pages or {}))]


_BAD_STANDARD = Node(id=STANDARDS, kind="", children=[
    Node(id="measures-beauty", kind="criterion",
         payload={"applies_to": "tool", "measures": "beauty", "rules": ["a-tool-names-its-maker"]})])

def _counter_examples() -> list[CounterExample]:
    return [
        CounterExample(rule="a-criterion-measures-one-of-the-four-qualities", nodes=_world(standards=_BAD_STANDARD),
                       because="a criterion that measures a word these standards do not measure by"),
        CounterExample(rule="a-constraint-is-verified-by-a-rule-that-judges-the-piece",
                       nodes=_world(constraint=example_constraint(judged=0)),
                       because="a constraint naming a rule that judged nothing in the piece"),
        CounterExample(rule="a-constraint-is-verified-by-a-rule-that-judges-the-piece",
                       nodes=_world(constraint=example_constraint(verified_by=())),
                       because="a constraint that names no rule"),
        CounterExample(rule="a-pieces-constraints-are-met",
                       nodes=_piece_case() + [Node(id="unmet", kind="", children=[example_constraint(broken=1)])],
                       because="a piece whose notes state a constraint that a rule finds it does not meet"),
        CounterExample(rule="a-disciplines-formulas-each-give-back-a-stated-value",
                       nodes=_world(discipline=example_discipline(
                           formulas=[{"name": "example/fit", "is": "solver", "reproduces": 0, "proven": 1}])),
                       because="a solver held to nothing but its author's own cases"),
        CounterExample(rule="a-disciplines-formulas-are-each-proven",
                       nodes=_world(discipline=example_discipline(
                           formulas=[{"name": "example/fit", "is": "solver", "reproduces": 1, "proven": 0}])),
                       because="a solver nobody gave a proof of"),
        CounterExample(rule="a-constraint-is-met", nodes=_world(constraint=example_constraint(broken=1)),
                       because="a constraint whose rule does not hold on the piece"),
        CounterExample(rule="a-discipline-is-proven", nodes=_world(discipline=example_discipline(rules=())),
                       because="a discipline with figures and no rule"),
        CounterExample(rule="a-discipline-rests-on-clauses", nodes=_world(discipline=example_discipline(per=False)),
                       because="a discipline taken from no publication anyone named"),
        CounterExample(rule="a-disciplines-rules-carry-no-figure",
                       nodes=_world(discipline=example_discipline(numbers=(0, 125))),
                       because="a rule that compares with 125 written in its expression"),
        CounterExample(rule="a-disciplines-figures-each-rest-on-an-observation",
                       nodes=_world(documents=[_document("manual", grounded=False), _document("page", grounded=False)]),
                       because="a figure the server found stated in neither source"),
        CounterExample(rule="a-disciplines-figures-each-rest-on-two-observations",
                       nodes=_world(example_tool(), discipline=example_discipline(documents=("manual",))),
                       because="a figure read from one publication"),
        CounterExample(rule="a-disciplines-figures-agree-with-what-they-are-read-from",
                       nodes=_world(documents=[_document("manual"), _document("page", 150.0)]),
                       because="one publication prints 125 and the other 150"),
        CounterExample(rule="a-discipline-says-itself-in-every-language",
                       nodes=_world(discipline=example_discipline(unsaid=("fr",))),
                       because="a rule that says what is wrong in English only"),
        CounterExample(rule="a-tool-names-its-maker", nodes=_world(example_tool(maker="")),
                       because="a tool whose maker nobody named"),
        CounterExample(rule="a-tool-rests-on-clauses", nodes=_world(example_tool(per=False)),
                       because="a tool linked to no clause"),
        CounterExample(rule="a-tool-says-itself-in-every-language", nodes=_world(example_tool(say={"en": _SAY["en"]})),
                       because="a tool said in English only"),
        CounterExample(rule="a-tool-has-a-model-that-draws", nodes=_world(example_tool(model={})),
                       because="a tool with figures, sources and a method, and no model: a name with no drawing"),
        CounterExample(rule="a-tools-model-shows-its-figures", nodes=_world(example_tool(pad=150.0),
                       documents=[_document("manual", 150.0), _document("page", 150.0)]),
                       because="the pad drawn is 125 where both documents print 150"),
        CounterExample(rule="a-tools-figures-are-in-order", nodes=_world(example_tool(speed_min=20000)),
                       because="a slowest speed above the fastest"),
        CounterExample(rule="a-tools-figures-each-rest-on-an-observation",
                       nodes=_world(documents=[_document("manual", grounded=False), _document("page", grounded=False)]),
                       because="a pad diameter nobody found printed in either document"),
        CounterExample(rule="a-tools-figures-each-rest-on-two-observations", nodes=_world(example_tool(documents=("manual",))),
                       because="every figure read from one manual: one reading each"),
        CounterExample(rule="a-tools-figures-agree-with-what-they-are-read-from",
                       nodes=_world(documents=[_document("manual"), _document("page", 150.0)]),
                       because="the manual prints 125 and the product page 150"),
        CounterExample(rule="a-saw-states-its-cut", nodes=_world(example_tool(saw=True, drop=("kerf",))),
                       because="a saw whose cut nobody stated"),
        CounterExample(rule="a-saw-states-its-depth", nodes=_world(example_tool(saw=True, drop=("max_cut_depth",))),
                       because="a saw whose depth nobody stated"),
        CounterExample(rule="a-pieces-steps-bring-in-every-part", nodes=_piece_case(piece=piece.example_piece(steps=piece.STEPS[:1])),
                       because="instructions that stop once the rail is up, the doors never hung"),
        CounterExample(rule="a-pieces-steps-make-every-cut", nodes=_piece_case(piece=piece.example_piece(notch="unlisted")),
                       because="an angle with a notch at its end that no step says to cut"),
        CounterExample(rule="a-pieces-steps-close-every-joint",
                       nodes=_piece_case(piece=piece.example_piece(steps=[{"add": ["angle", "channel", "back-panel", "front-panel"]}])),
                       because="one step that shows every part arriving and nothing fixing the rail"),
        CounterExample(rule="a-pieces-pages-carry-no-sentence",
                       nodes=_piece_case(pages={"sentence": "Glue the channel to the angle."}),
                       because="a step that says in a sentence what its picture should show"),
        CounterExample(rule="a-pieces-steps-attach-one-kind-of-part", nodes=_piece_case(pages={"rail_kinds": ("R", "S")}),
                       because="an angle and a channel of two kinds brought in by one step"),
        CounterExample(rule="a-pieces-new-parts-are-drawn-apart-with-a-line",
                       nodes=_piece_case(pages={"doors_guided": ("front-panel",)}),
                       because="a door drawn in its rail, with nothing showing that it goes in or how"),
        CounterExample(rule="a-pieces-fastenings-are-shown", nodes=_piece_case(pages={"fastened": ()}),
                       because="a rail shown arriving, and nothing of the screws and glue that hold it"),
        CounterExample(rule="a-pieces-new-parts-are-visible", nodes=_piece_case(pages={"door_shows": 0.2}),
                       because="a back door four fifths hidden behind the front one"),
        CounterExample(rule="a-pieces-steps-keep-their-context", nodes=_piece_case(pages={"context": 0.02}),
                       because="doors drawn over the whole rail they go in"),
        CounterExample(rule="a-pieces-parts-say-what-they-are-cut-from",
                       nodes=_piece_case(piece=piece.example_piece(unsaid=("uses",))),
                       because="a channel nobody said what to cut from"),
        CounterExample(rule="a-pieces-parts-say-how-they-are-cut",
                       nodes=_piece_case(piece=piece.example_piece(unsaid=("sawn_with",))),
                       because="a channel nobody said what to cut with"),
        CounterExample(rule="a-pieces-joints-say-what-fastens-them",
                       nodes=_piece_case(piece=piece.example_piece(fastened=False)),
                       because="a rail fixed to a lintel by nothing anyone named or counted"),
        CounterExample(rule="a-pieces-turning-parts-are-carried",
                       nodes=_piece_case(piece=piece.example_piece(flap={"pivot": [-108, 1200]})),
                       because="a flap said to turn about a line in mid-air, where no hinge can be"),
        CounterExample(rule="a-pieces-turning-parts-have-room",
                       nodes=_piece_case(piece=piece.example_piece(flap={"travel": [0, 90]})),
                       because="a flap that opens inwards, through the rail and the door behind it"),
        CounterExample(rule="a-pieces-purpose-is-answered", nodes=_piece_case(ledger=piece.example_ledger(answers=False)),
                       because="doors said to slide in one rail, and no decision on how"),
        CounterExample(rule="a-pieces-decisions-name-what-realises-them",
                       nodes=_piece_case(ledger=piece.example_ledger(realised=False)),
                       because="a decision about the rail that names no part, joint or motion"),
        CounterExample(rule="a-pieces-stated-numbers-are-checked", nodes=_piece_case(ledger=piece.example_ledger(figure=None)),
                       because="an overlap of 50 mm stated in words, that nothing compares with the model"),
        CounterExample(rule="a-pieces-figures-are-those-of-its-model", nodes=_piece_case(piece=piece.example_piece(overlap=47.0)),
                       because="the ledger says the doors overlap by 50 mm, and the model gives 47"),
        CounterExample(rule="a-pieces-parts-are-fixed-or-guided", nodes=_piece_case(piece=piece.example_piece(joints=False)),
                       because="an angle and a channel that nothing fixes"),
        CounterExample(rule="a-pieces-parts-are-fixed-or-guided",
                       nodes=_piece_case(piece=piece.example_piece(bar="channel", bar_joined=False)),
                       because="a sliding door made of a panel and a bar along its foot, which nothing joins to "
                               "each other"),
        CounterExample(rule="a-pieces-joints-join-what-is-modelled", nodes=_piece_case(piece=piece.example_piece(lintel=False)),
                       because="a rail said in words to be screwed under a lintel that the model does not hold, "
                               "so that nothing can be in its way"),
        CounterExample(rule="a-pieces-parts-fill-their-own-space", nodes=_piece_case(piece=piece.example_piece(bar="solid")),
                       because="a bar along a door's foot modelled as a full box, in the place of the panel's edge "
                               "it holds"),
        CounterExample(rule="a-pieces-front-is-clear-of-what-is-there",
                       nodes=_piece_case(piece=piece.example_piece(wall=-100.0)),
                       because="the wall behind a rail modelled at a smaller y than the rail: in front of it, so "
                               "that every drawing shows the wall and not the rail"),
        CounterExample(rule="a-pieces-parts-reach-their-place", nodes=_piece_case(piece=piece.example_piece(doors_from="up")),
                       because="doors said to come down into a rail that is already screwed up, through it"),
        CounterExample(rule="a-pieces-motions-are-stated", nodes=_piece_case(piece=piece.example_piece(travel=[600])),
                       because="a slide whose travel is one number"),
        CounterExample(rule="a-pieces-sliding-parts-are-held",
                       nodes=_piece_case(piece=piece.example_piece(back_guides=("channel",))),
                       because="a back door with the channel in front of it and nothing behind"),
        CounterExample(rule="a-pieces-sliding-parts-have-room", nodes=_piece_case(piece=piece.example_piece(channel_at=7.0)),
                       because="the channel glued in the angle, where the back door was to run between the channel "
                               "and the angle's leg: no room is left for it"),
    ]


VERSION = "0.21.1"


SOLVERS = [SolverDef(name=name, native=True, reads=[""], description=(fn.__doc__ or "").strip().split("\n\n")[0])
           for name, fn in NATIVES.items()]


def make_package() -> Package:
    """The package, made anew with examples of its own that the module does not keep (PACKAGE keeps
    the one made first): a reader that wants only its digest lets all of it go."""
    return Package(
        name="furniture-standards",
        version=VERSION,
        description=(
            "What a tool's entry is held to for each use it may be put to, as criteria and levels a certificate "
            "is run from (quern.certify). Criteria: the tool is identified, drawn, its drawing true to its "
            "figures, said in every language, a saw's cut and depth stated, its figures consistent, each found "
            "printed in a document, each resting on two observations that agree. Levels: shown in a person's "
            "tools, cuts the parts of a piece, drawn at work in assembly instructions, taken into the shared "
            "packages. And what a piece's design is held to: every sentence of its purpose answered by a decision "
            "of its ledger that names what realises it, the numbers the ledger states given by the model, every part "
            "fixed by a joint or moved by a motion (kind motion: a slide's or a turn's axis and travel, a turn's pivot, "
            "what moves and what guides or carries it; a motion holds what it moves as a whole, and the parts it "
            "moves together are joined to each other), every joint joining parts of the model, what the piece is "
            "fixed to being a part already there (payload existing), no two parts filling the same space, what slides held on both "
            "sides, what turns carried where it turns, each with room along its travel; levels: its design says what the "
            "person asked for, it holds together and what moves in it works, its assembly instructions are shown (the "
            "steps bring in every part, make every part's cuts and close every joint once its parts are in, every "
            "part reaches its place from "
            "the side its step says without crossing what is there, and the pages as drawn carry no "
            "sentence, attach one kind of part a step with a line to where it goes and what fastens it, and show "
            "the parts brought in and enough of those already there: Agrawala et al. 2003 and IKEA, as clauses of "
            "the knowledge; each kind of part a step brings in carries its letter, and nothing is drawn or set "
            "beyond the edge of a page). And what a discipline a person's own package adds is held to (kind "
            "discipline): each rule proven on an example and a counter-example, the clauses it is taken from "
            "named, its rules reading their figures and carrying none, each figure stated by a source the server "
            "fetched, by two that agree, each formula giving back a value such a source states, each formula "
            "proven, each rule said in every language; levels: its rules judge the person's pieces, its figures "
            "are stated by sources the server fetched, its formulas give back values such sources state, its "
            "formulas are proven, it is taken into the shared packages. And a constraint of a piece's ledger: "
            "verified by a rule that judges the piece, and met; a piece whose design does not meet a constraint "
            "of its notes reaches none of its levels. The rules grade and refuse nothing."),
        publisher="xag/furniture-design",
        requires=[CERTIFICATION],
        vocabulary=OWN_VOCABULARY,
        rules=OWN_RULES,
        solvers=SOLVERS,
        examples=_examples(),
        counter_examples=_counter_examples(),
    )


_MAKERS = {"EXAMPLES": _examples, "COUNTER_EXAMPLES": _counter_examples, "PACKAGE": make_package}


def _made(name: str):
    value = globals().get(name)
    if value is None:
        value = globals()[name] = _MAKERS[name]()
    return value


def __getattr__(name: str):
    """PACKAGE, EXAMPLES and COUNTER_EXAMPLES are made the first time one is asked for: a reader
    that judges a tree needs only VOCABULARY, RULES, NATIVES and VERSION."""
    if name in _MAKERS:
        return _made(name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
