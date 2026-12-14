"""Tests for M6: Dijkstra and the cheapest road path, checked against networkx."""

import random

import networkx as nx
import pytest

from game.board import Board
from game.coordinates import Cube
from game.graphs import cheapest_path, dijkstra

# A vertex in the middle of the board: it touches three hexes and has three neighbors.
CENTER = Cube(2, -1, -1)
ORIGIN = Cube(0, 0, 0)  # the central hex (a hex, not a vertex)


@pytest.fixture(scope="module")
def board():
    return Board()


def _edge(a, b):
    return frozenset({a, b})


def _path_edges(vertices):
    return [_edge(a, b) for a, b in zip(vertices, vertices[1:])]


def _board_graph(board):
    graph = nx.Graph()
    graph.add_edges_from(tuple(e) for e in board.edges)
    return graph


def _random_state(board, rng):
    """Roads and buildings scattered at random (not always a reachable game state)."""
    roads = {e: rng.randrange(2) for e in board.edges if rng.random() < 0.3}
    owners = {v: rng.randrange(2) for v in board.vertices if rng.random() < 0.1}
    return roads, owners


def _reference_cost(board, roads, owners, player, start, end):
    """The same weighted graph built for networkx, with arcs instead of edges.

    A rival's road gives no arc; a free edge weighs 1 and an own road 0. No arc
    leaves a vertex with a rival's building, except the start."""
    graph = nx.DiGraph()
    graph.add_nodes_from(board.vertices)
    for edge in board.edges:
        owner = roads.get(edge)
        if owner is not None and owner != player:
            continue
        weight = 1 if owner is None else 0
        for u, v in (tuple(edge), tuple(edge)[::-1]):
            if u == start or owners.get(u, player) == player:
                graph.add_edge(u, v, weight=weight)
    try:
        return nx.dijkstra_path_length(graph, start, end)
    except nx.NetworkXNoPath:
        return None


def _assert_valid_path(board, roads, owners, player, start, end, path, cost):
    """The path joins start to end, avoids rivals, and its weight is `cost`."""
    assert path[0] == start and path[-1] == end
    total = 0
    for a, b in zip(path, path[1:]):
        assert b in board.neighbors(a)
        owner = roads.get(_edge(a, b))
        assert owner in (None, player), "a rival's road was used"
        total += 1 if owner is None else 0
    for middle in path[1:-1]:
        assert owners.get(middle, player) == player, "a rival's building was crossed"
    assert total == cost


# --- dijkstra on its own ---


def test_dijkstra_on_the_empty_board_is_the_graph_distance(board):
    graph = _board_graph(board)
    for source in board.vertices[::9]:
        label, _ = dijkstra(board, lambda u, v: 1, source)
        assert label == nx.single_source_shortest_path_length(graph, source)


def test_dijkstra_matches_networkx_with_random_weights(board):
    rng = random.Random(6)
    weights = {e: rng.randrange(6) for e in board.edges}
    graph = _board_graph(board)
    for e, w in weights.items():
        graph.edges[tuple(e)]["weight"] = w

    for source in board.vertices[::7]:
        label, previous = dijkstra(board, lambda u, v: weights[_edge(u, v)], source)
        assert label == nx.single_source_dijkstra_path_length(graph, source)
        # The tree is consistent: each vertex is reached through its previous one.
        for v, p in previous.items():
            assert label[v] == label[p] + weights[_edge(p, v)]


def test_dijkstra_skips_unusable_edges(board):
    cut = {_edge(CENTER, w) for w in board.neighbors(CENTER)}
    label, previous = dijkstra(
        board, lambda u, v: None if _edge(u, v) in cut else 1, board.vertices[0]
    )
    assert CENTER not in label
    assert CENTER not in previous
    assert len(label) == len(board.vertices) - 1


def test_dijkstra_can_reach_a_blocked_vertex_but_not_cross_it(board):
    label, _ = dijkstra(board, lambda u, v: 1, CENTER, blocked=set(board.neighbors(CENTER)))
    # From the center only its three neighbors are reachable: they stop the search.
    assert set(label) == {CENTER} | board.neighbors(CENTER)


def test_a_blocked_source_still_starts_the_search(board):
    label, _ = dijkstra(board, lambda u, v: 1, CENTER, blocked={CENTER})
    assert len(label) == len(board.vertices)


