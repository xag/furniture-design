"""What the furniture/* calculations must answer, on cases checkable by hand.

The spec lives beside the implementation, as geometry@'s does: these are host code, and a
proof travelling in the package could be softened by whoever republished it. quern's
publish gate runs every case, and refuses a calculation whose cases all expect one answer.

The world: a carcass 1000 wide, 500 deep, 800 tall, 40 kg, standing on the floor with its
front at y = 0; a drawer 900 x 450 x 200 at height 500, 5 kg, opening 400 mm. Masses are
given as params so the arithmetic below needs no density.
"""

from __future__ import annotations

from quern.provenance import Quantity
from quern.tree import Demonstration, Node

G = 9.80665


def _kg(v: float) -> Quantity:
    return Quantity(value=v, unit="kg", provenance="design-target", grounded=False)


def chest(extends: float = 400, drawer_volume: float | None = None,
          storage_volume: float | None = None) -> Node:
    drawer = Node(id="drawer", kind="part", params={"mass": _kg(5)},
                  payload={"extends": extends,
                           "shape": {"op": "box", "size": [900, 450, 200]},
                           "transform": {"translate": [50, 0, 500]}})
    if drawer_volume is not None:
        drawer.params["storage_volume"] = Quantity(value=drawer_volume, unit="mm3",
                                                   provenance="design-target", grounded=False)
    piece = Node(id="chest", kind="piece", payload={"category": "clothing-storage-unit"},
                 children=[Node(id="carcass", kind="part", params={"mass": _kg(40)},
                                payload={"shape": {"op": "box", "size": [1000, 500, 800]}}),
                           drawer])
    if storage_volume is not None:
        piece.params["storage_volume"] = Quantity(value=storage_volume, unit="mm3",
                                                  provenance="design-target", grounded=False)
    return piece


def case(id_: str, **params: float) -> Node:
    units = {"tilt_block": "mm", "point_mass": "kg", "fill_density": "kg/m3", "fill_share": "",
             "min_height": "mm", "min_mass": "kg", "min_storage_volume": "mm3"}
    return Node(id=id_, kind="requirement",
                payload={"measure": "overturning", "scope": {"category": "clothing-storage-unit"}},
                params={k: Quantity(value=v, unit=units[k], provenance="published", grounded=True)
                        for k, v in params.items()})


def reqs(*cases: Node) -> Node:
    return Node(id="requirements", kind="", children=list(cases))


OAK = Node(id="materials", kind="", children=[
    Node(id="oak", kind="material",
         params={"density": Quantity(value=700, unit="kg/m3", provenance="published")})])
BOARD = Node(id="board", kind="piece", children=[
    Node(id="top", kind="part", links={"uses": ["materials/oak"]},
         payload={"shape": {"op": "box", "size": [1000, 100, 10]}})])
UNWEIGHED = Node(id="board", kind="piece", children=[
    Node(id="top", kind="part", payload={"shape": {"op": "box", "size": [1000, 100, 10]}})])


def climate(temperature: float, rh_min: float, rh_max: float, linked: bool = True) -> list[Node]:
    """The Wood Handbook as a source, and one climate under climates/."""
    from .knowledge import wood_handbook

    def q(v: float, unit: str = "") -> Quantity:
        return Quantity(value=v, unit=unit, provenance="design-target", grounded=False)
    c = Node(id="room", kind="climate",
             params={"temperature": q(temperature, "degC"), "rh_min": q(rh_min), "rh_max": q(rh_max)},
             links={"emc_per": ["sources/wood-handbook/emc-4-5"]} if linked else {})
    return [Node(id="sources", kind="", children=[wood_handbook()]),
            Node(id="climates", kind="", children=[c])]


def d(contract: str, nodes: list[Node], args: list, because: str, **expect) -> Demonstration:
    return Demonstration(contract=f"furniture/{contract}", nodes=nodes, args=args,
                         because=because, **expect)


# The chest, every drawer open: the carcass's centre is 250 behind the front edge; the
# drawer's centre is at y = 225 - 400 = -175; a point load on the open drawer's front top
# edge is at y = -400, z = 700.
STANDING = 40 * 250 + 5 * -175

