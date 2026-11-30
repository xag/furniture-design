"""furniture-design@: the kinds a furniture design and its knowledge base are made of, and
the rules that judge a design against that knowledge.

The rules carry no number a source states. Every limit, test load, material property and
beam coefficient is a param on a node in the knowledge base (furniture_design.knowledge),
quoted from its source, and a rule reads it there: a new source adds nodes, not rules.

Publish (importing the module registers the furniture/* calculations):

    uv run quern --registry <registry checkout> publish furniture_design/package.py:PACKAGE
"""

from __future__ import annotations

from quern.library import CounterExample, Package
from quern.provenance import Quantity
from quern.solver import SolverDef
from quern.tree import KindDef, Node, Rule

# Absolute imports: `quern publish` loads this file by path. Importing furniture_design
# registers the furniture/* calculations.
from furniture_design import natives
from furniture_design.knowledge import REQUIREMENTS, WOOD_HANDBOOK, knowledge, merge

VOCABULARY = [
    KindDef(kind="source", description=(
        "A publication the knowledge base quotes: payload title-like name, publisher, year, "
        "identifier, url, sha256 of what was fetched, licence (public-domain, cc-by-4.0, "
        "copyrighted, or unstated when it could not be established) and, when the licence "
        "allows (public-domain, cc-by-4.0), capture (the path of the text kept in the repo), and "
        "authority, who stands behind what it says: maker (the maker of the product or provider of "
        "the service it describes, on its own product), standard (a standards body or public "
        "authority), research (a peer-reviewed paper, a research institute or testing laboratory), "
        "editorial (an edited publication: a handbook, a training manual, a trade body's guide, a "
        "magazine) or none (anyone else: a person's video, page or post), and read_by when nobody "
        "here read it (a video Gemini described, its account kept as the copy). Its children are "
        "the clauses quoted from it.")),
    KindDef(kind="clause", description=(
        "A located statement of its parent source: payload locator (chapter, table, page) "
        "and quote (verbatim); transcribed when the statement is an equation or a table row "
        "text extraction cannot read, read from the page and marked as transcription. A "
        "clause of a copyrighted source carries its locator and no quote: the words are the "
        "publisher's, and the copy they can be checked against is kept where it may be. Its "
        "params are the quantities it states, converted to SI, provenance published; rows, when "
        "present, say for each where it is printed: [param, the words it follows, the value as "
        "printed, the number, how it becomes SI]. A deflection limit states share_of_span (the "
        "deflection over the span), max_deflection (mm), surface_load (kg/m2), load_duration (h) "
        "or creep_factor (final over initial deflection), and in payload what it applies_to, when "
        "the deflection is measured and under which load. A clause of a source with no authority "
        "carries payload verified: the check this knowledge already holds that confirms what it "
        "says (by: a rule or calculation; with: the clauses of sources with authority that check "
        "reads; case: the node it was run on; result: what it gave; on: the date)."),
        params={"(any)": "a quantity the clause states, in SI, its original wording in note"}),
    KindDef(kind="material", description=(
        "A material a part is made of. Its params are its properties, each derived_from the "
        "clauses it was computed from; a part links to it with `uses` and reads them as its "
        "own. payload form (solid wood, plywood, ...), measured_along (the direction its "
        "bending values were measured in: grain; face grain, flat; across face grain, flat "
        "(plywood bent with its face grain across the span); major axis, flat and minor axis, "
        "flat (OSB, along and across the panel's length); flat (a board with no grain in its "
        "plane: particleboard, MDF, hardboard); or unstated when the source does not say) and "
        "modulus (true: corrected for shear deflection, so a shear term is added; "
        "apparent: measured on the panel with its shear deflection in it). A material a joint "
        "uses to fasten its parts (screws, a wall plug, a glue, a mastic) says how it holds and "
        "how it is counted, as a connector does (payload holds and counted)."),
        params={"density": "kg/m3", "modulus_of_elasticity": "EL, MPa (for a panel, its "
                "bending modulus as tested on the panel)",
                "modulus_of_rupture": "MPa, the mean bending strength the source states",
                "design_bending_stress": "MPa, the bending stress a part may be designed to",
                "shear_modulus_lr": "GLR, MPa", "shear_modulus_lt": "GLT, MPa",
                "initial_share_of_longtime": "the share of a permitted longtime deflection "
                                             "the initial deflection may reach (creep)",
                "screw_withdrawal_face": "N, the force that pulls a screw out of the panel's face; "
                                         "its note names the test and the screw",
                "screw_withdrawal_edge": "N, the same from the panel's edge; its note names the "
                                         "test and the screw",
                "thickness_swelling_24h": "%, how much the panel thickens after 24 h in water "
                                          "(EN 317)",
                "dimensional_change_in_plane": "1/%, the change in length in the panel's plane per "
                                               "1% change in moisture content"},
        links={"per": "the clauses its properties come from"}),
    KindDef(kind="requirement", description=(
        "A demand a design can be checked against: payload measure (what it limits, e.g. "
        "overturning, longtime_sag), scope {category} when it applies to a category of "
        "piece, and the test conditions in words; params its limits and test conditions, "
        "and min_<x> for a scope threshold on the piece's x (height, mass, or a param the "
        "piece carries). A design may author its own requirement (a target it sets itself), "
        "provenance design-target."),
        params={"limit": "the largest value the measure may take",
                "min_<x>": "the piece is in scope only when its x reaches this"},
        links={"per": "the clauses it rests on"}),
    KindDef(kind="piece", description=(
        "A piece of furniture: its parts beneath it. Frame: x across, y from the front "
        "(smallest y) to the back, z up from the floor, mm. payload category (e.g. "
        "clothing-storage-unit) brings it into a requirement's scope. payload instructions, full "
        "(when absent) or short: short assembly instructions leave out how the tools are used (the "
        "saw and the jointer drawn at work, the test groove) for someone who knows "
        "them, and keep what the piece needs (the cuts, the marks, the settings, the holes)."),
        params={"storage_volume": "mm3, what it holds, when a requirement's scope reads it"},
        links={"stability_case": "the overturning requirements it is held to",
               "sideways_case": "the sideways-force requirements it is held to",
               "braced_by": "the panels standing in the plane of a sideways force (a back), "
                            "joined along their top and side edges, that carry it to the "
                            "floor"}),
    KindDef(kind="part", description=(
        "A component to make, or, with payload existing (what it is: a wall, a lintel, the top of the chest "
        "the piece stands on), what is already there and the piece is fixed to or must clear: placed like any "
        "part, joined by the joints that fix the piece to it, never made, weighed, cut or brought in by a step. "
        "payload shape {op: box, size: [x, y, z]} in mm, transform "
        "{translate} placing its minimum corner relative to the enclosing part or piece "
        "(geometry@'s convention), each entry a number or an expression over params (the "
        "part's own, then those of the parts and piece holding it, nearest first), so a "
        "dimension the piece states once moves every part that depends on it; extends (mm it "
        "opens towards the front) for a drawer or pull-out shelf; hinged for a door "
        "(not modelled yet); span_along (grain, face grain) for a part that bends: the way "
        "its grain runs along its span; shear_modulus naming the material property that is G for it "
        "(shear_modulus_lr for a board whose vertical faces are edge-grained, the common "
        "flat-sawn board lying flat; shear_modulus_lt for flat-grained vertical faces). "
        "A part that bends names its span, depth and thickness params and its Table 9-1 "
        "case. A part that swells and shrinks with the air (a floating panel) links the "
        "climate it lives in and its movement equation, names in payload across_grain the "
        "param that is its width across the grain and in dimensional_change the material "
        "property that moves it (dimensional_change_tangential for a flat-sawn face, "
        "dimensional_change_radial for a quartersawn one), and states the clearance it "
        "has. payload cuts: what is taken out of the board, a list of boxes {at, size} in "
        "the part's own frame (each entry a number or an expression over params, as for its "
        "size), such as a notch for a skirting board; a part's cuts are not a joint's `cut`, "
        "which names the kind of connector seat. A part with cuts links made_with the tools "
        "that cut them, each saying how it is used and resting on clauses; the documents "
        "draw each cut measured from the edges it touches and number its saw lines in order. "
        "A part's cuts are made in the assembly step that lists the part's id in its cuts, and "
        "only there: that step's picture draws them, and the cutting sheet sends the reader to it. "
        "A part that is a profile (an angle, a channel, a tube) states payload section: the "
        "outline of what it is across its length, a list of points [a, b] in mm from its minimum "
        "corner, a and b along the two shorter sides of its box in the order of the axes (a part "
        "lying along x gives [y, z]); its box stays the whole it fits in, by which it is placed, "
        "listed and cut to length, while the documents draw the section and its mass, when not "
        "stated, is its density times the section's area times its length. One profile is one "
        "part, never one part per face. "
        "A part links sawn_with the saws that cut it out of its board: each must cut as deep "
        "as one of its sheets is thick and state the width it takes out, which the cutting "
        "sheet leaves between parts. A part whose smallest side is not the thickness of the board it is "
        "cut from (a shim 18 x 22 x 35 cut from 22 mm stock) states payload stock_thickness, that board's "
        "thickness in mm (a number or an expression over params), and one of its sides is that thick (its "
        "sheets times it when glued up): the cutting sheet and the parts lists give its face as its two "
        "other sides and lay it on that stock. A part bought cut to its size (a panel its maker cuts to "
        "order) states payload bought_to_size, who sells it so, and links no saw: the cutting "
        "sheet leaves it out."),
        params={"mass": "kg, when it is not its volume times its material's density",
                "span": "mm between supports", "depth": "mm, the beam's width b",
                "thickness": "mm, the beam's depth h, and a joined panel's thickness (a joined or sawn "
                             "part that states none is as thick as its stock, else its box's smallest side)",
                "width": "mm, a joined panel's width", "storage_volume": "mm3",
                "clearance": "mm the part may grow across the grain before it is stopped"},
        links={"uses": "its material", "bends_as": "the Table 9-1 clause for its loading "
               "and supports", "sag_limit": "the longtime-sag requirements it is held to",
               "moves_in": "the climates it lives in",
               "moves_per": "the clause of the movement equation it is judged by",
               "made_with": "the tools that cut its cuts",
               "sawn_with": "the saws that cut it out of its board"}),
    KindDef(kind="assembly", description=(
        "Parts that go together as one thing inside a piece (a door, a rail, a drawer), beneath "
        "the piece or another assembly, to any depth. It places nothing and weighs nothing: each "
        "part under it is placed as if the assembly were not there, and reads the params of the "
        "nodes holding it as before. A link that names a part under it (a joint's joins, a load's "
        "on) names it by its whole path, through its assemblies. The 3D view lists a piece by its assemblies: picking one "
        "shows it alone, and its title leads back up to the piece."),
        params={}, links={}),
    KindDef(kind="tool", description=(
        "A machine, jig or hand tool that cuts or drills what a part or a joint needs, or that a step of "
        "the piece is done with (it measures, heats, presses, folds): payload "
        "maker, what it does (does) and, for a saw, saw_kind (hand saw, pull saw, jigsaw, "
        "circular saw, plunge saw, table saw, mitre saw, panel saw). A design names the tools "
        "it is made with; a connector names the tools that can cut its seat. A saw's params, "
        "each derived from a clause its maker printed: kerf (mm, the width the blade it comes "
        "with takes out), max_kerf (mm, the widest blade it takes, when its maker states no "
        "blade's), blade_thickness (mm, the blade's body: a kerf is wider), max_cut_depth "
        "(mm, the thickest board it cuts through square), min_part_width (mm, the narrowest "
        "part it cuts, a shop's cutting service's rule). It links refuses to the materials it "
        "does not cut. A machine that cuts a connector's groove (a biscuit or plate jointer) "
        "states groove_offset (mm, from the face or edge it registers on to the middle of the "
        "groove it cuts) and payload spacers_mm (the spacers that bring the groove that much "
        "nearer its reference), and links follows to the general tool whose method it is used "
        "by; payload say gives, per language, its name and its method in sentences that rest on "
        "the clauses it links per (knowledge: the instructions draw the method, they do not print it). "
        "payload model, when its maker's package gives it, is its solids for the drawings "
        "(lineart.solids: parts, and per pose, flat and standing, the parts that change; a jointer in "
        "its own frame, X along its front face, Y back along the plunge, Z up from its base plate, the "
        "cutter's middle at Z = groove_offset, its front stop folded flat at twice that; dials, where "
        "its depth adjusters are and whether each shows max or the joint's setting; a drill jig in the "
        "frame of the edge it sits on, origin at the edge's top corner in the groove, +X out of the "
        "part, Z up from the face drilled; any other tool in the frame of the surface it works on, its "
        "working point (a tip, the middle of a sole or a pad) at the origin and Z away from that surface: a "
        "step of a piece that lists it under works draws it there, on the part and the face the step says). "
        "test_recess (mm): how far under the surface a connector "
        "sits in a test groove cut at the right depth. A machine that a part's cuts are made on (a spindle "
        "moulder, a router table, a saw with a fence) states how a cut sets it, as data: payload settings, "
        "each {at: a point of its model, on the face the setting is made against (a table's top, a fence's "
        "face), takes: the measure of a cut it is set to, depth (into the board's thickness from the face the "
        "cut opens on, which lies on that face) or width (across the board's face, from the edge the cut is "
        "measured from, which bears on that face, to the cut's far side), max: when stated, the most it is "
        "set to, written over params of the tool, each derived from a clause}; payload feed, the way a part "
        "is fed, a direction in its model's frame; payload cuts_with, the id of the solid of its model that "
        "cuts (a solid of model parts may carry an id). The assembly instructions then draw, after a step's "
        "marks, the machine at work on each cut in the order the part lists them: the board on it, the "
        "cutting solid set to the cut, the way it is fed, and each setting's value for that cut in a close-up "
        "tied to its point."),
        params={"kerf": "mm, the width its blade takes out",
                "min_part_width": "mm, the narrowest part it cuts",
                "max_kerf": "mm, the widest blade it takes",
                "blade_thickness": "mm, its blade's body",
                "max_cut_depth": "mm, the thickest board it cuts through at 90°",
                "groove_offset": "mm, from the face it registers on to the middle of its groove",
                "test_recess": "mm, a connector's depth under the surface in a test groove"},
        links={"per": "the clauses that say what it does and its limits",
               "refuses": "the materials it does not cut",
               "follows": "the general tool whose method it is used by"}),
    KindDef(kind="connector", description=(
        "A manufactured element that joins parts (a knock-down fitting, a biscuit, a dowel): "
        "payload maker and setting (the machine setting its seat is cut at, when it has "
        "one); params its limits — min_width (mm, the narrowest part it may join), "
        "min_thickness_<cut> (mm, per kind of cut: edge, surface, intermediate, mitre), "
        "pull_out_<material> and shear_<material> (N), moment_opening_<material> and "
        "moment_closing_<material> (N mm: one connector's share of what a corner joint "
        "resists being bent open or shut) — each derived from a clause; and its size as its "
        "maker states it, length (mm, along the joint) and thickness (mm, across it), which "
        "the documents draw it at. payload engages says how its two parts come together, as "
        "its maker shows it: square (pushed straight together, square to the face they meet "
        "on; neither can be slid along that face into place). A connector closed through a "
        "hole states access_hole_diameter and access_hole_offset (mm, from the face its parts "
        "meet on to the hole's centre), drilled in the part whose groove is in its edge, and links "
        "drilled_with to the tool that drills it; min_end_distance and max_spacing (mm) bound where "
        "its grooves go along the joint. "
        "How what a joint uses holds its parts, a connector's or a material's payload holds: driven "
        "(it goes in square to the face the parts meet on, from the side of the first part the joint "
        "joins and through it, at the joint's positions: a screw, a nail, a wall plug and its screw; a "
        "part that stands in that line is in its way) or bonds (it bonds the faces in contact and goes "
        "through nothing: a glue, a mastic; the documents draw the face it bonds). How it is counted, "
        "payload counted: pieces (the joint's count of it, param count, spread along the joint unless "
        "the joint gives its positions, and listed as that many) or none (it is not counted in pieces: "
        "the joint states no count for it, it is placed nowhere, and the documents list it by its name "
        "alone). A node that states neither is driven and counted in pieces."),
        params={"min_width": "mm", "min_thickness_<cut>": "mm", "pull_out_<material>": "N",
                "shear_<material>": "N",
                "moment_opening_<material>": "N mm, one connector's share of what a corner "
                                             "joint resists being bent open",
                "moment_closing_<material>": "N mm, the same, bent shut",
                "length": "mm, the connector's length along the joint",
                "thickness": "mm, its thickness across the joint",
                "access_hole_diameter": "mm, the hole it is closed through",
                "access_hole_offset": "mm, from the face its parts meet on to that hole's centre",
                "min_end_distance": "mm, the least from the end of a part to a groove's middle",
                "max_spacing": "mm, the most between two grooves' middles"},
        links={"needs": "the tools that can cut its seat; any one of them will do",
               "drilled_with": "the tool that drills the hole it is closed through",
               "per": "the clauses its limits come from"}),
    KindDef(kind="joint", description=(
        "Where parts are joined. Links joins (the parts), uses (the connector it is made "
        "with, whose limits it reads as its own) and made_with (the tools that cut it); "
        "payload cut (edge, surface, intermediate or mitre: which of the connector's "
        "min_thickness_<cut> applies), setting (the machine setting it is cut at) and, when "
        "the design places its connectors, positions (mm along the longer side of the face "
        "the parts meet on; otherwise they are spread evenly, for the checks and the "
        "documents alike); gap (mm, a number or an expression over params), when its parts stand "
        "that far apart along one axis with shims or packing between them (a board screwed to a wall "
        "across shims): it joins them on the plane midway, and its connectors cross the gap; "
        "param count (how many it takes of what it uses, below). A joined part states its width; its thickness is its param "
        "thickness, else the stock it is cut from, else its box's smallest side. What it uses says how "
        "it holds and how it is counted (payload holds and counted, on the connector or the material): "
        "count is the number of each of them counted in pieces (a joint glued and plugged counts its "
        "plugs; a joint only glued states none)."),
        params={"count": "how many of each thing it uses that is counted in pieces (connectors, screws, plugs)"},
        links={"joins": "the parts it joins", "uses": "its connector, or what else fastens it",
               "made_with": "the tools it is cut with"}),
    KindDef(kind="climate", description=(
        "The air a piece lives in: params temperature (°C) and rh_min and rh_max, the "
        "driest and dampest relative humidity it sees, as decimals; a design states it "
        "(design-target) or a home measures it. It links emc_per to the equation that "
        "turns it into the moisture content wood settles at (furniture/emc)."),
        params={"temperature": "°C", "rh_min": "decimal, 0 to 1", "rh_max": "decimal, 0 to 1"},
        links={"emc_per": "the equilibrium moisture equation's clause"}),
    KindDef(kind="load", description=(
        "Something a part carries: param mass (kg), payload distribution (uniform or a "
        "point), provenance published when a clause states it, design-target when the "
        "design does."),
        params={"mass": "kg"}, links={"on": "the part it acts on"}),
    KindDef(kind="guidance", description=(
        "What whoever designs with a package is told before reading its nodes, that no node says of "
        "itself: when to reach for one, and what to do where the knowledge stops. Its name is what it "
        "is about, in a few words; payload text its sentences; the link about names the nodes it "
        "speaks of. A reader (a connector, a skill) gives its assistant every guidance of the tree it "
        "works in and writes none of its own; a guidance whose node is gone is refused."),
        params={}, links={"about": "the nodes it speaks of"}),
]

