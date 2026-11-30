"""furniture-standards@ (furniture_design/standards.py): a tool is certified by running the package's
criteria and levels on it (quern.certify), and the package passes quern's publish gate."""

from quern import Quern
from quern.certify import certificate
from quern.library import validate_package

from furniture_design import standards
from furniture_design.standards import PACKAGE, _document, _world, example_tool

TOOL = "tools/example-sander"


def cert(*args, **kw) -> dict:
    t = Quern(vocabulary=standards.VOCABULARY, rules=standards.RULES, solvers=standards.SOLVERS)
    t.root.children = _world(*args, **kw)
    return certificate(t, TOOL)


def reached(c: dict) -> list[str]:
    return [p.rpartition("/")[2] for p in c["reached"]]


def test_the_package_passes_the_publish_gate(tmp_path):
    log = validate_package(PACKAGE, tmp_path, standards.library())
    assert any("a-tools-figures-each-rest-on-an-observation" in line for line in log)


def test_a_tool_read_from_two_documents_with_a_true_model_reaches_every_level():
    assert reached(cert()) == ["tool-listed", "tool-cuts-parts", "tool-in-instructions", "tool-shared"]


def test_a_tool_read_from_one_document_reaches_every_level():
    """One document that prints each figure is enough for every use, the shared packages included: a maker prints
    a figure in one place, and a copy of that page is not a second observation (the owner's report of 2026-11-30:
    "Requiring two sources for every tool figure is excessive", "One maker document the server can read should be
    enough"). Documents that disagree are still named (the next tests), and a source with no authority enters the
    knowledge only verified (furniture-design's a-clause-with-no-authority-is-verified)."""
    c = cert(example_tool(documents=("manual",)))
    assert reached(c) == ["tool-listed", "tool-cuts-parts", "tool-in-instructions", "tool-shared"]
    assert all(k["held"] for k in c["criteria"])
    assert not any("closed" in k["criterion"] for k in c["criteria"])


def test_a_tool_without_a_model_is_not_drawn_and_still_cuts_parts():
    c = cert(example_tool(model={}))
    assert reached(c) == ["tool-cuts-parts"]
    [listed] = [lv for lv in c["levels"] if lv["level"] == "standards/tool-listed"]
    assert listed["blocked_by"] == ["standards/tool-is-drawn"]


def test_figures_nobody_found_printed_reach_no_level_that_reads_them():
    c = cert(documents=[_document("manual", grounded=False), _document("page", grounded=False)])
    assert reached(c) == ["tool-listed", "tool-in-instructions"]


def test_a_document_that_prints_another_value_is_named():
    c = cert(documents=[_document("manual"), _document("page", 150.0)])
    whys = [w for k in c["criteria"] for r in k["reds"] for w in r["why"]]
    assert "pad_diameter: 125 here, 150 at sources/page/data/pad_diameter" in whys


def test_the_levels_are_data_a_tree_may_replace():
    """A stricter standard, the same runner: the list level now asks for figures found printed too."""
    [branch] = standards.knowledge()
    for node in branch.children:
        if node.id == "tool-listed":
            node.links["requires"].append("standards/tool-figures-are-observed")
    unseen = [_document("manual", grounded=False), _document("page", grounded=False)]
    assert "tool-listed" in reached(cert(documents=unseen))
    assert "tool-listed" not in reached(cert(documents=unseen, standards=branch))


# --- a piece's design -------------------------------------------------------------------------

from furniture_design import standards_piece as sp  # noqa: E402

PIECE = "pieces/doors"


def piece_cert(pages: dict | None = None, **kw) -> dict:
    from furniture_design.standards_pages import example_knowledge, example_pages

    t = Quern(vocabulary=standards.VOCABULARY, rules=standards.RULES, solvers=standards.SOLVERS)
    t.root.children = _world() + sp.piece_world(**kw) + example_knowledge() + [example_pages(**(pages or {}))]
    return certificate(t, PIECE)


def whys(c: dict) -> str:
    return " | ".join(w for k in c["criteria"] for r in k["reds"] for w in r["why"])


def test_two_doors_in_one_rail_as_designed_reach_both_levels():
    assert reached(piece_cert()) == ["piece-settled", "piece-works", "piece-buildable", "piece-instructions"]


