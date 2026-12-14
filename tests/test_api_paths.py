"""Tests for N12: POST /path and POST /network put the cheapest path (M6) and the
minimum network (M7) behind the JSON contract.

The API only translates: ids in, ids out. So the main tests compare its answer with
game.graphs called on the stored game. Some tests build roads by writing to
games_store directly: the API has no endpoint for that, and it must not have one."""

import random

import pytest

from api.routes import games_store
from game.board import edge_to_id
from game.coordinates import Cube
from game.graphs import cheapest_path, minimum_network
from test_api_turns import client, graph_distance, new_game, play_setup, url


def find_path(game: dict, player: int, start: str, end: str):
    return client.post(url(game, "path"), json={"player": player, "from": start, "to": end})


def find_network(game: dict, vertices: list[str]):
    return client.post(url(game, "network"), json={"vertices": vertices})


def get_state(game: dict) -> dict:
    return client.get(f"/api/games/{game['id']}").json()


def vertex_ids(game: dict) -> list[str]:
    return [v["id"] for v in game["vertices"]]


def edge_ids(game: dict) -> set[str]:
    return {e["id"] for e in game["edges"]}


def edge_id(a: str, b: str) -> str:
    """The contract id "a|b" of the edge joining the vertex ids a and b."""
    return edge_to_id(frozenset({Cube.from_id(a), Cube.from_id(b)}))


def inner_vertex(game: dict) -> str:
    """A vertex with 3 neighbors, so a path can always go around one of its edges."""
    stored = games_store[game["id"]]
    return next(
        v for v in vertex_ids(game) if len(stored.board.neighbors(Cube.from_id(v))) == 3
    )


def neighbors(game: dict, vertex: str) -> list[str]:
    """The ids of the neighbors of vertex on the stored board, in a fixed order."""
    stored = games_store[game["id"]]
    return sorted(w.to_id() for w in stored.board.neighbors(Cube.from_id(vertex)))


def farthest_from(game: dict, start: str) -> str:
    """A vertex at the largest graph distance from start."""
    return max(vertex_ids(game), key=lambda v: graph_distance(game, start, v))


def put_road(game: dict, a: str, b: str, owner: int) -> None:
    """Build the road {a, b} of `owner` straight into the stored game."""
    games_store[game["id"]].roads[frozenset({Cube.from_id(a), Cube.from_id(b)})] = owner


def wall_in(game: dict, vertex: str, owner: int) -> None:
    """Put a road of `owner` on every edge of vertex."""
    for w in neighbors(game, vertex):
        put_road(game, vertex, w, owner)


BAD_VERTICES = ["9,9,-18", "abc", "1,2", "1,1,1"]  # off the board, or not an id at all


# --- POST /path ---


def test_path_to_a_neighbor_is_one_road():
    game = new_game()
    a = inner_vertex(game)
    b = neighbors(game, a)[0]

    response = find_path(game, 0, a, b)

    assert response.status_code == 200
    assert response.json() == {"vertices": [a, b], "cost": 1}


def test_path_from_a_vertex_to_itself_costs_nothing():
    game = new_game()
    a = vertex_ids(game)[0]

    assert find_path(game, 0, a, a).json() == {"vertices": [a], "cost": 0}


def test_on_an_empty_board_the_cost_is_the_graph_distance():
    game = new_game()
    start = vertex_ids(game)[0]
    end = farthest_from(game, start)

    body = find_path(game, 0, start, end).json()

    assert body["cost"] == graph_distance(game, start, end)
    assert len(body["vertices"]) == body["cost"] + 1


def test_path_vertices_are_a_path_of_the_board_from_start_to_end():
    game = new_game()
    start = vertex_ids(game)[0]
    end = farthest_from(game, start)

    vertices = find_path(game, 0, start, end).json()["vertices"]

    assert vertices[0] == start and vertices[-1] == end
    assert len(set(vertices)) == len(vertices)  # a path repeats no vertex
    for a, b in zip(vertices, vertices[1:]):
        assert edge_id(a, b) in edge_ids(game)  # consecutive vertices share an edge


def test_own_roads_are_free_and_rival_roads_are_closed():
    game = new_game()
    a = inner_vertex(game)
    b = neighbors(game, a)[0]
    c = next(w for w in neighbors(game, b) if w != a)
    put_road(game, a, b, owner=0)
    put_road(game, b, c, owner=0)

    assert find_path(game, 0, a, c).json() == {"vertices": [a, b, c], "cost": 0}

    rival = find_path(game, 1, a, c).json()  # player 1 must go around both roads
    used = {edge_id(x, y) for x, y in zip(rival["vertices"], rival["vertices"][1:])}
    assert rival["cost"] == len(used) > 0
    assert edge_id(a, b) not in used and edge_id(b, c) not in used


def test_a_vertex_walled_in_by_rival_roads_has_no_path():
    game = new_game()
    walled = inner_vertex(game)
    far = farthest_from(game, walled)
    wall_in(game, walled, owner=1)

    for start, end in [(walled, far), (far, walled)]:
        response = find_path(game, 0, start, end)
        assert response.status_code == 400
        assert response.json() == {"detail": ["NO_PATH"]}

    assert find_path(game, 1, walled, far).status_code == 200  # the owner of the wall gets out


