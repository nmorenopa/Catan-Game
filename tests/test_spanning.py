"""Tests for M7: Kruskal, Prim and the minimum network, checked against networkx."""

import random

import networkx as nx
import pytest

from game.board import Board
from game.coordinates import Cube
import game.graphs as graphs
from game.graphs import _prune_leaves, kruskal, minimum_network, prim

ALGORITHMS = [kruskal, prim]
SEEDS = range(8)
CENTER = Cube(2, -1, -1)  # a vertex in the middle of the board


@pytest.fixture(scope="module")
def board():
    return Board()


def _weighted_edges(board, weights):
    """The board as a list of (u, v, w), with w = weights[edge]."""
    return [(*sorted(edge), weights[edge]) for edge in sorted(board.edges, key=sorted)]


def _nx_graph(vertices, edges):
    graph = nx.Graph()
    graph.add_nodes_from(vertices)
    graph.add_weighted_edges_from(edges)
    return graph


def _total(edges):
    return sum(w for _, _, w in edges)


def _board_weight(weights):
    """A weight function for minimum_network from a dict edge -> weight."""
    return lambda u, v: weights[frozenset({u, v})]


def _closure_mst_weight(board, weights, terminals):
    """Weight of a minimum spanning tree of the metric closure, computed by networkx."""
    graph = _nx_graph(board.vertices, _weighted_edges(board, weights))
    closure = nx.Graph()
    for i, a in enumerate(terminals):
        lengths = nx.single_source_dijkstra_path_length(graph, a)
        for b in terminals[i + 1 :]:
            closure.add_edge(a, b, weight=lengths[b])
    return nx.minimum_spanning_tree(closure).size(weight="weight")


def _assert_tree_joining(network, terminals):
    """The edges form a tree that contains every terminal and whose leaves are terminals."""
    graph = nx.Graph(tuple(edge) for edge in network)
    assert nx.is_tree(graph)
    assert set(terminals) <= set(graph.nodes)
    assert {v for v in graph.nodes if graph.degree(v) == 1} <= set(terminals)


# --- Kruskal and Prim ------------------------------------------------------


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_small_graph_by_hand(algorithm):
    # A square a-b-c-d with the diagonal a-c. The lightest tree is a-b, b-c, c-d.
    edges = [("a", "b", 1), ("b", "c", 2), ("c", "d", 1), ("d", "a", 3), ("a", "c", 4)]
    chosen = algorithm("abcd", edges)
    assert {frozenset(e[:2]) for e in chosen} == {
        frozenset("ab"),
        frozenset("bc"),
        frozenset("cd"),
    }
    assert _total(chosen) == 4


def test_kruskal_takes_edges_from_lightest():
    edges = [("a", "b", 3), ("b", "c", 1), ("c", "a", 2)]
    assert kruskal("abc", edges) == [("b", "c", 1), ("c", "a", 2)]


def test_prim_grows_one_tree_from_the_first_vertex():
    edges = [("a", "b", 3), ("b", "c", 1), ("c", "a", 2)]
    # From a, the lightest edge out is a-c (2); then c-b (1) joins the last vertex.
    assert prim("abc", edges) == [("a", "c", 2), ("c", "b", 1)]


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_board_with_unit_weights_gives_a_spanning_tree(board, algorithm):
    edges = _weighted_edges(board, {e: 1 for e in board.edges})
    chosen = algorithm(board.vertices, edges)
    assert len(chosen) == len(board.vertices) - 1 == 53
    assert nx.is_tree(_nx_graph(board.vertices, chosen))


@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize("seed", SEEDS)
def test_same_weight_as_networkx(board, algorithm, seed):
    rng = random.Random(seed)
    edges = _weighted_edges(board, {e: rng.randint(1, 9) for e in board.edges})
    chosen = algorithm(board.vertices, edges)
    expected = nx.minimum_spanning_tree(_nx_graph(board.vertices, edges))
    assert _total(chosen) == expected.size(weight="weight")
    assert nx.is_tree(_nx_graph(board.vertices, chosen))


