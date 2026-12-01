"""What whoever designs with these packages is told before reading their nodes.

A node says what it is; a kind says what its nodes take. Neither says when to reach for one, or
what to do where the knowledge stops (a saw whose maker prints no cut, a length that cannot be
measured). That is said here, as nodes of kind guidance under the branch `guidance`: payload text,
and the link about to the nodes it speaks of, so a guidance that outlives what it speaks of is
refused by a rule instead of being read. A reader (a connector, a skill) gives its assistant every
guidance of the tree it works in, and writes none of its own: a package that adds a shop, a tool or
a rule adds what must be said of it.
"""
from __future__ import annotations

from quern.tree import Node

GUIDANCE = "guidance"


def say(id_: str, name: str, text: str, *about: str, draws: str = "") -> Node:
    """One guidance: `name` is what it is about, in a few words; `text` its sentences; `about` the
    paths of the nodes it speaks of; `draws` the document it says how to draw (design, assembly or cutting),
    so that whoever looks at a page of that document can be told which advice is about it."""
    return Node(id=id_, kind="guidance", name=name,
                payload={"text": " ".join(text.split()), **({"draws": draws} if draws else {})},
                links={"about": list(about)} if about else {})


def branch(*nodes: Node) -> Node:
    return Node(id=GUIDANCE, kind="", children=list(nodes))