def test_a_channel_glued_in_the_angle_leaves_the_back_door_no_room():
    """The owner: the channel a panel slides in is glued in the angle, so that there is no room for the other
    panel to slide between the channel and the angle. The design still says what was asked; it does not work."""
    c = piece_cert(piece=sp.example_piece(channel_at=7.0))
    assert reached(c) == ["piece-settled"]
    assert "pieces/doors/back-slides: along its travel it crosses pieces/doors/channel" in whys(c)


def test_a_piece_whose_ledger_says_only_its_purpose_is_not_settled():
    """Doors modelled with no decision on how they slide: every sentence of the purpose is unanswered."""
    bare = sp.example_ledger()
    bare.children[0].children = bare.children[0].children[:1]
    c = piece_cert(ledger=bare)
    assert reached(c) == [] and "no decision answers: “Two doors slide in one rail, one behind the other.”" in whys(c)


def test_a_case_of_the_notes_says_where_it_is_in_them():
    """Each case of a rule that reads the notes names its place in them, as data: the sentence of the purpose
    (purpose), the decision (its id), and a quantity with the words it is stated in (figure)."""
    bare = sp.example_ledger()
    bare.children[0].children = bare.children[0].children[:1]
    cases = [k for c in piece_cert(ledger=bare)["criteria"] for r in c["reds"] for k in r.get("cases") or []]
    assert {"says": "no decision answers: “Two doors slide in one rail, one behind the other.”",
            "purpose": "Two doors slide in one rail, one behind the other."} in cases
    stated = sp.example_ledger(realised=False, figure=None)
    cases = [k for c in piece_cert(ledger=stated)["criteria"] for r in c["reds"] for k in r.get("cases") or []]
    assert any(k.get("decision") and "realises it" in k["says"] for k in cases)
    assert any(k.get("decision") and k.get("figure") and k["figure"] in k["says"] for k in cases)


def test_a_number_the_ledger_states_is_compared_with_the_model():
    c = piece_cert(piece=sp.example_piece(overlap=47.0))
    assert reached(c) == [] and "“overlap by 50 mm” is 50 in the ledger and 47 in the model (2 * 600 - width)" in whys(c)


def test_parts_nothing_holds_and_doors_nothing_moves_are_named():
    c = piece_cert(piece=sp.example_piece(joints=False, motions=False))
    assert "pieces/doors/angle: no joint joins it, and no motion moves it" in whys(c)
    assert "pieces/doors/front-door/front-panel: no joint joins it, and no motion moves it" in whys(c)


def test_instructions_are_not_at_the_level_until_the_steps_build_the_piece():
    """The design works, and its steps say nothing of what fixes the rail: the piece holds together and its
    assembly instructions are not to be shown."""
    c = piece_cert(piece=sp.example_piece(steps=[{"add": ["angle", "channel", "back-panel", "front-panel"]}]))
    assert reached(c) == ["piece-settled", "piece-works", "piece-buildable"]
    assert "angle-to-lintel: no assembly step closes it" in whys(c)


def test_a_parts_cuts_are_made_in_the_step_that_lists_them():
    """An angle notched at its end: listed in the first step's cuts, the piece reaches every level; listed in
    no step's, its instructions are not shown, and the rule says so in English and French, and asks nothing of
    the person, since which step makes a cut is the designer's to write."""
    assert reached(piece_cert(piece=sp.example_piece(notch="listed"))) == [
        "piece-settled", "piece-works", "piece-buildable", "piece-instructions"]
    c = piece_cert(piece=sp.example_piece(notch="unlisted"))
    assert reached(c) == ["piece-settled", "piece-works", "piece-buildable"]
    [steps] = [k for k in c["criteria"] if k["criterion"] == "standards/piece-steps-build-it"]
    [red] = steps["reds"]
    assert red["rule"].endswith("a-pieces-steps-make-every-cut")
    assert red["messages"]["fr"]["red"] == "Une pièce a des découpes qu'aucune étape de montage ne fait."
    assert all("ask" not in m for m in red["messages"].values())


