import random
from itertools import combinations

import networkx as nx
import pytest

from game.board import Board
from game.coordinates import ORIGIN, Cube, neighbor
from game.graphs import UnionFind, longest_road, longest_trail, road_components


@pytest.fixture(scope="module")
def board():
    return Board()


def _ring(board, h):
    """The 6 sides of hex h: a cycle of length 6."""
    corners = board.vertices_of(h)
    return {frozenset({corners[k], corners[(k + 1) % 6]}) for k in range(6)}


def _path(*vertices):
    """The roads of the walk vertices[0], vertices[1], ..."""
    return {frozenset(pair) for pair in zip(vertices, vertices[1:])}


def _random_network(board, size, rng):
    """A connected set of `size` roads, grown one road at a time from a random vertex."""
    touched = {rng.choice(board.vertices)}
    roads = set()
    while len(roads) < size:
        v = rng.choice(sorted(touched))
        w = rng.choice(sorted(board.neighbors(v)))
        roads.add(frozenset({v, w}))
        touched.add(w)
    return roads


def _cyclic_network(board, rng):
    """The rings of 2 or 3 hexes around an inner vertex, with a few roads taken out or added."""
    center = rng.choice([v for v in board.vertices if len(board.hexes_of(v)) == 3])
    hexes = rng.sample(sorted(board.hexes_of(center)), rng.choice([2, 3]))
    roads = set().union(*(_ring(board, h) for h in hexes))
    for edge in rng.sample(sorted(roads, key=sorted), rng.randint(0, 3)):
        roads.discard(edge)
    for _ in range(rng.randint(0, 2)):
        v = rng.choice(sorted({v for edge in roads for v in edge}))
        roads.add(frozenset({v, rng.choice(sorted(board.neighbors(v)))}))
    return roads


def _brute_force_longest(roads):
    """The most roads that form one trail, trying subsets from the largest down.

    Euler: a set of edges is a single trail iff it is connected and has 0 or 2
    vertices of odd degree. networkx checks both."""
    roads = [tuple(edge) for edge in roads]
    for size in range(len(roads), 0, -1):
        for subset in combinations(roads, size):
            if nx.has_eulerian_path(nx.Graph(subset)):
                return size
    return 0


def _is_trail_of(trail, roads):
    steps = [frozenset(pair) for pair in zip(trail, trail[1:])]
    return all(step in roads for step in steps) and len(set(steps)) == len(steps)


# --- M4: union-find ---


def test_every_element_starts_in_its_own_class():
    sets = UnionFind("abcd")
    assert sorted(sorted(c) for c in sets.classes()) == [["a"], ["b"], ["c"], ["d"]]
    assert all(sets.find(x) == x for x in "abcd")


def test_union_merges_two_classes_once():
    sets = UnionFind("abc")
    assert sets.union("a", "b") is True
    assert sets.union("b", "a") is False  # already one class
    assert sets.connected("a", "b")
    assert not sets.connected("a", "c")


def test_union_is_transitive():
    sets = UnionFind(range(5))
    sets.union(0, 1)
    sets.union(1, 2)
    assert sets.connected(0, 2)  # 0 ~ 1 and 1 ~ 2 give 0 ~ 2
    assert sorted(sorted(c) for c in sets.classes()) == [[0, 1, 2], [3], [4]]


def test_add_twice_keeps_the_class():
    sets = UnionFind([1, 2])
    sets.union(1, 2)
    sets.add(1)
    assert sets.connected(1, 2)


def test_find_compresses_the_path():
    sets = UnionFind(range(4))
    # Build the chain 3 -> 2 -> 1 -> 0 by hand, then let find() flatten it.
    sets._parent.update({1: 0, 2: 1, 3: 2})
    assert sets.find(3) == 0
    assert all(sets._parent[x] == 0 for x in range(4))


def test_unknown_element_raises():
    with pytest.raises(KeyError):
        UnionFind([1]).find(2)


def test_classes_match_networkx_components():
    rng = random.Random(7)
    sets = UnionFind(range(30))
    graph = nx.empty_graph(30)
    for _ in range(20):
        a, b = rng.randrange(30), rng.randrange(30)
        sets.union(a, b)
        graph.add_edge(a, b)
    expected = {frozenset(c) for c in nx.connected_components(graph)}
    assert set(sets.classes()) == expected


# --- M4: components of a road network ---


def test_no_roads_no_components():
    assert road_components([]) == []


def test_one_road_is_one_component(board):
    u, v = board.edges[0]
    assert road_components([board.edges[0]]) == [frozenset({u, v})]


def test_a_ring_is_one_component(board):
    assert road_components(_ring(board, ORIGIN)) == [frozenset(board.vertices_of(ORIGIN))]


def test_two_far_rings_are_two_components(board):
    far = Cube(-2, 0, 2)  # a corner hex, it shares no vertex with the center hex
    components = road_components(_ring(board, ORIGIN) | _ring(board, far))
    assert len(components) == 2
    assert set(components) == {frozenset(board.vertices_of(ORIGIN)), frozenset(board.vertices_of(far))}


def test_components_are_sorted_by_smallest_vertex(board):
    components = road_components(_ring(board, ORIGIN) | _ring(board, Cube(-2, 0, 2)))
    assert [min(c) for c in components] == sorted(min(c) for c in components)


def test_components_match_networkx_on_random_roads(board):
    rng = random.Random(2026)
    for _ in range(20):
        roads = rng.sample(board.edges, rng.randint(1, 20))
        expected = {frozenset(c) for c in nx.connected_components(nx.Graph([tuple(e) for e in roads]))}
        assert set(road_components(roads)) == expected