RULES = [
    Rule(name="a-guidance-speaks-of-what-exists", kind="guidance",
         expr="len(payload(self, 'text', '')) > 0 and unsupported(self, 'about') == 0",
         description="A guidance says something (payload text), and every "
                     "node it speaks of (the link about) exists."),
    Rule(name="a-clause-quotes-its-source", kind="clause",
         expr="kind(parent(self)) == 'source' "
              "and len(payload(self, 'locator', '')) > 0 "
              "and (len(payload(self, 'quote', '')) > 0 "
              "or payload(parent(self), 'licence', '') == 'copyrighted' "
              "or payload(parent(self), 'licence', '') == 'unstated')",
         description="A clause sits under the source it comes from, says where in it, and "
                     "quotes it, unless the source is copyrighted, or its licence could not "
                     "be established (unstated): then it carries the values and the locator, "
                     "and the words stay with their publisher."),
    Rule(name="a-source-says-its-authority", kind="source",
         expr="payload(self, 'authority', '') == 'maker' or payload(self, 'authority', '') == 'standard' "
              "or payload(self, 'authority', '') == 'research' "
              "or payload(self, 'authority', '') == 'editorial' or payload(self, 'authority', '') == 'none'",
         description="A source says who stands behind what it says: its maker, a standards body, "
                     "research, an edited publication, or no one."),
    Rule(name="a-clause-with-no-authority-is-verified", kind="clause",
         expr="payload(parent(self), 'authority', '') != 'none' "
              "or len(payload(self, 'verified', '')) > 0",
         description="What a source with no authority says (a person's tutorial) enters the "
                     "knowledge only confirmed by a check this knowledge already holds, and the "
                     "clause says which check, on what, with what result and when."),
    Rule(name="a-connector-rests-on-clauses", kind="connector",
         expr="len(linked(self, 'per')) > 0 and "
              "every(c, linked(self, 'per'), kind(c) == 'clause')",
         description="A connector links `per` to the clauses its limits come from."),
    Rule(name="a-joined-part-is-thick-enough-for-the-cut", kind="joint",
         expr="every(c, where(c, linked(self, 'uses'), kind(c) == 'connector'), "
              "every(p, where(p, linked(self, 'joins'), states(p, 'thickness')), "
              "param(p, 'thickness') >= param(c, 'min_thickness_' + payload(self, 'cut'))) "
              "and every(p, where(p, linked(self, 'joins'), not states(p, 'thickness') "
              "and payload(p, 'stock_thickness', '') != ''), "
              "solve('furniture/number', p, 'stock_thickness') * payload(p, 'sheets', 1) "
              ">= param(c, 'min_thickness_' + payload(self, 'cut'))) "
              "and every(p, where(p, linked(self, 'joins'), not states(p, 'thickness') "
              "and payload(p, 'stock_thickness', '') == ''), "
              "min(solve('furniture/side', p, 0), solve('furniture/side', p, 1), solve('furniture/side', p, 2)) "
              ">= param(c, 'min_thickness_' + payload(self, 'cut'))))",
         description="Every part a joint fastened by a connector joins is at least as thick as "
                     "its connector allows for the kind of cut the joint is (the connector's "
                     "min_thickness_<cut>). A part's thickness is its param thickness; else the stock "
                     "it is cut from (payload stock_thickness) times its sheets; else its box's smallest "
                     "side. A joint fastened otherwise (screws, a glue) is not judged by it."),
    Rule(name="a-joined-part-is-wide-enough", kind="joint",
         expr="every(c, where(c, linked(self, 'uses'), kind(c) == 'connector'), "
              "every(p, linked(self, 'joins'), param(p, 'width') >= param(c, 'min_width')))",
         description="Every part a joint fastened by a connector joins is at least as wide as its "
                     "connector allows."),
    Rule(name="a-joint-is-cut-with-a-tool-its-connector-takes", kind="joint",
         expr="every(c, where(c, linked(self, 'uses'), kind(c) == 'connector'), "
              "some(t, linked(c, 'needs'), some(m, linked(self, 'made_with'), m == t)))",
         description="A joint fastened by a connector names the tools it is cut with, and one of "
                     "them is a tool its connector's seat can be cut with."),
    Rule(name="a-joint-is-cut-at-its-connectors-setting", kind="joint",
         expr="every(c, linked(self, 'uses'), payload(c, 'setting', '') == '' "
              "or payload(self, 'setting', '') == payload(c, 'setting', ''))",
         description="When a connector's seat is cut at a machine setting, the joint says it "
                     "is cut at that setting."),
    Rule(name="a-part-with-cuts-is-cut-with-tools-that-rest-on-clauses", kind="part",
         expr="len(payload(self, 'cuts', '')) == 0 or (len(linked(self, 'made_with')) > 0 and "
              "every(t, linked(self, 'made_with'), len(linked(t, 'per')) > 0))",
         description="A part with cuts names the tools that cut them, and each of those tools "
                     "rests on clauses that say how it is used, so the instructions tell how "
                     "to make the cut and not only where it is."),
    Rule(name="a-machines-settings-are-points-of-its-model-and-rest-on-sources", kind="tool",
         expr="solve('furniture/unset_settings', self) == 0",
         description="A tool that states how a cut sets it (payload settings) states the way a part is fed "
                     "(feed) and the solid of its model it cuts with (cuts_with); each setting takes one "
                     "measure of a cut (depth or width, each taken by one), is a point of a face of its model "
                     "square to the feed, and writes its max, when it states one, over params of the tool that "
                     "rest on sources (furniture/unset_settings), so the instructions draw it at work on each "
                     "cut from its model, set to the cut's measures."),
    Rule(name="a-part-is-sawn-with-a-saw-that-states-its-cut", kind="part",
         expr="every(t, linked(self, 'sawn_with'), "
              "(states(t, 'kerf') or states(t, 'max_kerf')) and len(linked(t, 'per')) > 0)",
         description="Every saw a part is cut out with states the width it takes out (the "
                     "kerf of its blade, or the widest blade it takes) and rests on the clauses "
                     "it is read from, so the cutting sheet leaves between parts what that saw "
                     "removes and not a guess. A saw whose maker prints neither is measured, "
                     "and the measure stated on a saw of the design's own."),
    Rule(name="a-part-is-no-thicker-than-its-saw-cuts", kind="part",
         expr="every(t, where(t, linked(self, 'sawn_with'), states(self, 'thickness')), "
              "param(self, 'thickness') / payload(self, 'sheets', 1) <= param(t, 'max_cut_depth')) "
              "and every(t, where(t, linked(self, 'sawn_with'), not states(self, 'thickness') "
              "and payload(self, 'stock_thickness', '') != ''), "
              "solve('furniture/number', self, 'stock_thickness') <= param(t, 'max_cut_depth')) "
              "and every(t, where(t, linked(self, 'sawn_with'), not states(self, 'thickness') "
              "and payload(self, 'stock_thickness', '') == ''), "
              "min(solve('furniture/side', self, 0), solve('furniture/side', self, 1), "
              "solve('furniture/side', self, 2)) / payload(self, 'sheets', 1) <= param(t, 'max_cut_depth'))",
         description="Each sheet of a part is no thicker than every saw it is cut out with cuts "
                     "through at 90°, as that saw's maker states it. A sheet is the part's param "
                     "thickness over the sheets glued into it; else the stock it is cut from (payload "
                     "stock_thickness); else its box's smallest side over its sheets. A saw whose maker "
                     "states no depth leaves the check absent, not passed."),
    Rule(name="a-part-is-no-narrower-than-its-saw-cuts", kind="part",
         expr="solve('furniture/narrow_margin', self) >= 0",
         description="A part is no narrower than the narrowest part every saw it is cut out with "
                     "cuts (a shop's cutting service's min_part_width; furniture/narrow_margin)."),
    Rule(name="a-parts-stock-is-as-thick-as-one-of-its-sides", kind="part",
         expr="solve('furniture/off_stock', self) <= 0.05",
         description="A part that states the stock it is cut from (payload stock_thickness) has a side "
                     "that thick, its sheets times it when glued up, within 0.05 mm, half the tenth of a "
                     "millimetre the documents print a size to (furniture/off_stock: how far its nearest "
                     "side is): the cutting sheet lays it on that stock, its face its two other sides."),
    Rule(name="a-part-is-cut-by-a-saw-that-cuts-its-material", kind="part",
         expr="every(t, linked(self, 'sawn_with'), every(m, linked(t, 'refuses'), "
              "every(u, linked(self, 'uses'), m != u)))",
         description="No saw a part is cut out with refuses the material it is made of (a shop's "
                     "cutting service that does not cut a kind of board)."),
    Rule(name="a-step-closes-each-joint-the-way-its-connector-engages", kind="piece",
         expr="solve('furniture/misfit_closings', self) == 0",
         description="In the piece's assembly steps, every part brought in to close a joint whose "
                     "connector engages square comes straight at the face its parts meet on, "
                     "from its own side of it: never slid along that face, nor brought from the "
                     "far side, which would mean spreading or twisting the parts already in "
                     "place (furniture/misfit_closings). A connector that does not say how it "
                     "engages leaves the check absent."),
    Rule(name="a-requirement-rests-on-clauses", kind="requirement",
         expr="len(linked(self, 'per')) > 0 and "
              "every(c, linked(self, 'per'), kind(c) == 'clause')",
         description="A requirement links `per` to the clauses it rests on, and each is a "
                     "clause in the tree; a target a design sets itself still names the "
                     "clause that makes it a sensible measure."),
    Rule(name="a-material-rests-on-clauses", kind="material",
         expr="len(linked(self, 'per')) > 0 and "
              "every(c, linked(self, 'per'), kind(c) == 'clause')",
         description="A material links `per` to the clauses its properties come from."),
    Rule(name="a-load-acts-on-a-part", kind="load",
         expr="len(linked(self, 'on')) > 0 and "
              "every(p, linked(self, 'on'), kind(p) == 'part')",
         description="A load names the part it acts on."),
    Rule(name="a-piece-is-held-to-what-applies-to-it", kind="piece",
         expr="solve('furniture/unheld', self) == 0",
         description="A piece in a requirement's scope (its category, and every min_<x> "
                     "threshold reached) links to that requirement, so the check that "
                     "requirement asks for is run."),
    Rule(name="a-piece-stands-in-its-stability-cases", kind="piece",
         expr="solve('furniture/tipping_cases', self) == 0",
         description="Under every overturning requirement a piece links as stability_case, "
                     "the static moment about its front edge keeps it standing. A prediction "
                     "of the physical test the requirement describes, not a substitute for it."),
    Rule(name="a-piece-takes-its-sideways-load", kind="piece",
         expr="every(r, linked(self, 'sideways_case'), "
              "solve('furniture/sideways_margin', self, r) >= 0)",
         description="Under every sideways requirement a piece links as sideways_case, the "
                     "panels it is braced_by carry the side force: the connectors along each "
                     "panel's top edge take the force in shear, those along each side edge "
                     "take it in pull-out and the force times the panel's height over its "
                     "width in shear, each connector good for its strength in the weaker "
                     "joined material, no bearing credited "
                     "(furniture/sideways_margin). A piece with no such panel is not judged "
                     "to stand: its joints would have to resist bending, and no source here "
                     "rates that."),
    Rule(name="a-beam-sags-within-its-limit", kind="part",
         expr="every(r, linked(self, 'sag_limit'), solve('furniture/deflection', self) "
              "<= param(self, 'initial_share_of_longtime') * param(r, 'limit'))",
         description="Wood Handbook Equation (9-2) with (9-3) and (9-4), through "
                     "furniture/deflection: the initial deflection of a part under its own "
                     "weight and the loads on it is at most the share of each sag_limit's "
                     "longtime limit that creep leaves (Chapter 9, Creep Deflections)."),
    Rule(name="a-beam-is-strong-enough", kind="part",
         expr="every(c, linked(self, 'bends_as'), "
              "param(c, 'km') * 9.80665 * (solve('furniture/mass', self) "
              "+ sum(params_of(backlinked(self, 'on'), 'mass'))) * param(self, 'span') * 6 "
              "/ (param(self, 'depth') * param(self, 'thickness') * param(self, 'thickness')) "
              "<= param(self, 'design_bending_stress'))",
         description="Wood Handbook Equation (9-13): the largest bending stress M/S in a part, "
                     "M = km W L for its Table 9-1 case and S = b h^2/6, under its own weight "
                     "and the loads on it, is at most its material's design bending stress "
                     "(the near-minimum modulus of rupture over the factor for duration of "
                     "load and safety). W in N, lengths in mm, stresses in MPa."),
    Rule(name="a-part-bends-the-way-its-material-was-tested", kind="part",
         expr="every(c, linked(self, 'bends_as'), every(m, linked(self, 'uses'), "
              "payload(self, 'span_along', '') == payload(m, 'measured_along', 'unstated')))",
         description="A part that bends spans the way its material's bending values were "
                     "measured (along the grain for solid wood, face grain along the span for "
                     "plywood). A material whose source does not say which way it was bent "
                     "(measured_along: unstated) judges no part's bending."),
    Rule(name="a-moving-part-stays-where-its-equation-holds", kind="part",
         expr="every(c, linked(self, 'moves_in'), "
              "len(linked(self, 'moves_per')) == 1 and "
              "solve('furniture/emc', c, 'min') >= sum(params_of(linked(self, 'moves_per'), 'mc_min')) "
              "and solve('furniture/emc', c, 'max') <= sum(params_of(linked(self, 'moves_per'), 'mc_max')))",
         description="The movement equation a part is judged by holds over a range of moisture "
                     "content (Wood Handbook Eq. 13-3: 6% to 14%); in a climate that takes the "
                     "wood outside it, the movement it predicts is not to be trusted, and this "
                     "says so instead of answering."),
    Rule(name="a-moving-part-has-room-to-move", kind="part",
         expr="every(c, linked(self, 'moves_in'), "
              "param(self, payload(self, 'across_grain')) "
              "* param(self, payload(self, 'dimensional_change')) "
              "* (solve('furniture/emc', c, 'max') - solve('furniture/emc', c, 'min')) "
              "<= param(self, 'clearance'))",
         description="Wood Handbook Eq. 13-3: across the grain a part changes by its width times "
                     "its material's dimensional change coefficient times the change in moisture "
                     "content between the driest and dampest air of its climate (Eq. 4-5); its "
                     "clearance takes at least that."),
]