def test_the_red_names_each_part_whose_cuts_no_step_makes():
    """Two parts with cuts, the angle and the channel, and one step that lists the angle in its cuts: the red
    has one case, the channel, as a part (part: its path), so a reader shows it where it is."""
    doors = sp.example_piece(notch="listed")
    [channel] = [p for p in doors.children if p.id == "channel"]
    channel.payload["cuts"] = [{"at": [0, 0, 11], "size": [10, 12, 1]}]
    [steps] = [k for k in piece_cert(piece=doors)["criteria"] if k["criterion"] == "standards/piece-steps-build-it"]
    [red] = steps["reds"]
    assert red["rule"].endswith("a-pieces-steps-make-every-cut")
    assert red["cases"] == [{"says": "pieces/doors/channel", "part": "pieces/doors/channel"}]
    assert red["why"] == ["pieces/doors/channel"]


def test_a_piece_with_cuts_and_no_steps_is_told_to_list_them():
    """A piece that says no steps at all, or steps given as bare sentences, does not hold the rule, and the rule
    still judges it rather than failing to run."""
    from quern import run_rules

    for steps in (None, ["Cut the notch.", {"add": ["angle"]}]):
        piece = sp.example_piece(notch="unlisted")
        if steps is None:
            piece.payload.pop("steps")
        else:
            piece.payload["steps"] = steps
        t = Quern(vocabulary=standards.VOCABULARY, rules=standards.RULES, solvers=standards.SOLVERS)
        t.root.children = _world() + sp.piece_world(piece=piece)
        [verdict] = [r.verdict for r in run_rules(t) if r.rule == "a-pieces-steps-make-every-cut"]
        assert verdict == "broken"


def test_a_design_that_does_not_work_has_no_instructions_to_show():
    assert "piece-instructions" not in reached(piece_cert(piece=sp.example_piece(channel_at=7.0)))


def test_the_piece_ledgers_package_passes_the_publish_gate(tmp_path):
    """The purpose of a piece and its two rules are a package (they were written in the app that reads
    ledgers): its rules hold on a purpose and the one that replaced it, and each is refuted."""
    from furniture_design.piece_ledger import PACKAGE as LEDGER

    log = validate_package(LEDGER, tmp_path)
    assert any("2 rule(s) exercised" in line and "all pass" in line for line in log), log
    assert any("2 rule(s) refuted" in line for line in log), log
    assert any("in en, fr" in line for line in log), log


def test_instructions_are_judged_on_the_pages_as_drawn():
    """The owner: "il faut certifier la notice". A design that works, whose steps build it, is not at the
    level while a page says in a sentence what it should draw, or a step shows a rail arriving and nothing
    that fixes it; instructions that were not drawn are not at the level either, and say so."""
    c = piece_cert(pages={"sentence": "Glue the channel to the angle.", "fastened": ()})
    assert reached(c) == ["piece-settled", "piece-works", "piece-buildable"]
    assert 'page 3: "Glue the channel to the angle."' in whys(c)
    assert "step 1 closes angle-to-lintel and draws nothing of what fastens it" in whys(c)
    undrawn = piece_cert(pages={"drawn": False})
    assert reached(undrawn) == ["piece-settled", "piece-works", "piece-buildable"] and "were not drawn in this build" in whys(undrawn)


def test_how_much_of_a_part_must_show_is_read_from_the_paper():
    """The share of a part that must show is the clause's, not the code's: half shown passes at the paper's
    50 %, and a tree whose clause asks for more refuses the same pages."""
    from quern.tree import get_node

    assert "piece-instructions" in reached(piece_cert(pages={"door_shows": 0.5}))
    assert "piece-instructions" not in reached(piece_cert(pages={"door_shows": 0.49}))
    t = Quern(vocabulary=standards.VOCABULARY, rules=standards.RULES, solvers=standards.SOLVERS)
    from furniture_design.standards_pages import example_pages
    t.root.children = _world() + sp.piece_world() + [example_pages(door_shows=0.5)]
    get_node(t, "sources/agrawala-2003/visibility-scores").params["current_parts"].value = 0.75
    assert "piece-instructions" not in reached(certificate(t, PIECE))