@pytest.mark.parametrize("seed", range(5))
def test_path_is_the_cheapest_path_of_the_stored_game(seed):
    """After the setup there are roads and buildings of both players: the API must give
    exactly what cheapest_path gives on the stored game, NO_PATH where it gives None."""
    game = new_game()
    state = play_setup(game)
    stored = games_store[game["id"]]
    rng = random.Random(seed)

    for _ in range(10):
        player = rng.randrange(2)
        start, end = rng.sample(vertex_ids(state), 2)
        expected = cheapest_path(
            stored.board,
            stored.roads,
            stored.settlements,
            player,
            Cube.from_id(start),
            Cube.from_id(end),
        )

        response = find_path(game, player, start, end)

        if expected is None:
            assert response.status_code == 400
            assert response.json() == {"detail": ["NO_PATH"]}
        else:
            vertices, cost = expected
            assert response.status_code == 200
            assert response.json() == {"vertices": [v.to_id() for v in vertices], "cost": cost}


def test_path_works_in_any_phase_and_for_any_player():
    """/path is a question, not a move: no turn or phase check."""
    game = new_game()  # phase setup, turn of player 0
    a, b = vertex_ids(game)[:2]

    assert find_path(game, 1, a, b).status_code == 200


def test_path_does_not_change_the_game():
    game = new_game()
    state = play_setup(game)
    start = vertex_ids(state)[0]

    assert find_path(game, 0, start, farthest_from(state, start)).status_code == 200
    assert get_state(game) == state


@pytest.mark.parametrize("bad", BAD_VERTICES)
def test_path_with_a_bad_vertex_is_404(bad):
    game = new_game()
    good = vertex_ids(game)[0]

    for start, end in [(bad, good), (good, bad)]:
        response = find_path(game, 0, start, end)
        assert response.status_code == 404
        assert response.json() == {"detail": "VERTEX_NOT_FOUND"}


def test_path_of_a_missing_game_is_404():
    game = new_game()
    a, b = vertex_ids(game)[:2]

    response = find_path({"id": "nope"}, 0, a, b)

    assert response.status_code == 404
    assert response.json() == {"detail": "GAME_NOT_FOUND"}


def test_path_body_uses_the_keys_from_and_to():
    game = new_game()
    a, b = vertex_ids(game)[:2]

    response = client.post(url(game, "path"), json={"player": 0, "start": a, "end": b})

    assert response.status_code == 422  # "from" and "to" are required


# --- POST /network ---


@pytest.mark.parametrize("count", [0, 1])
def test_network_of_no_or_one_vertex_is_empty(count):
    game = new_game()

    response = find_network(game, vertex_ids(game)[:count])

    assert response.status_code == 200
    assert response.json() == {"edges": [], "cost": 0}


def test_network_of_two_neighbors_is_their_edge():
    game = new_game()
    edge = game["edges"][0]

    assert find_network(game, [edge["a"], edge["b"]]).json() == {
        "edges": [edge["id"]],
        "cost": 1,
    }


@pytest.mark.parametrize("size, seed", [(2, 0), (3, 1), (4, 2), (6, 3), (10, 4)])
def test_network_is_the_minimum_network_of_the_board(size, seed):
    game = new_game()
    stored = games_store[game["id"]]
    terminals = random.Random(seed).sample(vertex_ids(game), size)
    tree, weight = minimum_network(stored.board, [Cube.from_id(t) for t in terminals])

    response = find_network(game, terminals)

    assert response.status_code == 200
    assert response.json() == {"edges": sorted(edge_to_id(e) for e in tree), "cost": weight}


@pytest.mark.parametrize("seed", range(3))
def test_network_is_a_tree_that_joins_the_vertices(seed):
    game = new_game()
    terminals = random.Random(seed).sample(vertex_ids(game), 5)

    body = find_network(game, terminals).json()
    edges = body["edges"]

    assert edges == sorted(edges)  # a fixed order, so equal answers compare equal
    assert set(edges) <= edge_ids(game)
    assert body["cost"] == len(edges)  # every edge weighs 1
    vertices = {v for e in edges for v in e.split("|")}
    assert set(terminals) <= vertices
    assert len(edges) == len(vertices) - 1  # a connected graph with |E| = |V| - 1 is a tree
    reached, frontier = {terminals[0]}, [terminals[0]]
    while frontier:
        v = frontier.pop()
        for e in edges:
            a, b = e.split("|")
            for x, y in [(a, b), (b, a)]:
                if x == v and y not in reached:
                    reached.add(y)
                    frontier.append(y)
    assert reached == vertices


def test_network_ignores_repeated_vertices():
    game = new_game()
    terminals = vertex_ids(game)[:3]

    once, twice = find_network(game, terminals), find_network(game, terminals + terminals)

    assert once.status_code == twice.status_code == 200
    assert twice.json() == once.json()


def test_network_ignores_roads_and_buildings():
    """The body has no player: the network is planned on the whole board, every edge weighs 1."""
    game = new_game()
    terminals = random.Random(7).sample(vertex_ids(game), 4)
    before = find_network(game, terminals)
    assert before.status_code == 200

    play_setup(game)
    for t in terminals:
        wall_in(game, t, owner=1)

    assert find_network(game, terminals).json() == before.json()


def test_network_does_not_change_the_game():
    game = new_game()
    state = play_setup(game)

    assert find_network(game, vertex_ids(state)[:5]).status_code == 200
    assert get_state(game) == state


@pytest.mark.parametrize("bad", BAD_VERTICES)
def test_network_with_a_bad_vertex_is_404(bad):
    game = new_game()

    response = find_network(game, vertex_ids(game)[:2] + [bad])

    assert response.status_code == 404
    assert response.json() == {"detail": "VERTEX_NOT_FOUND"}


def test_network_of_a_missing_game_is_404():
    game = new_game()

    response = find_network({"id": "nope"}, vertex_ids(game)[:2])

    assert response.status_code == 404
    assert response.json() == {"detail": "GAME_NOT_FOUND"}