def beam(modulus: str = "true", shear: str | None = "shear_modulus_lr", cases: int = 1,
         load: float = 10) -> list[Node]:
    """A 1000 mm board, 100 deep and 10 thick, weightless (mass 0), simply supported, with
    `load` kg spread on it; its material has E 10,000 MPa and G 700 MPa."""
    def q(v: float, unit: str = "") -> Quantity:
        return Quantity(value=v, unit=unit, provenance="design-target", grounded=False)
    case = Node(id="uniform", kind="clause", params={"kb": q(5 / 384), "ks": q(1 / 8)})
    wood = Node(id="wood", kind="material", payload={"modulus": modulus},
                params={"modulus_of_elasticity": q(10_000, "MPa"),
                        "shear_modulus_lr": q(700, "MPa")})
    board = Node(id="board", kind="part", links={"uses": ["materials/wood"],
                                                 "bends_as": ["cases/uniform"] * cases},
                 params={"mass": q(0, "kg"), "span": q(1000, "mm"), "depth": q(100, "mm"),
                         "thickness": q(10, "mm")},
                 payload={"shape": {"op": "box", "size": ["span", "depth", "thickness"]},
                          **({"shear_modulus": shear} if shear else {})})
    books = Node(id="books", kind="load", params={"mass": q(load, "kg")},
                 links={"on": ["shelf/board"]})
    return [Node(id="cases", kind="", children=[case]),
            Node(id="materials", kind="", children=[wood]),
            Node(id="shelf", kind="piece", children=[board, books])]


# The beam above: W = 10 kg x g; bending 5/384 W L^3 12/(E b h^3), shear 1/8 W L 6/(5 G b h)
_W = 10 * G
_BENDING = 5 / 384 * _W * 1000 ** 3 * 12 / (10_000 * 100 * 10 ** 3)
_SHEAR = 1 / 8 * _W * 1000 * 6 / (5 * 700 * 100 * 10)

def braced(top_count: float = 4, side_count: float = 2, brace: bool = True,
            key: str = "wood", moment: float = 5000,
            side_positions: list[float] | None = None) -> list[Node]:
    """A seat 1040 wide: two 20 mm sides 600 tall, a top on them, and a back panel 1000 wide
    and 500 tall between the sides, under the top, joined to the top and to each side. The
    connector carries 500 N in shear and 1000 N in pull-out in `wood`; the case asks for
    900 N across. Bent open or shut as a corner joint, it resists `moment` N mm. With
    `side_positions`, each side joint states where its connectors sit (mm up its edge)."""
    def q(v: float, unit: str = "") -> Quantity:
        return Quantity(value=v, unit=unit, provenance="design-target", grounded=False)

    def part(id_: str, size: list, at: list) -> Node:
        return Node(id=id_, kind="part", links={"uses": ["materials/panel"]},
                    params={"mass": q(5, "kg")},
                    payload={"shape": {"op": "box", "size": size}, "transform": {"translate": at}})

    def joint(id_: str, a: str, count: float, positions: list[float] | None = None) -> Node:
        return Node(id=id_, kind="joint", params={"count": q(count)},
                    payload={"positions": positions} if positions else {},
                    links={"joins": ["seat/back", f"seat/{a}"], "uses": ["connectors/c"]})
    parts = [part("left", [20, 300, 600], [0, 0, 0]), part("right", [20, 300, 600], [1020, 0, 0]),
             part("top", [1040, 300, 20], [0, 0, 600]), part("back", [1000, 20, 500], [20, 280, 100]),
             joint("back-top", "top", top_count), joint("back-left", "left", side_count, side_positions),
             joint("back-right", "right", side_count, side_positions)]
    seat = Node(id="seat", kind="piece", children=parts,
                links={"braced_by": ["seat/back"]} if brace else {})
    panel = Node(id="panel", kind="material", payload={"connector_key": key},
                 params={"design_bending_stress": q(10, "MPa")})
    c = Node(id="c", kind="connector", params={"shear_wood": q(500, "N"),
                                               "pull_out_wood": q(1000, "N"),
                                               "moment_opening_wood": q(moment, "N mm"),
                                               "moment_closing_wood": q(moment, "N mm")})
    case = Node(id="across", kind="requirement", params={"side_force": q(900, "N")})
    return [seat, Node(id="materials", kind="", children=[panel]),
            Node(id="connectors", kind="", children=[c]),
            Node(id="requirements", kind="", children=[case])]


def strip(width: float, saws: dict[str, float | None]) -> list[Node]:
    """A rail 744 long, `width` wide and 18 thick, cut out with the saws named, each stating the
    narrowest part it cuts (min_part_width) or, given None, not."""
    tools = [Node(id=k, kind="tool", params={} if v is None else {"min_part_width": Quantity(
        value=v, unit="mm", provenance="published", grounded=True)}) for k, v in saws.items()]
    rail = Node(id="rail", kind="part", links={"sawn_with": [f"tools/{k}" for k in saws]},
                payload={"shape": {"op": "box", "size": [744, 18, width]}})
    return [Node(id="tools", kind="", children=tools), Node(id="bench", kind="piece", children=[rail])]