def test_dijkstra_rejects_a_vertex_off_the_board(board):
    with pytest.raises(ValueError):
        dijkstra(board, lambda u, v: 1, Cube(100, -50, -50))


# --- cheapest_path: free edge 1, own road 0, rival blocked ---


def test_a_vertex_to_itself_costs_nothing(board):
    assert cheapest_path(board, {}, {}, 0, CENTER, CENTER) == ((CENTER,), 0)


def test_on_the_empty_board_the_cost_is_the_graph_distance(board):
    graph = _board_graph(board)
    distances = nx.single_source_shortest_path_length(graph, CENTER)
    for end in board.vertices:
        path, cost = cheapest_path(board, {}, {}, 0, CENTER, end)
        assert cost == distances[end]
        assert len(path) == cost + 1


def test_own_roads_are_free(board):
    ring = board.vertices_of(ORIGIN)
    roads = {e: 0 for e in _path_edges(ring[:4])}  # 3 roads of player 0: c0-c1-c2-c3

    path, cost = cheapest_path(board, roads, {}, 0, ring[0], ring[3])

    assert cost == 0
    assert path == ring[:4]


def test_own_roads_shorten_a_longer_trip(board):
    ring = board.vertices_of(ORIGIN)
    start, end = ring[0], next(iter(board.neighbors(ring[3]) - set(ring)))
    without = cheapest_path(board, {}, {}, 0, start, end)[1]
    roads = {e: 0 for e in _path_edges(ring[:4])}

    path, cost = cheapest_path(board, roads, {}, 0, start, end)

    assert (without, cost) == (4, 1)  # only the last edge, c3 -> end, is missing
    assert path == ring[:4] + (end,)


def test_a_rival_road_forces_a_detour(board):
    ring = board.vertices_of(ORIGIN)
    a, b = ring[0], ring[1]
    assert cheapest_path(board, {}, {}, 0, a, b)[1] == 1

    path, cost = cheapest_path(board, {_edge(a, b): 1}, {}, 0, a, b)

    # The way round the hexagon: the other 5 sides.
    assert cost == 5
    assert _edge(a, b) not in _path_edges(path)


def test_a_rival_building_can_end_the_path_but_not_be_crossed(board):
    ring = board.vertices_of(ORIGIN)
    owners = {ring[1]: 1}

    assert cheapest_path(board, {}, owners, 0, ring[0], ring[1]) == ((ring[0], ring[1]), 1)
    path, cost = cheapest_path(board, {}, owners, 0, ring[0], ring[2])
    assert ring[1] not in path
    assert cost == 4  # c0 -> c5 -> c4 -> c3 -> c2 instead of c0 -> c1 -> c2


def test_an_own_building_can_be_crossed(board):
    ring = board.vertices_of(ORIGIN)
    path, cost = cheapest_path(board, {}, {ring[1]: 0}, 0, ring[0], ring[2])
    assert (path, cost) == (ring[:3], 2)


def test_a_vertex_walled_in_by_rival_roads_has_no_path(board):
    walls = {_edge(CENTER, w): 1 for w in board.neighbors(CENTER)}
    far = board.vertices[0]
    assert cheapest_path(board, walls, {}, 0, far, CENTER) is None
    assert cheapest_path(board, walls, {}, 0, CENTER, far) is None
    # For the rival those roads are their own, so they cost nothing.
    assert cheapest_path(board, walls, {}, 1, CENTER, far) is not None


def test_cheapest_path_rejects_vertices_off_the_board(board):
    outside = Cube(100, -50, -50)
    with pytest.raises(ValueError):
        cheapest_path(board, {}, {}, 0, outside, CENTER)
    with pytest.raises(ValueError):
        cheapest_path(board, {}, {}, 0, CENTER, outside)


@pytest.mark.parametrize("seed", range(12))
def test_cheapest_path_matches_networkx_on_random_states(board, seed):
    rng = random.Random(seed)
    roads, owners = _random_state(board, rng)
    player = rng.randrange(2)

    for _ in range(15):
        start, end = rng.sample(board.vertices, 2)
        expected = _reference_cost(board, roads, owners, player, start, end)
        found = cheapest_path(board, roads, owners, player, start, end)
        if expected is None:
            assert found is None
        else:
            path, cost = found
            assert cost == expected
            _assert_valid_path(board, roads, owners, player, start, end, path, cost)
