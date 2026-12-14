import networkx as nx
import pytest

from game.board import Board, corner
from game.coordinates import DIRECTIONS, ORIGIN, Cube, neighbor

STANDARD = Board()


def test_corners_of_the_center_hex():
    assert {corner(ORIGIN, k) for k in range(6)} == {
        Cube(2, -1, -1), Cube(1, -2, 1), Cube(-1, -1, 2),
        Cube(-2, 1, 1), Cube(-1, 2, -1), Cube(1, 1, -2),
    }


@pytest.mark.parametrize("k", range(6))
def test_each_corner_is_shared_by_three_hexes(k):
    h = Cube(1, -2, 1)
    same_point = corner(h, k)
    assert corner(neighbor(h, k), (k + 2) % 6) == same_point
    assert corner(neighbor(h, (k + 1) % 6), (k + 4) % 6) == same_point


def test_standard_board_has_54_vertices_and_72_edges():
    assert len(STANDARD.vertices) == 54
    assert len(STANDARD.edges) == 72


def test_vertex_classes_split_the_114_corners():
    corners = {(h, k) for h in STANDARD.hexes for k in range(6)}
    classes = STANDARD.vertex_classes.values()
    assert len(corners) == 114
    # They cover all corners, and the sizes add up to 114, so no two classes overlap.
    assert frozenset().union(*classes) == corners
    assert sum(len(c) for c in classes) == 114
    assert all(1 <= len(c) <= 3 for c in classes)


def test_class_of_a_center_corner_holds_its_three_hexes():
    hexes_at_vertex = {h for h, _ in STANDARD.vertex_classes[Cube(2, -1, -1)]}
    assert hexes_at_vertex == {ORIGIN, DIRECTIONS[0], DIRECTIONS[1]}


def test_edge_classes_split_the_114_sides():
    classes = STANDARD.edge_classes.values()
    assert sum(len(c) for c in classes) == 114
    assert all(1 <= len(c) <= 2 for c in classes)
    assert sum(1 for c in classes if len(c) == 1) == 30  # the border of the board


@pytest.mark.parametrize("n", range(5))
def test_vertex_and_edge_counts_match_the_formulas(n):
    board = Board(n)
    assert len(board.vertices) == 6 * (n + 1) ** 2
    assert len(board.edges) == 3 * (n + 1) * (3 * n + 2)


@pytest.mark.parametrize("n", range(5))
def test_handshake_lemma(n):
    board = Board(n)
    assert sum(len(board.neighbors(v)) for v in board.vertices) == 2 * len(board.edges)


def test_standard_board_degrees():
    degrees = [len(STANDARD.neighbors(v)) for v in STANDARD.vertices]
    assert degrees.count(2) == 18
    assert degrees.count(3) == 36


def test_neighbors_of_a_center_corner():
    assert STANDARD.neighbors(Cube(2, -1, -1)) == {
        Cube(1, 1, -2), Cube(1, -2, 1), Cube(4, -2, -2),
    }


def test_neighbor_relation_is_symmetric():
    for v in STANDARD.vertices:
        for w in STANDARD.neighbors(v):
            assert v in STANDARD.neighbors(w)


def test_neighbors_rejects_a_point_that_is_not_a_vertex():
    with pytest.raises(ValueError):
        STANDARD.neighbors(ORIGIN)


def test_contract_example_edge_exists():
    assert frozenset({Cube(2, -1, -1), Cube(1, 1, -2)}) in STANDARD.edges


def test_board_graph_is_connected():
    graph = nx.Graph()
    graph.add_edges_from(tuple(e) for e in STANDARD.edges)
    assert graph.number_of_nodes() == 54
    assert nx.is_connected(graph)


@pytest.mark.parametrize("n", range(5))
def test_euler_formula(n):
    # The board is drawn in the plane without crossings; its faces are the
    # hexes and the outer face, so V - E + F = 2 with F = |H_n| + 1.
    board = Board(n)
    graph = nx.Graph(tuple(e) for e in board.edges)
    assert nx.check_planarity(graph)[0] and nx.is_connected(graph)
    assert len(board.vertices) - len(board.edges) + (len(board.hexes) + 1) == 2


def test_independence_number_of_the_standard_board_is_27():
    # Type A vertices (every coordinate = 2 mod 3) and type B (= 1 mod 3) are
    # the two sides of a bipartition: every edge joins one of each, so the 27
    # of type A are independent. A perfect matching (27 edges) allows at most
    # one end of each edge in an independent set, so no set is larger.
    graph = nx.Graph(tuple(e) for e in STANDARD.edges)
    type_a = {v for v in STANDARD.vertices if v.q % 3 == 2}
    assert len(type_a) == 27
    assert all(len(edge & type_a) == 1 for edge in STANDARD.edges)
    assert len(nx.max_weight_matching(graph, maxcardinality=True)) == 27


def test_vertex_and_edge_order_is_fixed():
    assert Board().vertices == STANDARD.vertices
    assert Board().edges == STANDARD.edges