def test_the_pages_drawn_are_the_pages_judged(tmp_path):
    """What the drawing notes is what the standard reads: the bench's instructions, drawn, say in words
    what each step does, and the record of its pages names those sentences."""
    import json

    from furniture_design.drawings import documents
    from furniture_design.package import EXAMPLES as WORLD, PACKAGE as DESIGN
    from furniture_design.standards_pages import _worded
    from quern.tree import Node

    t = Quern(vocabulary=DESIGN.vocabulary, rules=DESIGN.rules, solvers=DESIGN.solvers)
    t.root.children = WORLD
    out = documents(t, "pieces/bench", tmp_path)
    t.root.children = t.root.children + [Node.model_validate(json.loads(out["pages"].read_text(encoding="utf-8")))]
    cases = _worded(t, "pieces/bench")
    lines = [c["says"] for c in cases]
    assert any("Push the back onto the left side." in line for line in lines), lines
    # each case says where it is: the sentence of step 1, on its page of the instructions
    assert {"document": "instructions", "step": 1, "sentence": "Push the back onto the left side."}.items() \
        <= next(c for c in cases if c["sentence"] == "Push the back onto the left side.").items(), cases
    assert not any('"bench"' in line or "450 × 300" in line for line in lines), lines


def test_a_hinged_part_is_carried_where_it_turns_and_swings_clear():
    """A flap hinged on the rail's top front edge lifts outwards and the design still works; said to open
    inwards, it goes through the rail and the door behind it, and the certificate names each."""
    assert "piece-works" in reached(piece_cert(piece=sp.example_piece(flap={})))
    inwards = piece_cert(piece=sp.example_piece(flap={"travel": [0, 90]}))
    assert "piece-works" not in reached(inwards)
    assert "it crosses pieces/doors/front-door/front-panel" in whys(inwards)
    adrift = piece_cert(piece=sp.example_piece(flap={"pivot": [-108, 1200]}))
    assert "piece-works" not in reached(adrift) and "from what carries it" in whys(adrift)


def test_a_piece_is_buildable_once_it_says_what_cuts_and_fastens_it():
    """A design that works is not yet one that can be made: a rail fixed by nothing anyone named, a
    channel nobody said what to cut from, keep it from the level, and from its instructions."""
    c = piece_cert(piece=sp.example_piece(fastened=False, made=False))
    assert reached(c) == ["piece-settled", "piece-works"]
    assert "pieces/doors/angle-to-lintel" in whys(c).split(" | ")   # the joint, a case of the rule's red
    assert "channel: it does not say what cuts it out (sawn_with)" in whys(c)


def test_a_rule_that_waits_on_the_person_says_the_question_in_every_language():
    """Whoever shows a certificate asks the person only what the person alone knows, in the standard's
    words: the rules on what cuts and fastens a piece say a question beside what is wrong, in each
    language they speak; a rule whoever edits the model can put right alone asks nothing."""
    by = {r.name: r.messages for r in standards.RULES}
    for name in ("a-pieces-parts-say-what-they-are-cut-from", "a-pieces-parts-say-how-they-are-cut",
                 "a-pieces-joints-say-what-fastens-them"):
        assert set(by[name]) == {"en", "fr"} and all(m["ask"].rstrip().endswith("?") for m in by[name].values())
    assert all("ask" not in m for m in by["a-pieces-pages-carry-no-sentence"].values())


def test_only_the_persons_saws_answer_what_they_cut_with():
    """The question on what cuts the parts is answered by a saw (sawn_with), so it offers the person's
    tools that state a saw kind, and not their sander, clamps or tape; nothing the person holds as a
    tool fastens a joint, so that question offers none of them."""
    by = {r.name: r.messages for r in standards.RULES}
    assert all(m["offers"] == "saw_kind" for m in by["a-pieces-parts-say-how-they-are-cut"].values())
    assert all("offers" not in m for m in by["a-pieces-joints-say-what-fastens-them"].values())
    assert all("offers" not in m for m in by["a-pieces-parts-say-what-they-are-cut-from"].values())


def test_a_part_that_names_its_board_is_not_asked_which_board():
    """A part that names the board it is cut from and not the saw is asked only what cuts it: the
    person is not asked again what the model already says."""
    c = piece_cert(piece=sp.example_piece(unsaid=("sawn_with",)))
    assert "channel: it does not say what cuts it out (sawn_with)" in whys(c)
    assert "(uses)" not in whys(c)
    asked = [m["ask"] for cr in c["criteria"] for red in cr["reds"] for m in (red["messages"] or {}).values()
             if "ask" in m]
    assert asked and not any("buy" in q or "achetez" in q for q in asked)