def guidance() -> Node:
    """furniture-design's own guidance: how a piece is written, bought, cut and measured."""
    return branch(
        say("a-piece-is-data", "How a piece is written", """
            A piece is data, never code. Its id is the piece's name. The piece states its dimensions once, as
            params (hauteur, largeur, profondeur, ...), and each part's shape size, transform translate and cuts
            are numbers or expressions over params in scope - the part's own, then the piece's:
            "largeur - 2 * cote", "hauteur - plateau". Change a dimension where it is stated and every part
            written over it follows; never copy a computed number into a part. Its parts, joints and loads are
            its children, and links name nodes by path ("pieces/<id>/<part>", and the materials, connectors,
            tools, requirements and sources of the knowledge beside it). The payload carries version, authors,
            date and steps, and never a description: what a description would say is an entry of the piece's
            ledger. Write from what the kinds and rules define, not only from a piece you read: a kind says
            what its nodes are and the params and links they take, a rule what is checked and the calculations
            it uses, and the knowledge holds the materials, requirements, sources, connectors and tools a
            piece links to, by the path a link names. A question the rules cannot answer is not answered by a
            calculation inside the piece: add the knowledge and the rule it lacks (what-no-rule-judges)."""),
        say("assemblies", "Parts that go together", """
            Parts that go together as one thing (a door, a rail, a drawer) go under a node of kind assembly (an
            id, a name, its parts as children), beneath the piece or another assembly, to any depth. An assembly
            places and weighs nothing: its parts keep their transform relative to the piece and read its params
            as before. A link to a part under one names it through its assemblies
            ("pieces/<id>/<assembly>/<part>"); a step's add names the part's id as before. The 3D view lists the
            piece by its assemblies: the person opens one to see it alone, a long thin one from its end."""),
        say("assemblies-built-aside", "Parts put together before they are fitted", """
            Parts put together on the bench before they go in (a strip glued to the back of a board, a door's
            bar clipped under its panel) are an assembly, and the steps say so, with no sentence: a step with
            builds, the assembly's id, puts it together away from the piece, its add naming parts of that
            assembly and its joints the joints between them, one such step per part or group of parts; a later
            step brings it in whole, its add naming the assembly's id and its direction, keyed by that id, the
            side it comes from, and its joints the joints that fix it in place. A step that builds aside is
            judged and drawn against that assembly's parts only; the assembly brought in whole comes as one,
            against everything already in place."""),
        say("profiles", "A profile is one part", """
            A profile (an angle, a channel, a tube) is one part, never one part per face: its box is the whole
            it fits in, and its payload section is the outline of what it is across its length, points [a, b]
            in mm from its minimum corner along the two shorter sides of its box in the order of the axes (a
            profile lying along x gives [y, z]). A 12 x 12 x 1 channel open upwards along x:
            [[0,0],[12,0],[12,12],[11,12],[11,1],[1,1],[1,12],[0,12]]."""),
        say("a-section-already-there-and-the-cut-that-fits-it", "A shape already there and the part that fits it", """
            What is already there and is not a box (a window frame with a rebate, a moulding) is one part with
            payload existing and payload section, its outline across its length as for a profile, not several
            boxes. The part made to fit it takes its shape in its payload cuts: the box of a rebate or notch
            taken out where the frame's nose goes. State the measures they share once, as params of the piece
            (the rebate's depth and height), and write both the section's points and the cut's at and size as
            expressions over those params, so a measure taken again moves the frame and the cut that fits it
            together. A cut is a box: a side that runs at a slant is not drawn yet, so say so rather than
            write it in a sentence."""),
        say("numbers-carry-their-source", "Where a number comes from", """
            Numbers carry their source: a size somebody chose is a design target, a measured one is "measured"
            with its tolerance, and a published one names where it is published. Never invent a source; say
            what is missing instead."""),
        say("surveying-what-is-there", "Measuring what is already there", """
            Before modelling what is already there (a window frame, a wall, a ceiling), ask the person for a
            sketch of it by hand, photographed, seen from one side they name: one dimension per arrow, each
            arrow saying where it starts and ends (from the plaster to the frame's inner edge, from the floor
            to the underside of the lintel). A dimension whose ends are not said is asked again, not guessed.
            Each one goes in as a param of the node it measures, "measured" with its tolerance, and the shapes
            are written over those params, so a measure taken again changes one number."""),
        say("lengths-taken-where-they-go", "A part that fits between two surfaces", """
            A part that fits between two surfaces of the room (a rail from wall to wall, a door from rail to
            rail) has its length taken where it goes, not measured: link it made_with tools/pinch-sticks, whose
            method says how. Do not ask the person to measure that length; its param is an estimate read off
            the photos ("inferred"), there to draw the piece, and say so.""",
            "tools/pinch-sticks"),
        say("boards-bought", "The boards a piece is bought as", """
            The boards bought are the piece's payload stock, a list of {material, length, width} in mm (length
            along the grain; optional ref and note), the material as a part's uses names it: when the person
            says which board they buy (a size seen in the store, one they have), it goes there, not only in the
            ledger. A material the piece names no board of is laid on the sheets its shop lists of it, else
            listed with its parts, a board to choose."""),
        say("the-saw-that-cuts-a-part", "The saw a part is cut with", """
            The saw that cuts a part out of its board is the part's link sawn_with, one of the saws among the
            tools, each with the cut of its blade (kerf) and the thickest board it cuts (max_cut_depth) as its
            maker prints them: the cutting sheet leaves that saw's cut between the parts and says whose. When
            the person says which saw they cut with, it goes there. A saw whose maker prints no cut is refused
            by a rule: ask the person to measure the width of a cut their saw makes, and state it as kerf
            ("measured", with its tolerance) on a tool of the piece's own. A part that names no saw is laid
            with a default cut, which the sheet says. The parts of a person's pieces are cut and made with the
            tools that person has, a shop's cutting service, or the blade or measured cut said here. A part
            bought already cut to its size (a panel its maker cuts to order) names no saw: it states payload
            bought_to_size, who sells it so, and the cutting sheet leaves it out."""),
        say("profiles-sawn-by-hand", "Sawing a profile to length", """
            A profile is sawn to length by hand as tools/hacksaw-on-profile says; no maker prints the cut of a
            hacksaw, so ask the person to measure one and state it as kerf on a tool of the piece's own that
            follows tools/hacksaw-on-profile. An aluminium profile may also be cut with an angle grinder and an
            aluminium disc (the method tools/angle-grinder); no maker of PVC profiles names a grinder for one,
            so saw it.""",
            "tools/hacksaw-on-profile", "tools/angle-grinder"),
        say("what-the-knowledge-lacks", "A tool, material or source the knowledge lacks", """
            A tool, material or source the knowledge lacks is written as the packages write theirs: find the
            maker's documents (manual, datasheet, product page), write the source (payload publisher, url,
            fetched, licence, authority; a copyrighted one's clauses carry their locator and the values
            printed, no quote), and the tool or material on the kinds, each param derived_from the clause that
            prints it; an installed node of the same kind shows how. A value no document prints is not filled
            in."""),
        say("what-no-rule-judges", "Something the piece depends on that no rule judges", """
            When a piece depends on something no installed rule judges (damp, heat, a liquid, a current, a
            fold, a load the rules do not take), do not answer it in words or by a calculation of your own,
            and do not leave it out: add it as a discipline of the person's own package, in the same
            conversation, without being asked. Find the publications that state it and write them as sources
            with their clauses, each value as printed. Write the discipline: a node of kind discipline that
            says what it judges, links per to those clauses, and carries each figure its rules read as a param
            derived_from the clause's param; the kinds its nodes are written in, when the installed kinds
            cannot say them; its rules, each an expression over the piece and those figures that carries no
            number of its own, with its messages (red: what is wrong, in each language a piece is made in);
            a calculation for what an expression cannot work out (a root, a power, a loop); and for each
            rule an example it holds on and a counter-example it must refuse, without which nothing is kept.
            It then judges every draft of the person's pieces beside the installed rules, and its certificate
            says what it is fit for and what is left to do: go on until each figure is stated by a source the
            server could fetch. A formula no source backs is kept all the same, and the certificate says what
            each rests on: your own examples only; a value a source states, which the formula gives back (write
            the calculation as a solver, the source's worked case as a clause, and a demonstration that names
            the clause's param as what it expects); or a proof, a derivation of the solver's formula from
            equations that sources state, which is checked step by step. When no source the server can fetch
            states a value the formula gives, derive the formula from equations that sources state before you
            leave it resting on your own examples only. Say to the person which it is. Say in the piece's
            ledger what the piece must satisfy, each as a constraint whose payload verified_by names the rules
            that verify it: a constraint no rule verifies is shown as such. A tool the field works with (a meter, an iron, a folder) is a tool like any other: add it
            with its maker's clauses and its model, name it in the steps that use it, and show it at work
            there (a-tool-shown-at-work)."""),
        say("a-tool-shown-at-work", "A tool shown at work on a part", """
            A tool a step uses on a part (it presses, heats, measures, folds, seals) is shown at work by the
            step's works: [{"tool": its path, "on": the part's id, "face": top (when absent), bottom, front,
            back, left or right, "at": [u, v], where on that face, each from 0 to 1 across it}]. The
            instructions draw the tool's model on that face, in a block of its own after the step's picture:
            the model's origin, the tool's working point, at that place, and its Z out of the face. A tool
            with no model is named and not drawn.""", draws="assembly"),
        say("a-steps-picture", "How a step's picture is drawn", """
            The instructions draw each step's picture from the model: the whole piece, what comes in pulled
            back along its way in. Look at each page (see_document), and where a picture does not show what
            the step does, say how it is drawn in the step itself, payload steps, key "picture", each key left
            out drawn as before: "frame": {"on": [part ids], "margin": mm}, the picture is cut to those parts
            with that much around them, and the whole is drawn small beside it with the frame marked on it
            (a small part lost in a picture of the whole piece); "closeups": [{"of": a part's or a joint's
            id, "radius": mm}], each a circle that draws that place larger, as it is once the step is done,
            tied to the place by a line (where a part bears, where a fastener goes; a part the picture would draw
            under 6 mm long gets one of where it goes by itself, unless the step says its own); "apart": mm, how far
            what comes in is drawn from where it goes (an arrow too short to see, a part drawn off the
            picture); "hides": [ids of parts already there], left out (a part in front of the place);
            "from": [azimuth, elevation] in degrees, where it is seen from (a place seen from behind). They
            name parts and joints, never places on the page, so they hold when the piece changes. Draw the
            documents again after each one and look at the step.""", draws="assembly"),
        say("a-drawing-reads-clearly", "What a drawing is read by", """
            A page you draw is read by the rules technical drawings follow (the source sp-46-2003, which restates
            the ISO standards): a figure is never crossed or separated by a line of the drawing; no lettering is
            set over other lettering; capitals stand at least as high as the smallest size of lettering (the
            clause lettering-sizes gives it); one unit for all the values of a drawing, said once in a note and
            left off each value. When you keep pages you drew, the answer lists what they breach of these four, each
            with its clause: redraw until it lists none. A page alone does not decide the others, which are yours
            to hold: a reference to a part (its letter) stands outside the part's outline, tied to it by a leader
            line that ends with a dot inside the part, and leader lines cross nothing; parts shown apart in one
            picture, or side by side on a page, are drawn to one scale, a drawing with dimensions says its scale,
            and a detail too small to read is drawn beside the picture, larger, saying so; a fastener is told from
            another by its name beside its mark; parallel lines, hatching included, stand 0.7 mm apart at least;
            a picture seen at an angle leaves hidden edges out and carries no dimension where a flat view can;
            each thing is dimensioned once, on the view that shows it best, with one style of arrowhead; a colour
            that means something says what it means on the page. The pages this package's code draws are held to
            the four by its tests, and to the letters, the scales and the fasteners' names on its example pieces.""",
            "sources/sp-46-2003/dimensional-values", "sources/sp-46-2003/lettering-legibility",
            "sources/sp-46-2003/lettering-sizes", "sources/sp-46-2003/one-unit",
            "sources/sp-46-2003/item-references", "sources/sp-46-2003/leader-lines",
            "sources/sp-46-2003/same-scale", "sources/sp-46-2003/scales-stated", "sources/sp-46-2003/scales",
            "sources/sp-46-2003/fastener-designation", "sources/sp-46-2003/line-spacing",
            "sources/sp-46-2003/views", "sources/sp-46-2003/dimensions-once",
            "sources/sp-46-2003/dimension-terminations", "sources/sp-46-2003/colours"),
        say("where-the-rules-are-written", "Where a rule or a calculation is written", """
            The kinds, rules and calculations of furniture@ and furniture-standards@ are the code of the public
            repository https://github.com/xag/furniture-design (furniture_design/package.py, standards.py and
            the calculations in natives.py and standards_*.py). When a rule holds a piece back for a reason its
            description does not give, read the rule and the calculation it calls there before changing the
            piece around it, and say what in them is wrong: a report that names the file and the line is one
            the people who keep the rules can act on."""),
        say("a-tools-model", "The model a tool is drawn from", """
            A tool's model is payload model {"parts": [solid, ...]}, in mm, Z up, built from the maker's
            dimensions and photos, to hold against the maker's photos once drawn. Each solid is
            {"op": "box", "lo", "hi"}, {"op": "rbox", "lo", "hi", "r", "axis"}, {"op": "cyl", "r", "h", "axis",
            "at"}, {"op": "prism", "profile": [[y, z], ...], "x": [x0, x1]} or {"op": "tube", "path":
            [[x, y, z], ...], "w", "h"}, with "dark": true for a grip, switch or slot, or "fill": [r, g, b] (each
            from 0 to 1) for the colour of a part that the tool's own colours tell from the others, and
            "shows": {"param", "of"} on a solid that shows one of the tool's figures (of: diameter, length,
            width, thickness, height, x, y or z). A model that does not draw is no model."""),
        say("a-machines-settings", "How a cut sets a machine", """
            A machine a part's cuts are made on (a spindle moulder, a router table, a saw with a fence) states
            how a cut sets it in its own node, once, for every piece cut on it: payload settings, each {"at": a
            point of its model on the face the setting is made against (the table's top at the cutter, the
            fence's face), "takes": "depth" or "width", "max": the most it is set to, written over the tool's
            params, each derived from a clause}; payload feed, the way a part is fed, [x, y, z] in the model's
            frame; payload cuts_with, the "id" given to the solid of its model that cuts. A cut's depth is how
            far it goes into the board from the face it opens on, which lies on the depth's face; its width how
            far its far side is from the edge it is measured from, which bears on the width's face. The
            instructions then draw, after a cut step's marks, the machine at work on each cut, with each
            setting's value for that cut, in the order the part lists them, a cut that stands the board on its
            edge first, while that edge is whole; a machine that states none is drawn as before, its marks
            alone (a-machines-settings-are-points-of-its-model-and-rest-on-sources). Each of those frames
            draws what the safety sheet for vertical spindle moulders asks of a cut made against a fence (the
            source hse-wis18): the fence one face across the cutter, the cutter turning against the way the
            board is fed, a pressure pad over or beside the board, and the stop of a cut that stops short. It
            draws them; it does not judge the cut: whether a board may be worked that way on that machine,
            with which cutter, jig or power feed, is for the person who works it, and a page you draw of a
            machine at work shows the same things.""",
            "sources/hse-wis18/against-rotation", "sources/hse-wis18/false-fence",
            "sources/hse-wis18/pressure-pads", "sources/hse-wis18/stopped-cut", "sources/hse-wis18/support",
            draws="assembly"),
        say("how-far-a-part-may-sag", "How far a seat or shelf may sag", """
            How far a seat or shelf may sag is not one number: the sources hold every published limit, each a
            clause with what it is written for; none is written for a seat, so a piece authors its own
            requirement (measure longtime_sag, param limit in mm) per the clause it follows and links it from a
            part as sag_limit. A quality the person wants kept is held only when it is a requirement the piece
            links: a variation that sags, weighs or tips more is only flagged by the rules when a requirement
            says how much is too much. A connector lists in its payload tested_elsewhere the tests of other
            sizes or materials that are not its ratings."""),
        say("grooves-are-drawn", "The step that cuts a joint's grooves", """
            The assembly instructions draw how each joint's grooves are cut, with no sentence: a preparation
            step that lists in joints the joints whose grooves it cuts gets pages of their own, the machine's
            settings drawn on it, then per kind of joint the two parts marked across the joint from their
            reference face, the machine on each part drawn from its model, and the jig drilling the access
            holes. List there every joint whose grooves the step cuts.""", draws="assembly"),
        say("holes-are-drawn", "A step that drills or marks for a joint", """
            A step that brings in no part, closes no joint and cuts nothing has no picture: the instructions set
            its sentence alone. A step that drills, marks or plugs the holes of a joint before it is closed (the
            holes through a fixing plate, the plugs in a wall) is a preparation step (prepare: true) that lists
            that joint in joints and the parts it works on in add: its picture draws those parts with a mark where
            each of the joint's connectors goes (its positions). The step that closes the joint lists it again.""", draws="assembly"),
        say("drawing-assembly-instructions", "Drawing a piece's assembly instructions", """
            Assembly instructions are for the person who builds, in any language: pictures, not sentences. On A4
            pages, first the piece whole with its name and overall size; then what is needed: each kind of part
            once, with its letter, how many and its size, the hardware with how many of each and its name (a
            glue or a mastic, which is not counted in pieces, by its name alone), and the tools. Then the steps
            in order, each numbered: one kind of part brought in at a time, drawn pulled away along the way it
            comes in with a line and an arrow to where it goes, each kind with its letter; the parts already in
            place drawn plain and the new ones shaded, enough of them shown to place the new ones; at each joint
            the step closes, what fastens it, where it goes and how many (a glue: the face it bonds). A step that
            cuts, drills or marks shows the part and the marks, a tool where it helps. Draw from the model's sizes
            to scale, and print nothing the model does not say.""", "sources/agrawala-2003",
            "sources/ikea-why-only-pictures", draws="assembly"),
        say("drawing-plans", "Drawing a piece's plans", """
            The plans are for whoever checks and cuts the piece: on A3 sheets, the piece in three flat views
            (front, side, top) to one scale, with its overall sizes and the sizes between its parts; a list of
            the parts by letter with their size, material and count; then each part on its own, its cuts sized
            from its edges; and the design's notes, which are its ledger.""", draws="design"),
        say("drawing-cutting-sheet", "Drawing a piece's cutting sheet", """
            The cutting sheet is for a shop's cutting service: on A4, each panel to buy with its size and
            material, the parts laid out on it with their letter and size, the way the grain runs, and the width
            the saw takes between them.""", draws="cutting"),
        say("one-language", "The language a piece is made in", """
            A piece is made in one language. Write its ledger's entries, and the text in the piece (names,
            steps, notes), in that language, whatever language the person writes in; the notes' headings, the
            plans, the assembly instructions and the rules' findings come out in it. No programmer's words: the
            documents are for the people who build."""),
    )