TABLE = {"op": "box", "lo": [-300, -200, 800], "hi": [300, 200, 840]}
CUTTER = {"id": "cutter", "op": "cyl", "at": [0, 0, 780], "axis": "z", "h": 80, "r": 15}
FENCE = {"op": "box", "lo": [-300, 100, 840], "hi": [300, 130, 900]}
HEIGHT = {"at": [0, 0, 840], "takes": "depth", "max": "reach"}
GUIDE = {"at": [0, 100, 870], "takes": "width"}


def machine(settings: list | None = None, feed=(-1, 0, 0), cuts_with: str = "cutter",
            sourced: bool = True) -> list[Node]:
    """A table 600 x 400 with its top at 840, a cutter standing up through it at its middle (the solid it
    cuts with, `cutter`), a fence whose face is at y = 100; fed along -x; its param reach, 60, from a maker's
    clause (`sourced`) or written with no source. Its settings by default: the cutter's height, a point of
    the table's top, taking a cut's depth, its max the reach; the fence, a point of its face, taking a cut's
    width."""
    reach = Quantity(value=60, unit="mm", provenance="derived" if sourced else "design-target",
                     derived_from=["sources/maker/table"] if sourced else [])
    payload = {"model": {"parts": [TABLE, CUTTER, FENCE]}, "cuts_with": cuts_with,
               "settings": [dict(HEIGHT), dict(GUIDE)] if settings is None else settings}
    if feed is not None:
        payload["feed"] = list(feed)
    return [Node(id="tools", kind="", children=[Node(id="table", kind="tool", params={"reach": reach},
                                                     payload=payload)])]


def shim(stock: float | str | None, sheets: int = 1, board: float | None = None) -> list[Node]:
    """A shim 18 x 22 x 35 cut from stock `stock` mm thick (None: it states none; a name: the bench's param
    of that name, `board` mm), of `sheets` sheets."""
    payload = {"shape": {"op": "box", "size": [18, 22, 35]}, "sheets": sheets}
    if stock is not None:
        payload["stock_thickness"] = stock
    params = {} if board is None else {"board": Quantity(value=board, unit="mm", provenance="design-target",
                                                         grounded=False)}
    return [Node(id="bench", kind="piece", params=params,
                 children=[Node(id="shim", kind="part", payload=payload)])]


def shelf_between(steps: list[dict], engages: str | None = "square") -> list[Node]:
    """Two sides 18 thick, 300 deep, 400 tall, 780 apart outside, and a shelf 744 long between
    them at 200, each end joined to a side by a connector that engages as `engages` (None: it
    does not say); the piece's assembly is `steps`."""
    def board(id_: str, size: list, at: list) -> Node:
        return Node(id=id_, kind="part", params={"mass": _kg(1)},
                    payload={"shape": {"op": "box", "size": size}, "transform": {"translate": at}})

    def joint(id_: str, side: str) -> Node:
        return Node(id=id_, kind="joint", links={"joins": ["bench/shelf", f"bench/{side}"],
                                                 "uses": ["connectors/clip"]})
    clip = Node(id="clip", kind="connector",
                payload={} if engages is None else {"engages": engages})
    return [Node(id="connectors", kind="", children=[clip]),
            Node(id="bench", kind="piece", payload={"steps": steps},
                 children=[board("left", [18, 300, 400], [0, 0, 0]),
                           board("right", [18, 300, 400], [762, 0, 0]),
                           board("shelf", [744, 300, 18], [18, 0, 200]),
                           joint("shelf-left", "left"), joint("shelf-right", "right")])]


SIDES_UP = {"add": ["left", "right"]}
SLID_IN = [SIDES_UP, {"add": ["shelf"], "direction": {"shelf": "front"},
                      "joints": ["shelf-left", "shelf-right"]}]


