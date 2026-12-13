"""The turn endpoints of the extended contract: /roll, /end-turn and /cities.

Some tests give resources or prepare the end of a game by writing to games_store
directly: the API has no endpoint for that, and it must not have one."""

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.routes import games_store
from game.coordinates import Cube
from game.costs import CITY, COSTS, ROAD, SETTLEMENT, empty_inventory, receive

client = TestClient(app)


def new_game() -> dict:
    return client.post("/api/games").json()


def url(game: dict, action: str) -> str:
    return f"/api/games/{game['id']}/{action}"


def post(game: dict, action: str, **body):
    """POST an action of the game with the given JSON body."""
    return client.post(url(game, action), json=body)


def neighbors_of(game: dict, vertex_id: str) -> set[str]:
    """Vertices joined to vertex_id by an edge of the game JSON."""
    return {
        e["b"] if e["a"] == vertex_id else e["a"]
        for e in game["edges"]
        if vertex_id in (e["a"], e["b"])
    }


def graph_distance(game: dict, a: str, b: str) -> int:
    """Number of edges of a shortest path from a to b (breadth-first search)."""
    frontier, seen, steps = {a}, {a}, 0
    while b not in frontier:
        frontier = {w for v in frontier for w in neighbors_of(game, v)} - seen
        seen |= frontier
        steps += 1
    return steps


def spread_vertices(game: dict, count: int, gap: int = 4) -> list[str]:
    """count vertex ids at least `gap` edges apart, so their setup roads never meet."""
    chosen: list[str] = []
    for vertex in game["vertices"]:
        if all(graph_distance(game, vertex["id"], c) >= gap for c in chosen):
            chosen.append(vertex["id"])
            if len(chosen) == count:
                return chosen
    raise AssertionError("not enough spread vertices")


def edge_touching(game: dict, vertex_id: str) -> str:
    """The id of the first edge of the game JSON that touches vertex_id."""
    return next(e["id"] for e in game["edges"] if vertex_id in (e["a"], e["b"]))


def play_setup(game: dict) -> dict:
    """The 4 settlements and 4 roads of the snake order 0, 1, 1, 0; returns the last state."""
    for player, vertex_id in zip([0, 1, 1, 0], spread_vertices(game, 4)):
        assert post(game, "settlements", player=player, vertex=vertex_id).status_code == 200
        response = post(game, "roads", player=player, edge=edge_touching(game, vertex_id))
        assert response.status_code == 200
    return response.json()


def rolled(game: dict) -> dict:
    """Setup done and player 0 has rolled: phase build."""
    play_setup(game)
    response = post(game, "roll", player=0)
    assert response.status_code == 200
    return response.json()


def give(game: dict, player: int, cards: dict[str, int]) -> None:
    """Add cards to a player's inventory in the stored game."""
    stored = games_store[game["id"]]
    stored.inventories[player] = receive(stored.inventories[player], cards)


def own_vertex(state: dict, player: int) -> str:
    """The id of a vertex with a building of player."""
    return next(v["id"] for v in state["vertices"] if v["owner"] == player)


def assert_error(response, codes: list[str]) -> None:
    assert response.status_code == 400
    assert response.json()["detail"] == codes


# --- /roll ---


def test_setup_through_the_api_ends_in_phase_roll():
    state = play_setup(new_game())
    assert state["phase"] == "roll"
    assert state["current_player"] == 0
    assert state["dice"] is None
    assert [p["victory_points"] for p in state["players"]] == [2, 2]
    assert sum(e["owner"] is not None for e in state["edges"]) == 4


def test_roll_returns_dice_and_moves_to_build():
    state = rolled(new_game())
    assert len(state["dice"]) == 2
    assert all(1 <= d <= 6 for d in state["dice"])
    assert state["phase"] == "build"
    assert state["current_player"] == 0


def test_roll_shows_what_the_game_holds():
    game = new_game()
    state = rolled(game)
    stored = games_store[game["id"]]
    assert state["dice"] == list(stored.dice)
    assert [p["resources"] for p in state["players"]] == stored.inventories