@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize("seed", SEEDS)
def test_distinct_weights_give_the_one_minimum_tree(board, algorithm, seed):
    # With all weights different the minimum spanning tree is unique.
    rng = random.Random(seed)
    distinct = rng.sample(range(1, 1000), len(board.edges))
    edges = _weighted_edges(board, dict(zip(sorted(board.edges, key=sorted), distinct)))
    chosen = algorithm(board.vertices, edges)
    expected = nx.minimum_spanning_tree(_nx_graph(board.vertices, edges))
    assert {frozenset(e[:2]) for e in chosen} == {frozenset(e) for e in expected.edges}


@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize("seed", SEEDS)
def test_disconnected_graph_gives_a_spanning_forest(board, algorithm, seed):
    rng = random.Random(seed)
    kept = [e for e in board.edges if rng.random() < 0.6]
    weights = {e: rng.randint(0, 5) for e in kept}
    edges = [(*sorted(e), weights[e]) for e in sorted(kept, key=sorted)]
    chosen = algorithm(board.vertices, edges)
    reference = _nx_graph(board.vertices, edges)
    components = nx.number_connected_components(reference)
    # A spanning forest has |V| - c edges, c being the number of components.
    assert len(chosen) == len(board.vertices) - components
    assert nx.is_forest(_nx_graph(board.vertices, chosen))
    assert _total(chosen) == nx.minimum_spanning_tree(reference).size(weight="weight")


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_loops_parallel_edges_and_isolated_vertices(algorithm):
    edges = [(1, 1, 0), (1, 2, 5), (1, 2, 2)]  # a loop and two edges between 1 and 2
    chosen = algorithm([1, 2, 3], edges)  # 3 has no edges
    assert [frozenset(e[:2]) for e in chosen] == [frozenset({1, 2})]
    assert _total(chosen) == 2


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_no_edges(algorithm):
    assert algorithm([1, 2], []) == []
    assert algorithm([], []) == []


# --- The minimum network (Steiner tree approximation) ---------------------


def test_network_of_no_or_one_terminal_is_empty(board):
    assert minimum_network(board, []) == (frozenset(), 0)
    assert minimum_network(board, [CENTER]) == (frozenset(), 0)


def test_network_off_the_board_raises(board):
    with pytest.raises(ValueError):
        minimum_network(board, [CENTER, Cube(0, 0, 0)])  # (0, 0, 0) is a hex


@pytest.mark.parametrize("seed", SEEDS)
def test_network_of_two_terminals_is_a_shortest_path(board, seed):
    rng = random.Random(seed)
    a, b = rng.sample(board.vertices, 2)
    network, cost = minimum_network(board, [a, b])
    unit = _nx_graph(board.vertices, _weighted_edges(board, {e: 1 for e in board.edges}))
    assert cost == len(network) == nx.shortest_path_length(unit, a, b)
    path = nx.Graph(tuple(edge) for edge in network)
    assert nx.is_tree(path) and {v for v in path if path.degree(v) == 1} == {a, b}


def test_network_of_neighbors_is_their_edge(board):
    neighbor = next(iter(board.neighbors(CENTER)))
    assert minimum_network(board, [CENTER, neighbor]) == (
        frozenset({frozenset({CENTER, neighbor})}),
        1,
    )


def test_network_of_every_vertex_is_a_spanning_tree(board):
    network, cost = minimum_network(board, board.vertices)
    assert cost == len(network) == 53
    _assert_tree_joining(network, board.vertices)


@pytest.mark.parametrize("size", [3, 5, 8])
@pytest.mark.parametrize("seed", SEEDS)
def test_network_is_a_tree_whose_leaves_are_terminals(board, size, seed):
    terminals = random.Random(seed).sample(board.vertices, size)
    network, cost = minimum_network(board, terminals)
    _assert_tree_joining(network, terminals)
    assert cost == len(network)  # with the default weight each edge weighs 1


