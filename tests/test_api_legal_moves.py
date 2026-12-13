"""Tests for N11: GET /legal-moves returns the truth sets of M9 as ids of the JSON contract.

Some tests set inventories or buildings by writing to games_store directly: the API
has no endpoint for that, and it must not have one."""

import copy

import pytest

from api.routes import games_store
from game.costs import CITY, COSTS, ROAD, SETTLEMENT, empty_inventory
from test_api_turns import (
    client,
    edge_touching,
    give,
    new_game,
    play_setup,
    post,
    rolled,
    spread_vertices,
    url,
)


def legal(game: dict, player: int) -> dict:
    """GET the legal moves of `player` and check the status code."""
    response = client.get(url(game, "legal-moves"), params={"player": player})
    assert response.status_code == 200
    return response.json()


def ids(items: list[dict]) -> set[str]:
    return {item["id"] for item in items}


EMPTY = {"settlements": [], "roads": [], "cities": []}


def assert_all_accepted(game: dict, action: str, field: str, targets: list[str]) -> None:
    """POST each target on a copy of the stored game: every one must return 200."""
    original = games_store[game["id"]]
    for target in targets:
        games_store[game["id"]] = copy.deepcopy(original)
        response = post(game, action, player=0, **{field: target})
        assert response.status_code == 200, (target, response.json())
    games_store[game["id"]] = original


# --- setup ---


def test_first_settlement_may_go_on_every_vertex():
    game = new_game()

    moves = legal(game, 0)

    assert moves["roads"] == [] and moves["cities"] == []
    assert set(moves["settlements"]) == ids(game["vertices"])
    assert len(moves["settlements"]) == len(game["vertices"])  # no repeated ids


def test_ids_follow_the_order_of_the_game_json():
    game = new_game()

    moves = legal(game, 0)

    assert moves["settlements"] == [v["id"] for v in game["vertices"]]


def test_rival_has_no_moves_during_setup():
    game = new_game()

    assert legal(game, 1) == EMPTY


def test_after_the_settlement_only_its_roads_are_legal():
    game = new_game()
    vertex = spread_vertices(game, 1)[0]
    post(game, "settlements", player=0, vertex=vertex)

    moves = legal(game, 0)

    touching = {e["id"] for e in game["edges"] if vertex in (e["a"], e["b"])}
    assert moves["settlements"] == [] and moves["cities"] == []
    assert set(moves["roads"]) == touching


def test_distance_rule_removes_the_settlement_and_its_neighbors():
    game = new_game()
    vertex = spread_vertices(game, 1)[0]
    post(game, "settlements", player=0, vertex=vertex)
    post(game, "roads", player=0, edge=edge_touching(game, vertex))

    moves = legal(game, 1)

    neighbors = {
        e["b"] if e["a"] == vertex else e["a"]
        for e in game["edges"]
        if vertex in (e["a"], e["b"])
    }
    assert set(moves["settlements"]) == ids(game["vertices"]) - {vertex} - neighbors


def test_every_listed_setup_move_is_accepted():
    game = new_game()
    vertex = legal(game, 0)["settlements"][-1]
    assert post(game, "settlements", player=0, vertex=vertex).status_code == 200

    assert_all_accepted(game, "roads", "edge", legal(game, 0)["roads"])


# --- roll, build and finished ---


def test_no_moves_before_rolling():
    game = new_game()
    play_setup(game)

    assert legal(game, 0) == EMPTY


def test_no_moves_without_resources_in_build_phase():
    game = new_game()
    rolled(game)
    games_store[game["id"]].inventories[0] = empty_inventory()

    assert legal(game, 0) == EMPTY


def test_cities_are_the_own_settlements_when_affordable():
    game = new_game()
    state = rolled(game)
    games_store[game["id"]].inventories[0] = empty_inventory()
    give(game, 0, COSTS[CITY])

    moves = legal(game, 0)

    own = {v["id"] for v in state["vertices"] if v["owner"] == 0}
    assert set(moves["cities"]) == own
    assert moves["settlements"] == [] and moves["roads"] == []


def test_every_listed_road_in_build_phase_is_accepted():
    game = new_game()
    rolled(game)
    stored = games_store[game["id"]]
    stored.inventories[0] = empty_inventory()
    give(game, 0, COSTS[ROAD])

    roads = legal(game, 0)["roads"]

    assert roads
    assert_all_accepted(game, "roads", "edge", roads)


def test_settlement_needs_a_road_after_setup():
    game = new_game()
    rolled(game)
    stored = games_store[game["id"]]
    stored.inventories[0] = empty_inventory()
    give(game, 0, COSTS[SETTLEMENT])

    assert_all_accepted(game, "settlements", "vertex", legal(game, 0)["settlements"])


def test_no_moves_once_the_game_is_finished():
    game = new_game()
    rolled(game)
    stored = games_store[game["id"]]
    vertices = stored.board.vertices[:5]
    stored.settlements = dict.fromkeys(vertices, 0)
    stored.cities = set(vertices[:4])
    give(game, 0, COSTS[CITY])
    assert post(game, "cities", player=0, vertex=vertices[4].to_id()).status_code == 200

    assert legal(game, 0) == EMPTY
    assert legal(game, 1) == EMPTY


def test_asking_does_not_change_the_game():
    game = new_game()
    before = client.get(f"/api/games/{game['id']}").json()

    legal(game, 0)

    assert client.get(f"/api/games/{game['id']}").json() == before


# --- errors ---


def test_unknown_game_returns_404_game_not_found():
    response = client.get("/api/games/does-not-exist/legal-moves", params={"player": 0})

    assert response.status_code == 404
    assert response.json() == {"detail": "GAME_NOT_FOUND"}


@pytest.mark.parametrize("params", [{}, {"player": "zero"}])
def test_missing_or_bad_player_returns_422(params):
    game = new_game()

    response = client.get(url(game, "legal-moves"), params=params)

    assert response.status_code == 422