SOLVERS = [SolverDef(name=name, native=True, reads=[""],
                     description=(fn.__doc__ or "").strip().split("\n\n")[0])
           for name, fn in natives.NATIVES.items()]


# --- examples: the knowledge base itself, and two designs that pass ---------------------

def _target(value: float, unit: str, note: str) -> Quantity:
    return Quantity(value=value, unit=unit, provenance="design-target", grounded=False, note=note)


def _chest(links: dict | None = None) -> Node:
    """A low chest of one drawer, in scope of the clothing-storage-unit requirements."""
    drawer = Node(id="drawer", kind="part",
                  params={"mass": _target(5, "kg", "drawer box and front"),
                          "storage_volume": _target(60e6, "mm3", "inside the drawer")},
                  payload={"extends": 350, "shape": {"op": "box", "size": [900, 450, 200]},
                           "transform": {"translate": [50, 0, 300]}})
    return Node(id="chest", kind="piece", payload={"category": "clothing-storage-unit"},
                params={"storage_volume": _target(100e6, "mm3", "the drawer and the cupboard")},
                links=links if links is not None else {"stability_case": [
                    f"{REQUIREMENTS}/csu-simulated-clothing-load",
                    f"{REQUIREMENTS}/csu-carpet-child-weight"]},
                children=[Node(id="carcass", kind="part",
                               params={"mass": _target(60, "kg", "carcass, top and back")},
                               payload={"shape": {"op": "box", "size": [1000, 500, 800]}}),
                          drawer])