def test_with_no_pages_drawn_only_the_criteria_judged_on_the_pages_fail():
    """A design at the instructions' level, judged before its instructions are drawn, holds every criterion of
    the level but those standards.ON_THE_PAGES names, which are criteria of that level."""
    t = Quern(vocabulary=standards.VOCABULARY, rules=standards.RULES, solvers=standards.SOLVERS)
    t.root.children = _world() + sp.piece_world()
    c = certificate(t, PIECE)
    level = next(lv for lv in c["levels"] if lv["level"].endswith("piece-instructions"))
    failing = {k["criterion"].rpartition("/")[2] for k in c["criteria"] if not k["held"]}
    assert failing == set(standards.ON_THE_PAGES)
    assert {f"{standards.STANDARDS}/{x}" for x in standards.ON_THE_PAGES} <= set(level["requires"])


def test_a_piece_whose_steps_and_parts_contradict_each_other_is_refused_its_instructions():
    """The model is held to agree with itself: doors lowered through a rail already up, a bar modelled as a
    full box over the panel edge it holds, and a door whose panel and bar nothing joins each keep the piece
    from the level its instructions are shown at, and the certificate names the parts."""
    through = piece_cert(piece=sp.example_piece(doors_from="up"))
    assert "piece-instructions" not in reached(through)
    assert "front-panel, brought in from above, crosses pieces/doors/channel" in whys(through)
    solid = piece_cert(piece=sp.example_piece(bar="solid"))
    assert "piece-works" not in reached(solid)
    assert "front-panel and pieces/doors/front-door/front-bar fill the same space" in whys(solid)
    unjoined = piece_cert(piece=sp.example_piece(bar="channel", bar_joined=False))
    assert "piece-works" not in reached(unjoined)
    assert "it moves with pieces/doors/front-door, and no joint joins it to another part of it" in whys(unjoined)
    assert "piece-works" in reached(piece_cert(piece=sp.example_piece(bar="channel")))


def test_what_a_piece_is_fixed_to_is_a_part_already_there():
    """A lintel is a part that is already there: the rail is joined to it, nothing has to hold or bring in
    the lintel, and it is no part of what is made; a joint that only says it in words is refused, and a
    rail whose step says no direction is drawn coming through the lintel, and refused."""
    from furniture_design import natives

    t = Quern(vocabulary=standards.VOCABULARY, rules=standards.RULES, solvers=standards.SOLVERS)
    t.root.children = _world() + sp.piece_world()
    assert "lintel" not in [b.path.rpartition("/")[2] for b in natives.bodies(t, PIECE)]
    assert "lintel" in [b.path.rpartition("/")[2] for b in natives.bodies(t, PIECE, existing=True)]
    assert "piece-instructions" in reached(piece_cert())
    words = piece_cert(piece=sp.example_piece(lintel=False))
    assert "piece-works" not in reached(words)
    assert "it says in words what it is fixed to" in whys(words)
    through = piece_cert(piece=sp.example_piece(steps=[
        {"add": ["angle", "channel"], "joints": ["angle-to-lintel", "channel-to-angle"]}, sp.STEPS[1]]))
    assert "angle, brought in from above (its step says no direction" in whys(through)
    assert "crosses pieces/doors/lintel" in whys(through)


def test_what_the_piece_is_fixed_to_stands_behind_it_not_in_front():
    """y runs from the front to the back: a wall the rail is fixed against has a larger y than the rail. A wall
    modelled at a smaller y stands between the person and the piece, and every drawing, seen from the front,
    shows the wall and not the piece (the owner, 2026-11-21: an espalier whose 3D view and instructions were
    "completely broken": its wall was modelled in front of it). The design is refused before it is drawn."""
    behind = piece_cert(piece=sp.example_piece(wall=20.0))
    assert reached(behind) == ["piece-settled", "piece-works", "piece-buildable", "piece-instructions"]
    front = piece_cert(piece=sp.example_piece(wall=-100.0))
    assert "piece-works" not in reached(front)
    assert "pieces/doors/wall (the wall behind the rail) stands in front of pieces/doors/angle" in whys(front)


