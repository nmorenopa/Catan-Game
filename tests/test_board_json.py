import math

import pytest

from api.schemas import GameState
from game.board import Board, edge_to_id
from game.coordinates import DIRECTIONS, ORIGIN, Cube, to_pixel

STANDARD = Board()
DATA = STANDARD.to_dict()
POSITION = {v["id"]: (v["x"], v["y"]) for v in DATA["vertices"]}


def _empty_player(i: int) -> dict:
    """A player of the extended contract at the start of a game."""
    return {
        "id": i,
        "resources": {"brick": 0, "lumber": 0, "wool": 0, "grain": 0, "ore": 0},
        "victory_points": 0,
        "longest_road": False,
    }


NEW_GAME_FIELDS = {
    "players": [_empty_player(0), _empty_player(1)],
    "current_player": 0,
    "phase": "setup",
    "dice": None,
    "winner": None,
}


def test_center_hex_is_drawn_at_the_origin():
    assert to_pixel(ORIGIN) == (0.0, 0.0)


def test_neighbor_centers_are_sqrt3_apart():
    for d in DIRECTIONS:
        assert math.dist((0, 0), to_pixel(d)) == pytest.approx(math.sqrt(3))


def test_to_pixel_is_linear():
    a, b = Cube(2, -1, -1), Cube(-3, 1, 2)
    (ax, ay), (bx, by) = to_pixel(a), to_pixel(b)
    assert to_pixel(a + b) == pytest.approx((ax + bx, ay + by))


def test_json_has_exactly_the_contract_fields():
    assert set(DATA) == {"hexes", "vertices", "edges"}
    assert all(set(h) == {"id", "resource", "number", "x", "y"} for h in DATA["hexes"])
    assert all(set(v) == {"id", "x", "y", "owner", "building"} for v in DATA["vertices"])
    assert all(set(e) == {"id", "a", "b", "owner"} for e in DATA["edges"])


def test_json_validates_against_the_api_schema():
    game = {"id": "a1b2c3", **DATA, **NEW_GAME_FIELDS}
    GameState.model_validate(game)


def test_json_lists_19_hexes_54_vertices_and_72_edges():
    assert len(DATA["hexes"]) == 19
    assert len(DATA["vertices"]) == 54
    assert len(DATA["edges"]) == 72


def test_ids_are_unique():
    for kind in ("hexes", "vertices", "edges"):
        ids = [item["id"] for item in DATA[kind]]
        assert len(set(ids)) == len(ids)


def test_contract_examples():
    center = next(h for h in DATA["hexes"] if h["id"] == "0,0,0")
    assert (center["x"], center["y"]) == (0.0, 0.0)
    assert POSITION["2,-1,-1"] == pytest.approx((0.87, -0.5), abs=0.01)


def test_every_vertex_is_drawn_on_a_corner_of_each_of_its_hexes():
    # Hexes have size 1: every corner is at distance 1 from the hex center.
    for v, corners in STANDARD.vertex_classes.items():
        for h, _ in corners:
            assert math.dist(POSITION[v.to_id()], to_pixel(h)) == pytest.approx(1)


def test_every_edge_has_length_one():
    for e in DATA["edges"]:
        assert math.dist(POSITION[e["a"]], POSITION[e["b"]]) == pytest.approx(1)


def test_edge_id_is_a_then_b_in_increasing_order():
    for e in DATA["edges"]:
        assert e["id"] == f"{e['a']}|{e['b']}"
        assert Cube.from_id(e["a"]) < Cube.from_id(e["b"])


def test_json_keeps_the_board_order():
    assert [h["id"] for h in DATA["hexes"]] == [h.to_id() for h in STANDARD.hexes]
    assert [v["id"] for v in DATA["vertices"]] == [v.to_id() for v in STANDARD.vertices]


def test_defaults_before_resources_and_settlements():
    assert all(h["resource"] == "desert" and h["number"] is None for h in DATA["hexes"])
    assert all(v["owner"] is None and v["building"] is None for v in DATA["vertices"])
    assert all(e["owner"] is None for e in DATA["edges"])


def test_resources_numbers_and_settlements_are_written():
    h, v = STANDARD.hexes[0], STANDARD.vertices[0]
    data = STANDARD.to_dict(resources={h: "ore"}, numbers={h: 8}, settlements={v: 1})
    assert data["hexes"][0]["resource"] == "ore"
    assert data["hexes"][0]["number"] == 8
    assert data["vertices"][0]["owner"] == 1
    assert all(other["owner"] is None for other in data["vertices"][1:])


def test_buildings_and_roads_are_written():
    v, w = STANDARD.vertices[0], STANDARD.vertices[10]
    edge = STANDARD.edges[0]
    data = STANDARD.to_dict(settlements={v: 0, w: 1}, cities={w}, roads={edge: 1})
    building = {item["id"]: item["building"] for item in data["vertices"]}
    assert building[v.to_id()] == "settlement"
    assert building[w.to_id()] == "city"
    assert sum(b is not None for b in building.values()) == 2
    assert data["edges"][0]["owner"] == 1
    assert all(e["owner"] is None for e in data["edges"][1:])


def test_edge_id_does_not_depend_on_the_order_of_the_pair():
    a, b = sorted(next(iter(STANDARD.edges)))
    assert edge_to_id(frozenset({a, b})) == edge_to_id(frozenset({b, a}))
    assert edge_to_id(frozenset({a, b})) == f"{a.to_id()}|{b.to_id()}"


def test_edge_ids_match_the_json_edges():
    assert [edge_to_id(e) for e in STANDARD.edges] == [e["id"] for e in DATA["edges"]]