def _shelf(limit_mm: float, books_kg: float = 30, span_along: str = "grain") -> list[Node]:
    """A bookshelf's oak shelf, 800 mm between supports, with 30 kg of books on it."""
    sag = Node(id="bookshelf-sag", kind="requirement",
               name="The shelf sags at most this much under its books, over the years",
               payload={"measure": "longtime_sag"},
               params={"limit": _target(limit_mm, "mm", "a target the design sets")},
               links={"per": [f"{WOOD_HANDBOOK}/creep-chapter-9"]})
    shelf = Node(id="shelf", kind="part",
                 params={"span": _target(800, "mm", "between the sides"),
                         "depth": _target(250, "mm", "front to back"),
                         "thickness": _target(19, "mm", "board thickness")},
                 payload={"shape": {"op": "box", "size": ["span", "depth", "thickness"]},
                          "shear_modulus": "shear_modulus_lr", "span_along": span_along},
                 links={"uses": ["materials/oak-northern-red"],
                        "bends_as": [f"{WOOD_HANDBOOK}/table-9-1-uniform-simply-supported"],
                        "sag_limit": [f"{REQUIREMENTS}/bookshelf-sag"]})
    books = Node(id="books", kind="load", params={"mass": _target(books_kg, "kg", "a row of books")},
                 payload={"distribution": "uniform"}, links={"on": ["pieces/bookshelf/shelf"]})
    return [sag, Node(id="bookshelf", kind="piece", children=[shelf, books])]