def test_successful_unions_count_a_spanning_forest(board):
    """Each union that merges two classes is an edge of a spanning forest: |V| - c of them."""
    rng = random.Random(5)
    roads = rng.sample(board.edges, 15)
    vertices = {v for edge in roads for v in edge}
    sets = UnionFind(vertices)
    merges = sum(sets.union(*edge) for edge in roads)
    assert merges == len(vertices) - len(road_components(roads))


# --- M5: longest road ---


def test_no_roads_has_length_zero():
    assert longest_road([]) == 0
    assert longest_trail([]) == ()


def test_one_road_has_length_one(board):
    assert longest_road([board.edges[0]]) == 1


def test_a_path_counts_every_road(board):
    corners = board.vertices_of(ORIGIN)
    assert longest_road(_path(*corners)) == 5  # 5 sides of the center hex


def test_a_cycle_counts_every_road(board):
    assert longest_road(_ring(board, ORIGIN)) == 6


def test_a_branch_counts_only_two_arms(board):
    """A vertex of degree 3 with arms of 3, 2 and 1 roads: a trail uses only two arms."""
    corners = board.vertices_of(ORIGIN)
    center = corners[0]
    outside = next(iter(board.neighbors(center) - set(corners)))
    beyond = min(board.neighbors(outside) - {center})
    roads = (
        _path(corners[3], corners[2], corners[1], center)  # 3 roads around the center hex
        | _path(center, outside, beyond)  # 2 roads outwards
        | _path(center, corners[5])  # 1 road
    )
    assert longest_road(roads) == 5
    # One more road on the short arm gives arms of 3, 2 and 2: still 3 + 2.
    assert longest_road(roads | _path(corners[5], corners[4])) == 5


def test_a_cycle_with_a_tail(board):
    corners = board.vertices_of(ORIGIN)
    center = corners[0]
    outside = next(iter(board.neighbors(center) - set(corners)))
    beyond = min(board.neighbors(outside) - {center})
    assert longest_road(_ring(board, ORIGIN) | _path(center, outside, beyond)) == 8


def test_two_hexes_have_an_euler_trail(board):
    """11 roads with exactly 2 vertices of odd degree: one trail uses all of them."""
    roads = _ring(board, ORIGIN) | _ring(board, neighbor(ORIGIN, 0))
    assert len(roads) == 11
    assert longest_road(roads) == 11


def test_three_hexes_around_a_vertex_leave_one_road_out(board):
    """15 roads with 4 vertices of odd degree: no trail uses all of them, 14 is the best."""
    roads = _ring(board, ORIGIN) | _ring(board, neighbor(ORIGIN, 0)) | _ring(board, neighbor(ORIGIN, 1))
    assert len(roads) == 15
    assert longest_road(roads) == 14


def test_the_trail_is_made_of_the_roads_without_repeats(board):
    roads = _ring(board, ORIGIN) | _ring(board, neighbor(ORIGIN, 0))
    trail = longest_trail(roads)
    assert _is_trail_of(trail, roads)
    assert len(trail) - 1 == longest_road(roads)


def test_two_components_count_the_longer_one(board):
    corners = board.vertices_of(Cube(-2, 0, 2))
    roads = _ring(board, ORIGIN) | _path(corners[0], corners[1], corners[2])
    assert longest_road(roads) == 6


def test_a_rival_building_cuts_the_road(board):
    corners = board.vertices_of(ORIGIN)
    roads = _path(*corners)  # corners[0] - corners[1] - ... - corners[5]
    assert longest_road(roads, blocked={corners[2]}) == 3  # 2 roads before it, 3 after


def test_a_rival_building_at_the_end_does_not_cut(board):
    corners = board.vertices_of(ORIGIN)
    assert longest_road(_path(*corners), blocked={corners[0]}) == 5


def test_a_rival_building_opens_a_cycle(board):
    """The trail may start and end at the rival's vertex, but not pass through it."""
    corners = board.vertices_of(ORIGIN)
    roads = _ring(board, ORIGIN) | _path(corners[0], next(iter(board.neighbors(corners[0]) - set(corners))))
    assert longest_road(roads) == 7
    assert longest_road(roads, blocked={corners[0]}) == 6


def test_longest_road_matches_brute_force_on_branching_networks(board):
    rng = random.Random(14)
    for _ in range(12):
        roads = _random_network(board, 10, rng)
        trail = longest_trail(roads)
        assert _is_trail_of(trail, roads)
        assert len(trail) - 1 == _brute_force_longest(roads)


def test_longest_road_matches_brute_force_on_networks_with_cycles(board):
    rng = random.Random(41)
    with_cycles = 0
    for _ in range(12):
        roads = _cyclic_network(board, rng)
        vertices = {v for edge in roads for v in edge}
        if len(roads) - len(vertices) + len(road_components(roads)) > 0:
            with_cycles += 1
        trail = longest_trail(roads)
        assert _is_trail_of(trail, roads)
        assert len(trail) - 1 == _brute_force_longest(roads)
    assert with_cycles >= 6  # the sample really has cycles


def test_the_result_does_not_depend_on_the_order_of_the_roads(board):
    roads = list(_ring(board, ORIGIN) | _ring(board, neighbor(ORIGIN, 0)))
    first = longest_trail(roads)
    random.Random(3).shuffle(roads)
    assert longest_trail(roads) == first