SPEC = {
    "furniture/misfit_closings": [
        d("misfit_closings", shelf_between(SLID_IN), ["bench"], expect=2,
          because="the shelf slid in from the front between two sides already up moves along "
                  "both faces it meets (they are square to x, it moves along y): both joints"),
        d("misfit_closings", shelf_between([
            {"add": ["left", "shelf"], "direction": {"shelf": "right"}, "joints": ["shelf-left"]},
            {"add": ["right"], "direction": {"right": "right"}, "joints": ["shelf-right"]}]),
          ["bench"], expect=0,
          because="the shelf comes onto the left side from the right, square to the face they "
                  "meet on, then the right side onto the shelf's end from the right: no joint "
                  "closed against its connector"),
        d("misfit_closings", shelf_between([
            SIDES_UP, {"add": ["shelf"], "direction": {"shelf": "right"},
                       "joints": ["shelf-left", "shelf-right"]}]), ["bench"], expect=1,
          because="from the right, between two sides already up, the shelf meets the left side "
                  "square, but reaches the right one from its far side: one"),
        d("misfit_closings", shelf_between([
            {"add": ["left", "shelf"], "direction": {"shelf": "right"}, "joints": ["shelf-left"]},
            {"add": ["right"], "direction": {"right": "up"}, "joints": ["shelf-right"]}]),
          ["bench"], expect=1,
          because="the right side lowered from above slides down along the shelf's end: one"),
        d("misfit_closings", shelf_between(SLID_IN, engages="any way"), ["bench"], expect=0,
          because="a connector that does not engage square takes its parts whichever way they come"),
        d("misfit_closings", shelf_between(SLID_IN, engages=None), ["bench"],
          expect_error="does not say how its parts come together",
          because="a connector that does not say how it engages cannot judge the steps"),
    ],
    "furniture/narrow_margin": [
        d("narrow_margin", strip(75, {"shop": 100}), ["bench/rail"], expect=-25,
          because="a 75 mm rail, standing on its edge (744 x 18 x 75: its face 744 by 75), from a "
                  "saw whose narrowest cut is 100: 25 short"),
        d("narrow_margin", strip(250, {"shop": 100, "home": None}), ["bench/rail"], expect=150,
          because="250 wide against the one saw that states a narrowest cut, 100"),
        d("narrow_margin", strip(75, {"home": None}), ["bench/rail"], expect=75,
          because="no saw states a narrowest cut: the margin is the cut width itself"),
        d("narrow_margin", strip(120, {"a": 100, "b": 110}), ["bench/rail"], expect=10,
          because="cut with two saws, it is held to the stricter, 110"),
    ],
    "furniture/side": [
        d("side", strip(75, {}), ["bench/rail", 0], expect=744,
          because="a rail 744 x 18 x 75: its box along x"),
        d("side", strip(75, {}), ["bench/rail", 2], expect=75,
          because="the same rail along z"),
        d("side", beam(), ["shelf/board", 2], expect=10,
          because="a board whose size names its params (span, depth, thickness): its thickness param, 10"),
        d("side", [Node(id="bench", kind="piece", children=[Node(id="rail", kind="part")])], ["bench/rail", 0],
          expect_error="no box shape", because="a part with no box has no side to give"),
    ],
    "furniture/number": [
        d("number", shim(22), ["bench/shim", "stock_thickness"], expect=22,
          because="a shim that writes its stock as 22"),
        d("number", shim("board + 3", board=19), ["bench/shim", "stock_thickness"], expect=22,
          because="a stock written over the bench's param board, 19: 19 + 3"),
        d("number", shim(None), ["bench/shim", "stock_thickness"], expect_error="writes no stock_thickness",
          because="a shim that writes no stock is refused, never given 0"),
    ],
    "furniture/unset_settings": [
        d("unset_settings", machine(), ["tools/table"], expect=0,
          because="the height a point of the table's top, the fence a point of its face, both square to the feed; "
                  "the height's max its reach, from a maker's clause"),
        d("unset_settings", machine(settings=[]), ["tools/table"], expect=0,
          because="a tool that states no settings: nothing to judge"),
        d("unset_settings", machine(settings=[dict(HEIGHT), {"at": [0, 50, 870], "takes": "width"}]),
          ["tools/table"], expect=1, because="the fence's point is in the air, 50 in front of its face"),
        d("unset_settings", machine(settings=[dict(HEIGHT), {"at": [0, 100, 870], "takes": "depth"}]),
          ["tools/table"], expect=1, because="two settings take a cut's depth: the second is one too many"),
        d("unset_settings", machine(settings=[{**HEIGHT, "max": 60}, dict(GUIDE)]), ["tools/table"], expect=1,
          because="a max written as a bare number says nothing of where it comes from"),
        d("unset_settings", machine(sourced=False), ["tools/table"], expect=1,
          because="the height's max is the reach, a param written with no source"),
        d("unset_settings", machine(feed=None, cuts_with="blade"), ["tools/table"], expect=4,
          because="no feed and no solid called blade: one each, and neither setting can be judged"),
    ],
    "furniture/off_stock": [
        d("off_stock", shim(22), ["bench/shim"], expect=0,
          because="cut from 22 mm stock, and its 22 side is that thickness"),
        d("off_stock", shim(None), ["bench/shim"], expect=0,
          because="it states no stock: its smallest side, 18, is its thickness"),
        d("off_stock", shim(25), ["bench/shim"], expect=3,
          because="25 mm stock, and its nearest side is 22: 3 mm off"),
        d("off_stock", shim(22.5), ["bench/shim"], expect=0.5,
          because="22.5 mm stock, its nearest side 22: half a millimetre off, which the calculation says "
                  "and the rule judges"),
        d("off_stock", shim(11, sheets=2), ["bench/shim"], expect=0,
          because="two sheets of 11 mm stock glued make its 22 side"),
    ],
    "furniture/sideways_margin": [
        d("sideways_margin", braced(), ["seat", "requirements/across"], expect=275,
          because="top edge: 500 - 900/4 = 275 in shear. Each side edge: the back stops 100 "
                  "above the floor, so each side bends by 450 x 100 = 45000 N mm there, "
                  "passed by 2 connectors 500/3 apart, 270 N each; pull-out 1000 - (450 + "
                  "270) = 280; shear 500 - 900 x 500/1000/2 = 275; the side, 300 x 20, takes "
                  "10 x 300 x 20 x 20/6 = 200000 N mm, (200000 - 45000)/100 = 1550 N to spare"),
        d("sideways_margin", braced(side_positions=[200, 300]), ["seat", "requirements/across"],
          expect=100,
          because="the side joints state their two connectors 100 mm apart, not 500/3: the 45000 "
                  "N mm passes as 45000/100 = 450 N each; pull-out 1000 - (450 + 450) = 100, "
                  "under the top edge's 275 and above what the frame alone holds"),
        d("sideways_margin", braced(side_count=1), ["seat", "requirements/across"], expect=-450,
          because="one connector per side edge passes no moment: the back stops above the "
                  "floor, so half the push has no way down"),
        d("sideways_margin", braced(top_count=1), ["seat", "requirements/across"], expect=-400,
          because="one connector along the top edge takes the whole 900 N against 500"),
        d("sideways_margin", braced(brace=False), ["seat", "requirements/across"],
          expect=4 * 5000 / 620 - 900,
          because="unbraced, only its frame holds it: the back's two side joints, 2 "
                  "connectors each at 5000 N mm, resist 20000 N mm, a force of 20000/620 at "
                  "its 620 mm top, far short of 900"),
        d("sideways_margin", braced(brace=False, moment=200_000), ["seat", "requirements/across"],
          expect=4 * 200_000 / 620 - 900,
          because="with joints forty times stiffer in bending, the frame alone holds: "
                  "800000/620 - 900"),
        d("sideways_margin", braced(key="plywood"), ["seat", "requirements/across"],
          expect_error="states no shear strength in plywood",
          because="a connector rated only in other materials says nothing about this one"),
    ],
    "furniture/deflection": [
        d("deflection", beam(), ["shelf/board"], expect=_BENDING + _SHEAR,
          because="solid wood: the bending term with the true modulus, plus the shear term "
                  "with the G the part names"),
        d("deflection", beam(modulus="apparent", shear=None), ["shelf/board"], expect=_BENDING,
          because="a panel whose modulus was measured on the panel already holds its shear "
                  "deflection: the bending term alone"),
        d("deflection", beam(shear=None), ["shelf/board"], expect_error="names no shear modulus",
          because="solid wood with no G named is refused, never judged without its shear term"),
        d("deflection", beam(cases=2), ["shelf/board"], expect_error="must link one",
          because="a part bent two ways at once is refused"),
        d("deflection", beam(load=20), ["shelf/board"], expect=2 * (_BENDING + _SHEAR),
          because="twice the load, twice the deflection: the equation is linear in W"),
    ],
    # Equation (4-5) evaluated by hand; Table 4-2 prints these as 9.2, 16.0 and 6.2
    # (tests/test_knowledge.py holds the equation to the table across its range).
    "furniture/emc": [
        d("emc", climate(21.1, 0.3, 0.5), ["climates/room", "max"], expect=9.242582321706546,
          because="21.1 °C at 50% relative humidity: Table 4-2 says 9.2%"),
        d("emc", climate(21.1, 0.3, 0.8), ["climates/room", "max"], expect=15.98957591023807,
          because="21.1 °C at 80%: Table 4-2 says 16.0%"),
        d("emc", climate(21.1, 0.3, 0.8), ["climates/room", "min"], expect=6.169754722200033,
          because="the dry end of the same climate, 30%: Table 4-2 says 6.2%"),
        d("emc", climate(21.1, 0.3, 0.8, linked=False), ["climates/room", "max"],
          expect_error="must link one equation",
          because="a climate that names no equation is refused, never given a moisture content"),
    ],
    "furniture/mass": [
        d("mass", [chest()], ["chest"], expect=45, because="the parts' own masses, summed"),
        d("mass", [OAK, BOARD], ["board"], expect=700 * 1000 * 100 * 10 * 1e-9,
          because="a part with no mass of its own weighs its volume times the density of "
                  "the material it uses"),
        d("mass", [UNWEIGHED], ["board"], expect_error="no mass and no density",
          because="a part with neither a mass nor a material is refused, never weighed 0"),
    ],
    "furniture/height": [
        d("height", [chest()], ["chest"], expect=800, because="the carcass is the tallest part"),
        d("height", [OAK, BOARD], ["board"], expect=10, because="a board lying flat"),
    ],
    "furniture/overturning_margin": [
        d("overturning_margin", [chest(), reqs(case("open"))], ["chest", "requirements/open"],
          expect=G * STANDING, because="every drawer open and nothing on it: it stands"),
        d("overturning_margin", [chest(), reqs(case("heavy", point_mass=27))],
          ["chest", "requirements/heavy"], expect=G * (STANDING + 27 * -400),
          because="27 kg on the open drawer's front edge tips it"),
        d("overturning_margin", [chest(), reqs(case("tilted", tilt_block=50))],
          ["chest", "requirements/tilted"],
          expect=G * (40 * (250 * 500 / 502.4937810560445 - 400 * 50 / 502.4937810560445)
                      + 5 * (-175 * 500 / 502.4937810560445 - 600 * 50 / 502.4937810560445)),
          because="a 50 mm block under the rear supports leans it forward: each lever arm is "
                  "y cos θ - z sin θ, with tan θ = 50/500"),
        d("overturning_margin",
          [chest(drawer_volume=60e6, storage_volume=100e6),
           reqs(case("filled", fill_density=1000, fill_share=0.5))],
          ["chest", "requirements/filled"], expect=G * (STANDING + 1000 * 60e6 * 1e-9 * -175),
          because="the drawer holds 60% of the storage volume, so it is filled at the "
                  "density the case states"),
        d("overturning_margin",
          [chest(drawer_volume=40e6, storage_volume=100e6),
           reqs(case("unfilled", fill_density=1000, fill_share=0.5))],
          ["chest", "requirements/unfilled"], expect=G * STANDING,
          because="the drawer holds 40% of the storage volume, under the share, so no fill"),
        d("overturning_margin", [chest(), reqs()], ["chest", "requirements/ghost"],
          expect_error="no requirement at",
          because="a case that is not in the tree is refused"),
    ],
    "furniture/tipping_cases": [
        d("tipping_cases",
          [Node(id="chest", kind="piece", children=chest().children,
                links={"stability_case": ["requirements/open", "requirements/heavy"]}),
           reqs(case("open"), case("heavy", point_mass=27))],
          ["chest"], expect=1, because="it stands open and tips under 27 kg: one case of two"),
        d("tipping_cases",
          [Node(id="chest", kind="piece", children=chest().children,
                links={"stability_case": ["requirements/open"]}),
           reqs(case("open"))],
          ["chest"], expect=0, because="held only to the case it passes"),
    ],
    "furniture/unheld": [
        d("unheld", [chest(storage_volume=100e6),
                     reqs(case("csu", min_height=686, min_mass=13.6, min_storage_volume=90e6))],
          ["chest"], expect=1,
          because="800 tall, 45 kg, 100 litres: in scope, and it links to no requirement"),
        d("unheld", [chest(storage_volume=50e6),
                     reqs(case("csu", min_height=686, min_mass=13.6, min_storage_volume=90e6))],
          ["chest"], expect=0, because="50 litres is under the scope's storage volume"),
        d("unheld", [chest(), reqs(case("csu", min_storage_volume=90e6))], ["chest"],
          expect_error="states no storage_volume",
          because="a piece that does not say what it holds cannot be judged out of scope"),
    ],
}