def _cabinet(clearance_mm: float, rh_max: float) -> list[Node]:
    """A wall cabinet's oak back panel, 400 mm across the grain, floating in a groove, in a
    room between 30% and `rh_max` relative humidity at 20 °C."""
    room = Node(id="living-room", kind="climate",
                params={"temperature": _target(20, "degC", "heated room"),
                        "rh_min": _target(0.30, "", "dry winter"),
                        "rh_max": _target(rh_max, "", "damp summer")},
                links={"emc_per": [f"{WOOD_HANDBOOK}/emc-4-5"]})
    panel = Node(id="back-panel", kind="part",
                 params={"width": _target(400, "mm", "across the grain"),
                         "clearance": _target(clearance_mm, "mm", "room left in the groove")},
                 payload={"shape": {"op": "box", "size": ["width", 6, 300]},
                          "across_grain": "width",
                          "dimensional_change": "dimensional_change_tangential"},
                 links={"uses": ["materials/oak-northern-red"],
                        "moves_in": ["climates/living-room"],
                        "moves_per": [f"{WOOD_HANDBOOK}/dimensional-change-13-3"]})
    return [Node(id="climates", kind="", children=[room]),
            Node(id="cabinet", kind="piece", children=[
                Node(id="back", kind="assembly", name="Back", children=[panel])])]