def test_roll_twice_returns_wrong_phase():
    game = new_game()
    rolled(game)
    assert_error(post(game, "roll", player=0), ["WRONG_PHASE"])


def test_roll_during_setup_returns_wrong_phase():
    game = new_game()
    assert_error(post(game, "roll", player=0), ["WRONG_PHASE"])


def test_roll_by_the_rival_returns_not_your_turn_and_keeps_state():
    game = new_game()
    before = play_setup(game)
    assert_error(post(game, "roll", player=1), ["NOT_YOUR_TURN"])
    assert client.get(f"/api/games/{game['id']}").json() == before


# --- /end-turn ---


def test_end_turn_passes_to_the_next_player():
    game = new_game()
    rolled(game)
    response = post(game, "end-turn", player=0)
    assert response.status_code == 200
    state = response.json()
    assert state["current_player"] == 1
    assert state["phase"] == "roll"
    assert state["dice"] is None


def test_turns_cycle_back_to_player_zero():
    game = new_game()
    rolled(game)
    post(game, "end-turn", player=0)
    post(game, "roll", player=1)
    state = post(game, "end-turn", player=1).json()
    assert state["current_player"] == 0


def test_end_turn_before_rolling_returns_wrong_phase():
    game = new_game()
    play_setup(game)
    assert_error(post(game, "end-turn", player=0), ["WRONG_PHASE"])


def test_end_turn_by_the_rival_returns_not_your_turn():
    game = new_game()
    rolled(game)
    assert_error(post(game, "end-turn", player=1), ["NOT_YOUR_TURN"])


# --- /cities ---


def test_city_upgrades_an_own_settlement_and_pays():
    game = new_game()
    state = rolled(game)
    give(game, 0, COSTS[CITY])
    before = dict(games_store[game["id"]].inventories[0])
    vertex_id = own_vertex(state, 0)

    response = post(game, "cities", player=0, vertex=vertex_id)

    assert response.status_code == 200
    state = response.json()
    vertex = next(v for v in state["vertices"] if v["id"] == vertex_id)
    assert vertex["owner"] == 0
    assert vertex["building"] == "city"
    assert state["players"][0]["victory_points"] == 3
    paid = state["players"][0]["resources"]
    assert paid["ore"] == before["ore"] - 3
    assert paid["grain"] == before["grain"] - 2


def test_city_on_an_empty_vertex_returns_no_settlement_to_upgrade():
    game = new_game()
    state = rolled(game)
    give(game, 0, COSTS[CITY])
    empty = next(v["id"] for v in state["vertices"] if v["owner"] is None)
    assert_error(post(game, "cities", player=0, vertex=empty), ["NO_SETTLEMENT_TO_UPGRADE"])


def test_city_on_a_rival_settlement_returns_no_settlement_to_upgrade():
    game = new_game()
    state = rolled(game)
    give(game, 0, COSTS[CITY])
    rival = own_vertex(state, 1)
    assert_error(post(game, "cities", player=0, vertex=rival), ["NO_SETTLEMENT_TO_UPGRADE"])


def test_city_without_resources_returns_not_enough_resources():
    game = new_game()
    state = rolled(game)
    games_store[game["id"]].inventories[0] = empty_inventory()
    response = post(game, "cities", player=0, vertex=own_vertex(state, 0))
    assert_error(response, ["NOT_ENOUGH_RESOURCES"])


def test_city_before_rolling_returns_wrong_phase():
    game = new_game()
    state = play_setup(game)
    give(game, 0, COSTS[CITY])
    assert_error(post(game, "cities", player=0, vertex=own_vertex(state, 0)), ["WRONG_PHASE"])


@pytest.mark.parametrize("bad_id", ["99,0,-99", "garbage", "1,2"])
def test_city_on_unknown_vertex_returns_404_vertex_not_found(bad_id):
    game = new_game()
    rolled(game)
    response = post(game, "cities", player=0, vertex=bad_id)
    assert response.status_code == 404
    assert response.json() == {"detail": "VERTEX_NOT_FOUND"}


# --- building after setup through the API ---