def test_a_door_is_built_aside_and_judged_as_it_enters_whole():
    """A step that says it builds an assembly aside is judged against that assembly's parts only, and the
    step that brings the assembly in whole is judged as one arrival: lifted from below the door reaches
    its rail, lowered from above it goes through the lintel, the angle and the channel."""
    assert "piece-instructions" in reached(piece_cert(piece=sp.example_piece(bar="channel", aside=True)))
    through = piece_cert(piece=sp.example_piece(bar="channel", aside=True, doors_from="up"))
    assert "piece-instructions" not in reached(through)
    assert "pieces/doors/front-door (whole), brought in from above, crosses pieces/doors/channel" in whys(through)


def test_the_instructions_drawn_keep_to_the_paper_and_letter_their_parts(tmp_path):
    """The bench's instructions as drawn letter every kind of part a step brings in and draw nothing beyond
    a page; a pen that draws below the foot of its page notes it, and so does a text set there."""
    import json

    from reportlab.pdfgen.canvas import Canvas

    from furniture_design.drawings import documents
    from furniture_design.package import EXAMPLES as WORLD, PACKAGE as DESIGN
    from furniture_design.sheets import Pen
    from furniture_design.standards_pages import _off_the_paper, _unlettered
    from quern.tree import Node

    t = Quern(vocabulary=DESIGN.vocabulary, rules=DESIGN.rules, solvers=DESIGN.solvers)
    t.root.children = WORLD
    out = documents(t, "pieces/bench", tmp_path)
    t.root.children = t.root.children + [Node.model_validate(json.loads(out["pages"].read_text(encoding="utf-8")))]
    assert _off_the_paper(t, "pieces/bench") == []
    assert _unlettered(t, "pieces/bench") == []

    pen = Pen(Canvas(str(tmp_path / "spill.pdf")))
    pen.regions, pen.words = [], []
    pen.rect(10, 10, 20, 20)
    assert pen.regions == []
    pen.rect(10, -30, 20, 20)
    pen.rect(40, -30, 20, 20)
    pen.text(10, -5, "M")
    assert [r["kind"] for r in pen.regions] == ["spill"]
    assert pen.words == [{"page": 0, "text": "M", "off": True}]


def test_the_cover_prints_a_size_for_each_thing_that_stands_apart():
    """Two sets of doors modelled side by side with a gap chosen for the drawing: the cover prints each
    set's size, never one that spans the gap; a piece that is one thing prints one size."""
    from furniture_design.scene import Part, Scene
    from furniture_design.sheets import LABELS, overall

    def part(i, group, x0, x1):
        return Part(i, i, i, "A", (x0, 0, 0), (x1, 20, 1000), "", "", within=[(group, group.capitalize())])

    two = Scene("Doors", "pieces/doors", [part("a", "big", 0, 1158), part("b", "small", 1453, 2402)], [], [], {})
    assert overall(two, LABELS["en"]) == ["Overall size, Big : 1158 × 20 × 1000 mm",
                                          "Overall size, Small : 949 × 20 × 1000 mm"]
    one = Scene("Doors", "pieces/doors", [part("a", "big", 0, 1158), part("b", "small", 1158, 2107)], [], [], {})
    assert overall(one, LABELS["en"]) == ["Overall size : 2107 × 20 × 1000 mm"]


def _subject(path: str, **kw) -> dict:
    t = Quern(vocabulary=standards.VOCABULARY, rules=standards.RULES, solvers=standards.SOLVERS)
    t.root.children = _world(**kw)
    return certificate(t, path)