def _joinery(*, thickness: float = 18, width: float = 300, tool: str = "tools/groove-cutter",
             setting: str = "S-1", cited: bool = True, fence_at: tuple = (0, 100, 870)) -> tuple[Node, list[Node], Node]:
    """An invented maker's catalogue (copyrighted: cited, not quoted), the connector and the
    tool it describes, and a box whose two sides it joins at the corner, surface cut."""
    catalogue = Node(id="example-catalogue", kind="source", name="An example maker's catalogue",
                     payload={"publisher": "an example maker", "licence": "copyrighted",
                              "authority": "maker",
                              "url": "https://example.com/connector"},
                     children=[Node(id="technical-data", kind="clause",
                                    payload={"locator": "technical data table"},
                                    params={"min_thickness_surface": Quantity(
                                        value=15, unit="mm", provenance="published"),
                                            "min_width": Quantity(value=75, unit="mm",
                                                                  provenance="published"),
                                            "shear_birch-yellow": Quantity(
                                        value=600, unit="N", provenance="published"),
                                            "pull_out_birch-yellow": Quantity(
                                        value=1000, unit="N", provenance="published"),
                                            "moment_opening_birch-yellow": Quantity(
                                        value=5000, unit="N mm", provenance="published"),
                                            "moment_closing_birch-yellow": Quantity(
                                        value=5000, unit="N mm", provenance="published"),
                                            "length": Quantity(value=60, unit="mm",
                                                               provenance="published"),
                                            "thickness": Quantity(value=8, unit="mm",
                                                                  provenance="published")})])
    per = ["sources/example-catalogue/technical-data"] if cited else []
    connector = Node(id="example-connector", kind="connector",
                     payload={"maker": "an example maker", "setting": "S-1", "engages": "square"},
                     params={"min_thickness_surface": Quantity(
                                 value=15, unit="mm", provenance="derived",
                                 derived_from=["sources/example-catalogue/technical-data"]),
                             "min_width": Quantity(value=75, unit="mm", provenance="derived",
                                                   derived_from=["sources/example-catalogue/technical-data"]),
                             "shear_birch-yellow": Quantity(
                                 value=600, unit="N", provenance="derived",
                                 derived_from=["sources/example-catalogue/technical-data"]),
                             "pull_out_birch-yellow": Quantity(
                                 value=1000, unit="N", provenance="derived",
                                 derived_from=["sources/example-catalogue/technical-data"]),
                             "moment_opening_birch-yellow": Quantity(
                                 value=5000, unit="N mm", provenance="derived",
                                 derived_from=["sources/example-catalogue/technical-data"]),
                             "moment_closing_birch-yellow": Quantity(
                                 value=5000, unit="N mm", provenance="derived",
                                 derived_from=["sources/example-catalogue/technical-data"]),
                             "length": Quantity(value=60, unit="mm", provenance="derived",
                                                derived_from=["sources/example-catalogue/technical-data"]),
                             "thickness": Quantity(value=8, unit="mm", provenance="derived",
                                                   derived_from=["sources/example-catalogue/technical-data"])},
                     links={"needs": ["tools/groove-cutter"], "per": per})
    saw_data = "sources/example-catalogue/saw-data"
    catalogue.children.append(Node(id="saw-data", kind="clause",
                                   payload={"locator": "the saw's technical data table"},
                                   params={"kerf": Quantity(value=2.2, unit="mm", provenance="published"),
                                           "max_cut_depth": Quantity(value=55, unit="mm",
                                                                     provenance="published")}))
    router_data = "sources/example-catalogue/router-data"
    catalogue.children.append(Node(id="router-data", kind="clause",
                                   payload={"locator": "the router table's technical data"},
                                   params={"cutter_reach": Quantity(value=60, unit="mm", provenance="published")}))
    shop_rules = "sources/example-catalogue/cutting-service"
    catalogue.children.append(Node(id="cutting-service", kind="clause",
                                   payload={"locator": "the cutting service's rules"},
                                   params={"min_part_width": Quantity(value=350, unit="mm",
                                                                      provenance="published")}))
    tools = [Node(id="groove-cutter", kind="tool", payload={"maker": "an example maker"}),
             Node(id="drill", kind="tool", payload={"maker": "any"}),
             Node(id="example-saw", kind="tool", name="Example plunge saw",
                  payload={"maker": "an example maker", "saw_kind": "plunge saw",
                           "does": "saws a part out of its board along a rail"},
                  params={"kerf": Quantity(value=2.2, unit="mm", provenance="derived",
                                           derived_from=[f"{saw_data}/kerf"]),
                          "max_cut_depth": Quantity(value=55, unit="mm", provenance="derived",
                                                    derived_from=[f"{saw_data}/max_cut_depth"])},
                  links={"per": [saw_data]}),
             Node(id="example-shop", kind="tool", name="Example shop's cutting service",
                  payload={"maker": "an example shop", "saw_kind": "panel saw",
                           "does": "cuts the boards it sells to the customer's sizes"},
                  params={"min_part_width": Quantity(value=350, unit="mm", provenance="derived",
                                                     derived_from=[f"{shop_rules}/min_part_width"])},
                  links={"per": [shop_rules], "refuses": ["materials/birch-yellow"]}),
             # a machine that states how a cut sets it: the cutter's height above its table and its fence
             Node(id="example-router-table", kind="tool", name="Example router table",
                  payload={"maker": "an example maker", "does": "cuts rebates along a part's edge",
                           "model": {"parts": [{"op": "box", "lo": [-300, -200, 800], "hi": [300, 200, 840]},
                                               {"id": "cutter", "op": "cyl", "at": [0, 0, 780], "axis": "z",
                                                "h": 80, "r": 15},
                                               {"op": "box", "lo": [-300, 100, 840], "hi": [300, 130, 900],
                                                "dark": True}]},
                           "settings": [{"at": [0, 0, 840], "takes": "depth", "max": "cutter_reach"},
                                        {"at": list(fence_at), "takes": "width"}],
                           "feed": [-1, 0, 0], "cuts_with": "cutter"},
                  params={"cutter_reach": Quantity(value=60, unit="mm", provenance="derived",
                                                   derived_from=[f"{router_data}/cutter_reach"])},
                  links={"per": [router_data]})]

    def side(id_: str) -> Node:
        return Node(id=id_, kind="part", links={"uses": ["materials/birch-yellow"]},
                    params={"width": _target(width, "mm", ""), "thickness": _target(thickness, "mm", "")},
                    payload={"shape": {"op": "box", "size": ["thickness", "width", 400]}})
    joint = Node(id="corner", kind="joint", payload={"cut": "surface", "setting": setting},
                 params={"count": _target(2, "", "two connectors")},
                 links={"joins": ["pieces/box/left", "pieces/box/top"],
                        "uses": ["connectors/example-connector"], "made_with": [tool]})
    box = Node(id="box", kind="piece", children=[side("left"), side("top"), joint])
    return catalogue, [Node(id="connectors", kind="", children=[connector]),
                       Node(id="tools", kind="", children=tools)], box


SEAT_STEPS = [
    {"add": ["left", "back"], "direction": {"back": "right"}, "joints": ["back-left"],
     "text": "Push the back onto the left side."},
    {"add": ["right"], "direction": {"right": "right"}, "joints": ["back-right"],
     "text": "Push the right side onto the back."},
    {"add": ["top"], "direction": {"top": "up"}, "joints": ["back-top"],
     "text": "Lower the top onto the sides and the back."}]
SEAT_BACK_SLID_IN = [
    {"add": ["left", "right", "top"], "text": "Stand the sides up under the top."},
    {"add": ["back"], "direction": {"back": "front"}, "joints": ["back-left", "back-right", "back-top"],
     "text": "Slide the back in from the front."}]