def test_road_in_build_phase_pays_its_cost():
    game = new_game()
    state = rolled(game)
    give(game, 0, COSTS[ROAD])
    before = dict(games_store[game["id"]].inventories[0])
    settlement = spread_vertices(game, 1)[0]  # the first settlement of player 0
    setup_road = edge_touching(game, settlement)
    (end,) = set(setup_road.split("|")) - {settlement}
    new_edge = next(
        e["id"]
        for e in state["edges"]
        if end in (e["a"], e["b"]) and e["owner"] is None and settlement not in (e["a"], e["b"])
    )

    response = post(game, "roads", player=0, edge=new_edge)

    assert response.status_code == 200
    state = response.json()
    assert next(e for e in state["edges"] if e["id"] == new_edge)["owner"] == 0
    resources = state["players"][0]["resources"]
    assert resources["brick"] == before["brick"] - 1
    assert resources["lumber"] == before["lumber"] - 1


def test_settlement_in_build_phase_without_a_road_returns_not_connected():
    game = new_game()
    state = rolled(game)
    give(game, 0, COSTS[SETTLEMENT])
    taken = {v["id"] for v in state["vertices"] if v["owner"] is not None}
    roads_ends = {x for e in state["edges"] if e["owner"] is not None for x in (e["a"], e["b"])}
    lonely = next(
        v["id"]
        for v in state["vertices"]
        if v["id"] not in taken | roads_ends
        and neighbors_of(state, v["id"]).isdisjoint(taken | roads_ends)
    )
    assert_error(post(game, "settlements", player=0, vertex=lonely), ["NOT_CONNECTED"])


# --- longest road and the end of the game ---


def test_longest_road_is_a_boolean_per_player():
    game = new_game()
    play_setup(game)
    games_store[game["id"]].longest_road_holder = 0
    state = client.get(f"/api/games/{game['id']}").json()
    assert [p["longest_road"] for p in state["players"]] == [True, False]
    assert state["players"][0]["victory_points"] == 2 + 2


def test_the_winning_city_finishes_the_game():
    game = new_game()
    rolled(game)
    stored = games_store[game["id"]]
    v0, v1, v2, v3, v4 = stored.board.vertices[:5]
    stored.settlements = {v0: 0, v1: 0, v2: 0, v3: 0, v4: 0}
    stored.cities = {v0, v1, v2, v3}  # 4 cities + 1 settlement = 9 points
    give(game, 0, COSTS[CITY])

    response = post(game, "cities", player=0, vertex=v4.to_id())

    assert response.status_code == 200
    state = response.json()
    assert state["phase"] == "finished"
    assert state["winner"] == 0
    assert state["current_player"] is None
    assert state["players"][0]["victory_points"] == 10


def test_after_the_end_every_action_returns_game_over():
    game = new_game()
    rolled(game)
    stored = games_store[game["id"]]
    vertices = stored.board.vertices[:5]
    stored.settlements = dict.fromkeys(vertices, 0)
    stored.cities = set(vertices[:4])
    give(game, 0, COSTS[CITY])
    post(game, "cities", player=0, vertex=vertices[4].to_id())

    for action, body in (
        ("roll", {"player": 0}),
        ("end-turn", {"player": 0}),
        ("cities", {"player": 0, "vertex": vertices[0].to_id()}),
        ("settlements", {"player": 0, "vertex": Cube(2, -1, -1).to_id()}),
        ("roads", {"player": 0, "edge": stored.board.to_dict()["edges"][0]["id"]}),
    ):
        assert_error(post(game, action, **body), ["GAME_OVER"])


# --- unknown game ---


@pytest.mark.parametrize(
    ("action", "body"),
    [
        ("roll", {"player": 0}),
        ("end-turn", {"player": 0}),
        ("cities", {"player": 0, "vertex": "0,0,0"}),
    ],
)
def test_actions_on_unknown_game_return_404_game_not_found(action, body):
    response = client.post(f"/api/games/does-not-exist/{action}", json=body)
    assert response.status_code == 404
    assert response.json() == {"detail": "GAME_NOT_FOUND"}