@pytest.mark.parametrize("size", [3, 5, 8])
@pytest.mark.parametrize("seed", SEEDS)
def test_network_is_no_heavier_than_the_closure_tree(board, size, seed):
    # Steps 3 to 5 never add weight: the result weighs at most the minimum
    # spanning tree of the metric closure, computed here by networkx.
    rng = random.Random(seed)
    weights = {e: rng.randint(0, 5) for e in board.edges}
    terminals = sorted(rng.sample(board.vertices, size))
    network, cost = minimum_network(board, terminals, _board_weight(weights))
    _assert_tree_joining(network, terminals)
    assert cost == sum(weights[e] for e in network)
    assert cost <= _closure_mst_weight(board, weights, terminals)


@pytest.mark.parametrize("unit", [True, False])
@pytest.mark.parametrize("seed", range(15))
def test_three_terminals_within_the_bound_of_the_exact_tree(board, unit, seed):
    # With three terminals a lightest joining tree is three cheapest paths from
    # one vertex s, so its weight is OPT = min over s of d(s, a) + d(s, b) + d(s, c).
    # The approximation must satisfy OPT <= cost <= 2(1 - 1/3) OPT = 4/3 OPT.
    rng = random.Random(seed)
    weights = {e: 1 if unit else rng.randint(0, 5) for e in board.edges}
    terminals = rng.sample(board.vertices, 3)
    graph = _nx_graph(board.vertices, _weighted_edges(board, weights))
    distances = [nx.single_source_dijkstra_path_length(graph, t) for t in terminals]
    optimum = min(sum(d[s] for d in distances) for s in board.vertices)
    _, cost = minimum_network(board, terminals, _board_weight(weights))
    assert optimum <= cost
    assert 3 * cost <= 4 * optimum


def test_network_avoids_unusable_edges(board):
    around = {frozenset({CENTER, v}) for v in board.neighbors(CENTER)}
    blocked = next(iter(around))

    def weight(u, v):
        return None if frozenset({u, v}) == blocked else 1

    (neighbor,) = blocked - {CENTER}
    network, cost = minimum_network(board, [CENTER, neighbor], weight)
    assert blocked not in network
    assert cost == len(network) == 5  # the other way round the hexagon


def test_network_with_a_cut_off_terminal_is_none(board):
    around = {frozenset({CENTER, v}) for v in board.neighbors(CENTER)}

    def weight(u, v):
        return None if frozenset({u, v}) in around else 1

    assert minimum_network(board, [CENTER, board.vertices[0]], weight) is None
    # With the terminal alone there is nothing to join.
    assert minimum_network(board, [CENTER], weight) == (frozenset(), 0)


def test_prune_leaves_removes_branches_without_terminals():
    # The path a-b-c-d with a branch b-e; only a and c have to stay joined.
    tree = {frozenset(pair) for pair in ["ab", "bc", "cd", "be"]}
    _prune_leaves(tree, keep={"a", "c"})
    assert tree == {frozenset("ab"), frozenset("bc")}


def test_steps_four_and_five_when_two_paths_meet(board, monkeypatch):
    # Found by searching 1500 random cases: here the cheapest paths of step 3
    # close a cycle (Kruskal drops one edge) and leave two edges hanging from
    # vertices that are not terminals (the pruning removes them).
    rng = random.Random(226)
    weights = {e: rng.randint(0, 5) for e in board.edges}
    rng.sample(board.vertices, 3)  # the same draws as the search that found it
    terminals = rng.sample(board.vertices, 5)

    seen = {}

    def spy_kruskal(vertices, edges):
        edges = list(edges)
        chosen = kruskal(vertices, edges)
        seen["cycle"] = len(edges) - len(chosen)
        return chosen

    def spy_prune(tree, keep):
        before = len(tree)
        _prune_leaves(tree, keep)
        seen["pruned"] = before - len(tree)

    monkeypatch.setattr(graphs, "kruskal", spy_kruskal)
    monkeypatch.setattr(graphs, "_prune_leaves", spy_prune)
    network, cost = minimum_network(board, terminals, _board_weight(weights))
    assert seen == {"cycle": 1, "pruned": 2}
    _assert_tree_joining(network, terminals)
    assert cost <= _closure_mst_weight(board, weights, sorted(terminals))