def _seat(back_count: float = 4, steps: list[dict] | None = None) -> Node:
    """A bench of yellow birch boards on the example maker's connectors: two sides, a top
    and a back panel joined to the top and to each side, held to the light sidethrust, and
    put together in `steps` (by default each part pushed square onto its connectors)."""
    def board(id_: str, size: list, at: list) -> Node:
        return Node(id=id_, kind="part", links={"uses": ["materials/birch-yellow"]},
                    params={"thickness": _target(20, "mm", ""), "width": _target(300, "mm", "")},
                    payload={"shape": {"op": "box", "size": size}, "transform": {"translate": at}})

    def joint(id_: str, other: str, count: float) -> Node:
        return Node(id=id_, kind="joint", payload={"cut": "surface", "setting": "S-1"},
                    params={"count": _target(count, "", "connectors in the joint")},
                    links={"joins": ["pieces/bench/back", f"pieces/bench/{other}"],
                           "uses": ["connectors/example-connector"],
                           "made_with": ["tools/groove-cutter"]})
    return Node(id="bench", kind="piece",
                payload={"category": "seating", "steps": SEAT_STEPS if steps is None else steps},
                links={"sideways_case": [f"{REQUIREMENTS}/seating-sidethrust-light"],
                       "braced_by": ["pieces/bench/back"]},
                children=[board("left", [20, 300, 450], [0, 0, 0]),
                          board("right", [20, 300, 450], [980, 0, 0]),
                          board("top", [1000, 300, 20], [0, 0, 450]),
                          board("back", [960, 20, 350], [20, 280, 100]),
                          joint("back-top", "top", back_count), joint("back-left", "left", 2),
                          joint("back-right", "right", 2)])


def _notched(cut_with: str, sawn_with: str = "tools/example-saw", thickness: float = 18,
             stock: float | None = None) -> Node:
    """A bench's side standing against a wall, cut out of its board with `sawn_with` and notched
    at its bottom back corner for the skirting board with `cut_with`."""
    side = Node(id="side", kind="part", links={"uses": ["materials/birch-yellow"],
                                               "made_with": [cut_with], "sawn_with": [sawn_with]},
                params={"thickness": _target(thickness, "mm", "the board's"),
                        "skirting_height": _target(115, "mm", "the skirting's height, and room"),
                        "skirting_depth": _target(25, "mm", "the skirting's depth, and room")},
                payload={"shape": {"op": "box", "size": [18, 300, 450]},
                         "cuts": [{"at": [0, "300 - skirting_depth", 0],
                                   "size": [18, "skirting_depth", "skirting_height"]}],
                         **({"stock_thickness": stock} if stock is not None else {})})
    return Node(id="bench-side", kind="piece", children=[side])


def _world(*, chest: Node | None = None, sag_limit: float = 4.0, clearance: float = 8.0,
           rh_max: float = 0.65, books_kg: float = 30, span_along: str = "grain",
           back_count: float = 4, cut_with: str = "tools/crosscut-saw",
           sawn_with: str = "tools/example-saw", side_thickness: float = 18,
           side_stock: float | None = None, seat_steps: list[dict] | None = None, **joinery) -> list[Node]:
    kb = knowledge()
    sag, bookshelf = _shelf(sag_limit, books_kg, span_along)
    kb[2].children.append(sag)
    climates, cabinet = _cabinet(clearance, rh_max)
    catalogue, hardware, box = _joinery(**joinery)
    kb[0].children.append(catalogue)
    return merge(kb, hardware) + [climates, Node(id="pieces", kind="", children=[
        chest or _chest(), bookshelf, cabinet, box, _seat(back_count, seat_steps),
        _notched(cut_with, sawn_with, side_thickness, side_stock)])]


_UNQUOTED = Node(id="sources", kind="", children=[
    Node(id="somewhere", kind="source", children=[
        Node(id="said", kind="clause", payload={"locator": "p. 1"})])])

_UNSAID = Node(id="sources", kind="", children=[
    Node(id="somewhere", kind="source", payload={"licence": "copyrighted"})])

_UNVERIFIED = Node(id="sources", kind="", children=[
    Node(id="a-video", kind="source", payload={"licence": "copyrighted", "authority": "none"}, children=[
        Node(id="trick", kind="clause", payload={"locator": "at 2:10"})])])

_STALE = Node(id="guidance", kind="", children=[
    Node(id="a-saw-that-left", kind="guidance", name="The saw the shop lends",
         payload={"text": "Cut with tools/the-shops-saw."}, links={"about": ["tools/the-shops-saw"]})])

