from collections import Counter

import pytest

from game.board import Board
from game.coordinates import DIRECTIONS, ORIGIN, Cube
from game.dice import OUTCOMES, SUM_CLASSES, hexes_by_number, ways
from game.resources import NUMBER_TOKENS, deal


@pytest.fixture(scope="module")
def board():
    return Board()


# --- M8: which hexes touch a vertex, which vertices a hex has ---


def test_a_hex_has_six_different_corners(board):
    for h in board.hexes:
        corners = board.vertices_of(h)
        assert len(set(corners)) == 6
        assert set(corners) <= set(board.vertices)


def test_consecutive_corners_share_a_side(board):
    edges = set(board.edges)
    for h in board.hexes:
        corners = board.vertices_of(h)
        assert all(frozenset({corners[k], corners[(k + 1) % 6]}) in edges for k in range(6))


def test_hexes_of_and_vertices_of_are_inverse_relations(board):
    for h in board.hexes:
        for v in board.vertices:
            assert (v in board.vertices_of(h)) == (h in board.hexes_of(v))


def test_double_counting_the_incidences(board):
    """Sum over hexes of 6 corners = sum over vertices of their hexes = |K| = 114."""
    by_hex = sum(len(board.vertices_of(h)) for h in board.hexes)
    by_vertex = sum(len(board.hexes_of(v)) for v in board.vertices)
    assert by_hex == by_vertex == 6 * 19


def test_vertices_touch_one_two_or_three_hexes(board):
    sizes = Counter(len(board.hexes_of(v)) for v in board.vertices)
    assert sizes == {1: 18, 2: 12, 3: 24}


def test_a_center_vertex_touches_three_hexes(board):
    assert board.hexes_of(Cube(2, -1, -1)) == {ORIGIN, DIRECTIONS[0], DIRECTIONS[1]}


def test_the_center_hex_has_the_six_center_corners(board):
    assert set(board.vertices_of(ORIGIN)) == {v for v in board.vertices if ORIGIN in board.hexes_of(v)}


def test_hexes_of_unknown_vertex_raises(board):
    with pytest.raises(ValueError):
        board.hexes_of(Cube(100, 0, -100))


def test_vertices_of_unknown_hex_raises(board):
    with pytest.raises(ValueError):
        board.vertices_of(Cube(5, 0, -5))


# --- M8: classes of the sum of two dice ---


def test_there_are_36_outcomes():
    assert len(OUTCOMES) == len(set(OUTCOMES)) == 36


def test_one_class_per_sum_from_2_to_12():
    assert sorted(SUM_CLASSES) == list(range(2, 13))


def test_the_classes_are_a_partition_of_the_outcomes():
    members = [outcome for cls in SUM_CLASSES.values() for outcome in cls]
    assert len(members) == len(set(members)) == 36
    assert set(members) == set(OUTCOMES)


@pytest.mark.parametrize("total", range(2, 13))
def test_ways_follows_the_closed_formula(total):
    assert ways(total) == 6 - abs(total - 7)


def test_the_class_of_seven():
    assert SUM_CLASSES[7] == {(1, 6), (2, 5), (3, 4), (4, 3), (5, 2), (6, 1)}


def test_seven_is_the_most_likely_sum():
    assert max(range(2, 13), key=ways) == 7


def test_impossible_sums_have_no_ways():
    assert ways(1) == ways(13) == 0


def test_the_ways_add_up_to_36():
    assert sum(ways(total) for total in range(2, 13)) == 36


# --- M8: production map, hexes by number token ---


@pytest.mark.parametrize("seed", [0, 1, 42])
def test_hexes_by_number_partition_the_land(board, seed):
    _, numbers = deal(board, seed)
    groups = hexes_by_number(numbers)
    assert set(groups) == set(NUMBER_TOKENS)
    assert 7 not in groups
    assert {s: len(hs) for s, hs in groups.items()} == Counter(NUMBER_TOKENS)
    members = [h for hs in groups.values() for h in hs]
    assert len(members) == len(set(members)) == 18
    assert set(members) == set(numbers)


def test_hexes_by_number_on_a_small_map():
    a, b, c = Cube(0, 0, 0), Cube(1, 0, -1), Cube(0, 1, -1)
    assert hexes_by_number({a: 6, b: 8, c: 6}) == {6: {a, c}, 8: {b}}