def test_a_discipline_is_certified_for_what_its_figures_rest_on():
    """A field of knowledge a person's package adds: proven, it judges their pieces; its verdicts rest on
    documents once its rules carry no number of their own and each figure was found printed; it is taken into
    the shared packages once each figure rests on two observations."""
    from furniture_design.standards import example_discipline

    at = "disciplines/example-discipline"
    assert reached(_subject(at)) == ["discipline-judges", "discipline-grounded", "discipline-formulas-sourced",
                                     "discipline-formulas-proven", "discipline-shared"]
    def figures(c: dict) -> list[str]:
        return [lv for lv in reached(c) if "formula" not in lv]

    one = _subject(at, discipline=example_discipline(documents=("manual",)))
    assert figures(one) == ["discipline-judges", "discipline-grounded"]
    written = _subject(at, discipline=example_discipline(numbers=(0, 70)))
    assert figures(written) == ["discipline-judges"]
    [reads] = [k for k in written["criteria"] if k["criterion"] == "standards/discipline-reads-its-figures"]
    assert reads["reds"][0]["messages"]["en"]["red"].startswith("A rule of the discipline carries a number")
    unseen = _subject(at, documents=[_document("manual", grounded=False), _document("page", grounded=False)])
    assert figures(unseen) == ["discipline-judges"]


def test_a_constraint_no_rule_verifies_is_seen_as_such():
    from furniture_design.standards import example_constraint

    at = "example-constraints/the-disc-fits"
    assert reached(_subject(at)) == ["constraint-holds"]
    for unverified in (example_constraint(judged=0), example_constraint(verified_by=())):
        c = _subject(at, constraint=unverified)
        assert [k["criterion"] for k in c["criteria"] if not k["held"]] == ["standards/constraint-is-verified"]
    broken = _subject(at, constraint=example_constraint(broken=1))
    assert [k["criterion"] for k in broken["criteria"] if not k["held"]] == ["standards/constraint-is-met"]
    # a constraint nobody looked at (whoever certifies writes observed, a list, empty when it names no rule)
    assert not reached(_subject(at, constraint=example_constraint(observed=False)))


def _with_constraint(**kw) -> dict:
    from furniture_design.standards import example_constraint

    ledger = sp.example_ledger()
    ledger.children[0].children.append(example_constraint(**kw))
    return piece_cert(ledger=ledger)


def test_a_constraint_the_design_does_not_meet_holds_the_piece_back():
    """The owner, 2026-11-29, chose: a constraint not met blocks "Its design says what the person asked for" and
    every level above it, the assembly instructions among them. One no rule verifies holds nothing back."""
    met = reached(_with_constraint())
    assert met == reached(piece_cert()) and "piece-settled" in met and "piece-instructions" in met
    for unmet in ({"broken": 1}, {"untold": 1}):
        c = _with_constraint(**unmet)
        assert reached(c) == [], unmet
        [held_back] = [lv for lv in c["levels"] if lv["level"] == "standards/piece-settled"]
        assert held_back["blocked_by"] == ["standards/piece-meets-its-constraints"]
    assert reached(_with_constraint(verified_by=())) == met


def test_a_disciplines_formulas_are_certified_by_what_they_rest_on():
    """A formula (a solver, or a rule that calculates in its own expression) no source backs is kept, and what it
    rests on is a level: the assistant's own examples; a value a source the server fetched states, which the
    formula gives back; a proof."""
    from furniture_design.standards import example_discipline

    at = "disciplines/example-discipline"

    def levels(**kw) -> list[str]:
        return [lv for lv in reached(_subject(at, discipline=example_discipline(**kw))) if "formula" in lv]

    own = [{"name": "example/fit", "is": "solver", "reproduces": 0, "proven": 0}]
    assert levels(formulas=own) == []
    assert "discipline-judges" in reached(_subject(at, discipline=example_discipline(formulas=own)))
    stated = [{"name": "example/fit", "is": "solver", "reproduces": 1, "proven": 0}]
    assert levels(formulas=stated) == ["discipline-formulas-sourced"]
    proven = [{"name": "example/fit", "is": "solver", "reproduces": 0, "proven": 1}]
    assert levels(formulas=proven) == ["discipline-formulas-proven"]
    # with no formula of its own (rules that only compare figures), nothing is left to back
    assert levels(formulas=[]) == ["discipline-formulas-sourced", "discipline-formulas-proven"]
    one = _subject(at, discipline=example_discipline(formulas=own))
    [red] = [r for k in one["criteria"] if k["criterion"] == "standards/discipline-formulas-are-sourced" for r in k["reds"]]
    assert "a source the server fetched" in red["messages"]["en"]["red"]