def _counter_examples() -> list[CounterExample]:
    return [
        CounterExample(rule="a-guidance-speaks-of-what-exists", nodes=[_STALE],
                       because="a guidance sending people to a tool the package no longer holds"),
        CounterExample(rule="a-source-says-its-authority", nodes=[_UNSAID],
                       because="a source that does not say who stands behind it cannot be weighed"),
        CounterExample(rule="a-clause-with-no-authority-is-verified", nodes=[_UNVERIFIED],
                       because="a trick from a person's video, taken in unchecked, would be followed "
                               "as if its maker had said it"),
        CounterExample(rule="a-clause-quotes-its-source", nodes=[_UNQUOTED],
                       because="a clause with no quote states nothing anyone can check"),
        CounterExample(rule="a-part-with-cuts-is-cut-with-tools-that-rest-on-clauses",
                       nodes=_world(cut_with="tools/drill"),
                       because="a notch said to be cut with a drill no clause says how to use: the "
                               "instructions could say where the notch is, not how to make it"),
        CounterExample(rule="a-machines-settings-are-points-of-its-model-and-rest-on-sources",
                       nodes=_world(fence_at=(0, 50, 870)),
                       because="a router table whose fence setting is a point 50 mm in front of its fence, in "
                               "the air: the board could not be drawn bearing on it"),
        CounterExample(rule="a-part-is-sawn-with-a-saw-that-states-its-cut",
                       nodes=_world(sawn_with="tools/drill"),
                       because="a side said to be cut out with a tool that states no cut: the cutting "
                               "sheet would leave a guess between the parts"),
        CounterExample(rule="a-part-is-no-narrower-than-its-saw-cuts",
                       nodes=_world(sawn_with="tools/example-shop"),
                       because="a side 300 mm wide, cut by a shop that cuts nothing narrower than 350"),
        CounterExample(rule="a-parts-stock-is-as-thick-as-one-of-its-sides", nodes=_world(side_stock=22),
                       because="a side 18 x 300 x 450 said to be cut from 22 mm stock: no side of it is 22, "
                               "so no board of the cutting sheet is the one it comes from"),
        CounterExample(rule="a-part-is-cut-by-a-saw-that-cuts-its-material",
                       nodes=_world(sawn_with="tools/example-shop"),
                       because="a birch side handed to a shop that does not cut birch"),
        CounterExample(rule="a-part-is-no-thicker-than-its-saw-cuts",
                       nodes=_world(side_thickness=60),
                       because="a 60 mm side cut out with a saw that cuts through 55"),
        CounterExample(rule="a-step-closes-each-joint-the-way-its-connector-engages",
                       nodes=_world(seat_steps=SEAT_BACK_SLID_IN),
                       because="a back slid in from the front between two sides and under a top "
                               "already up: its connectors engage square, so it would have to be "
                               "forced along every face it meets"),
        CounterExample(rule="a-requirement-rests-on-clauses",
                       nodes=[Node(id="requirements", kind="", children=[
                           Node(id="a-wish", kind="requirement", payload={"measure": "overturning"})])],
                       because="a requirement that rests on no clause is an opinion"),
        CounterExample(rule="a-material-rests-on-clauses",
                       nodes=[Node(id="materials", kind="", children=[
                           Node(id="mystery-wood", kind="material",
                                params={"density": _target(600, "kg/m3", "a guess")})])],
                       because="a material whose properties come from nowhere"),
        CounterExample(rule="a-load-acts-on-a-part",
                       nodes=[Node(id="pieces", kind="", children=[
                           Node(id="books", kind="load", params={"mass": _target(30, "kg", "")})])],
                       because="a load on nothing is counted nowhere"),
        CounterExample(rule="a-piece-is-held-to-what-applies-to-it",
                       nodes=_world(chest=_chest(links={})),
                       because="a chest in the clothing-storage-unit scope that links to neither "
                               "stability test, so neither is run"),
        CounterExample(rule="a-piece-stands-in-its-stability-cases",
                       nodes=_world(chest=Node(**{**_chest().model_dump(), "children": [
                           Node(id="carcass", kind="part",
                                params={"mass": _target(15, "kg", "a light carcass")},
                                payload={"shape": {"op": "box", "size": [1000, 400, 1200]}}),
                           Node(id="drawer", kind="part",
                                params={"mass": _target(5, "kg", ""),
                                        "storage_volume": _target(60e6, "mm3", "")},
                                payload={"extends": 380,
                                         "shape": {"op": "box", "size": [900, 380, 200]},
                                         "transform": {"translate": [50, 0, 1000]}})]})),
                       because="a light, tall chest whose top drawer, open, carries 60 pounds "
                               "well in front of its feet: it tips"),
        CounterExample(rule="a-beam-sags-within-its-limit", nodes=_world(sag_limit=1.0),
                       because="the oak shelf deflects about 1.1 mm at once, more than two-thirds "
                               "of a 1 mm longtime limit"),
        CounterExample(rule="a-piece-takes-its-sideways-load", nodes=_world(back_count=1),
                       because="one connector along the back's top edge, good for 600 N in "
                               "birch, takes the whole 890 N of the light sidethrust"),
        CounterExample(rule="a-beam-is-strong-enough", nodes=_world(books_kg=600),
                       because="600 kg on the oak shelf bends it to about 39 MPa, past oak's design "
                               "stress of about 34.7"),
        CounterExample(rule="a-part-bends-the-way-its-material-was-tested",
                       nodes=_world(span_along="across the grain"),
                       because="a board spanning across its grain, judged with values measured "
                               "along it"),
        CounterExample(rule="a-moving-part-stays-where-its-equation-holds", nodes=_world(rh_max=0.90),
                       because="at 90% relative humidity oak settles near 20.5% moisture, beyond the "
                               "14% where the movement equation holds"),
        CounterExample(rule="a-moving-part-has-room-to-move", nodes=_world(clearance=4.0),
                       because="400 mm of flat-sawn oak moves about 7.1 mm between 30% and 65% "
                               "humidity, and the groove leaves it 4"),
        CounterExample(rule="a-connector-rests-on-clauses", nodes=_world(cited=False),
                       because="a connector whose limits come from no clause"),
        CounterExample(rule="a-joined-part-is-thick-enough-for-the-cut", nodes=_world(thickness=12),
                       because="12 mm sides joined with a surface cut that needs 15"),
        CounterExample(rule="a-joined-part-is-wide-enough", nodes=_world(width=60),
                       because="60 mm wide sides, where the connector needs 75"),
        CounterExample(rule="a-joint-is-cut-with-a-tool-its-connector-takes",
                       nodes=_world(tool="tools/drill"),
                       because="a joint cut with a drill, for a connector whose seat only the "
                               "groove cutter makes"),
        CounterExample(rule="a-joint-is-cut-at-its-connectors-setting", nodes=_world(setting="S-2"),
                       because="the seat cut at the wrong machine setting"),
    ]


REPOSITORY = "https://github.com/xag/furniture-design"


def written_at(name: str) -> str:
    """Where a rule or a calculation of furniture@ or furniture-standards@ is written, as
    'furniture_design/<file>.py:<line>' in REPOSITORY; '' for a name neither defines. A reader
    whose rule holds a piece back for a reason its description does not give reads it there."""
    import inspect
    from pathlib import Path

    from . import standards
    fn = natives.NATIVES.get(name) or standards.NATIVES.get(name)
    if fn is not None:
        return f"furniture_design/{Path(inspect.getsourcefile(fn)).name}:{inspect.getsourcelines(fn)[1]}"
    said = f'Rule(name="{name}"'
    for f in sorted(Path(__file__).parent.glob("*.py")):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if said in line:
                return f"furniture_design/{f.name}:{i}"
    return ""


VERSION = "0.47.0"


def make_package() -> Package:
    """The package, made anew with examples of its own that the module does not keep (PACKAGE keeps
    the one made first): a reader that wants only its digest lets all of it go."""
    return Package(
        name="furniture-design",
        version=VERSION,
        description=(
            "Furniture designs and the published knowledge they are judged against. Kinds: "
            "source and clause (a publication and its verbatim, located statements, with the "
            "quantities they state), material (properties derived from clauses), requirement "
            "(a demand resting on clauses, with its limits and test conditions), piece, assembly, part and "
            "load; guidance (what whoever designs with a package is told before reading its nodes, which a "
            "reader gives its assistant and never writes itself). Rules: every clause quotes its source; requirements and materials rest on "
            "clauses; a piece in a requirement's scope is held to it; a piece stands in its "
            "stability cases (furniture/tipping_cases); a part bends within its longtime sag "
            "limit (Wood Handbook Eq. 9-2 to 9-4 and its creep guidance, furniture/deflection, with no shear term for a panel whose modulus was measured on the panel); a part is strong enough (Eq. 9-13 against the near-minimum modulus of rupture over the Handbook's factor for 10-year duration of load and safety); a part bends the way its material's values were measured; a seat carries the light-service sidethrust of GSA's FNAE-80-214A through a panel in the push's plane (furniture/sideways_margin); a part that swells and "
            "shrinks with the air has room to (Eq. 13-3, the moisture content of its climate from "
            "Eq. 4-5, kind climate), and is judged only where that equation holds; a joint is cut with a tool its connector takes, at its setting, in parts thick and wide enough for it (kinds tool, connector, joint; a maker's products are data in a package of their own); a part with cuts is cut with tools that rest on clauses saying how they are used; a part is cut out of its board with saws that state, from their makers' clauses, the width they take out (which the cutting sheet leaves between parts) and that cut through each of its sheets, and no narrower than or of a material its saws refuse (a shop's cutting service's rules, furniture/narrow_margin); a part that states the stock it is cut from has a side that thick (furniture/off_stock); an assembly step brings each part in square to the face of every joint it closes whose connector engages square, never sliding it along that face (furniture/misfit_closings); a machine that states how a cut sets it states each setting as a point of its model taking a cut's depth or width, its feed and the solid it cuts with, any most it is set to resting on its maker's clauses (furniture/unset_settings). The rules carry no "
            "number a source states: limits and properties are read from the knowledge base. "
            "Every published shelf and beam deflection limit found is a clause a design chooses its own "
            "sag limit from; none is a requirement every part is held to."),
        publisher="xag/furniture-design",
        vocabulary=VOCABULARY,
        rules=RULES,
        solvers=SOLVERS,
        examples=_world(),
        counter_examples=_counter_examples(),
    )


_MAKERS = {"EXAMPLES": _world, "COUNTER_EXAMPLES": _counter_examples, "PACKAGE": make_package}


def _made(name: str):
    value = globals().get(name)
    if value is None:
        value = globals()[name] = _MAKERS[name]()
    return value


def __getattr__(name: str):
    """PACKAGE, EXAMPLES and COUNTER_EXAMPLES are made the first time one is asked for: the
    examples are the whole knowledge base several times over, and a reader that judges a tree
    needs only VOCABULARY, RULES, SOLVERS and VERSION."""
    if name in _MAKERS:
        return _made(name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
