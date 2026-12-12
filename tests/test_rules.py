import pytest

from game.board import Board
from game.coordinates import Cube
from game.rules import (
    DISTANCE_RULE,
    NO_SETTLEMENT_TO_UPGRADE,
    NOT_CONNECTED,
    VERTEX_OCCUPIED,
    validate_city,
    validate_settlement,
)

CENTER = Cube(2, -1, -1)


@pytest.fixture(scope="module")
def board():
    return Board()


def _far_vertex(board, *taken):
    """A vertex that is neither in `taken` nor adjacent to any of them."""
    blocked = set(taken)
    for t in taken:
        blocked |= board.neighbors(t)
    return next(v for v in board.vertices if v not in blocked)


def test_empty_board_allows_any_vertex(board):
    assert all(validate_settlement(board, {}, 0, v) == [] for v in board.vertices)


def test_occupied_vertex_is_rejected(board):
    v = board.vertices[0]
    errors = validate_settlement(board, {v: 1}, 0, v)
    assert VERTEX_OCCUPIED in errors


def test_neighbor_of_a_settlement_breaks_the_distance_rule(board):
    v = board.vertices[0]
    for w in board.neighbors(v):
        assert validate_settlement(board, {v: 1}, 0, w) == [DISTANCE_RULE]


def test_distance_rule_applies_to_own_settlements_too(board):
    v = board.vertices[0]
    w = next(iter(board.neighbors(v)))
    assert DISTANCE_RULE in validate_settlement(board, {v: 0}, 0, w)


def test_two_edges_away_is_valid(board):
    v = board.vertices[0]
    far = _far_vertex(board, v)
    assert validate_settlement(board, {v: 1}, 0, far) == []


def test_settlement_rejects_only_the_violated_rule(board):
    v = board.vertices[0]
    errors = validate_settlement(board, {v: 1}, 0, v)
    assert DISTANCE_RULE not in errors  # a vertex is not its own neighbor


def test_unknown_vertex_raises(board):
    bogus = Cube(100, 0, -100)
    with pytest.raises(ValueError):
        validate_settlement(board, {}, 0, bogus)


def test_after_setup_a_settlement_needs_an_own_road(board):
    assert validate_settlement(board, {}, 0, CENTER, roads={}, initial=False) == [
        NOT_CONNECTED
    ]


def test_after_setup_an_own_road_connects_the_settlement(board):
    n0 = next(iter(board.neighbors(CENTER)))
    roads = {frozenset({CENTER, n0}): 0}
    assert validate_settlement(board, {}, 0, CENTER, roads=roads, initial=False) == []


def test_a_rival_road_does_not_connect_the_settlement(board):
    n0 = next(iter(board.neighbors(CENTER)))
    roads = {frozenset({CENTER, n0}): 1}
    assert validate_settlement(board, {}, 0, CENTER, roads=roads, initial=False) == [
        NOT_CONNECTED
    ]


def test_in_setup_no_road_is_needed(board):
    assert validate_settlement(board, {}, 0, CENTER, roads={}, initial=True) == []
    assert validate_settlement(board, {}, 0, CENTER) == []


def test_every_broken_settlement_rule_is_reported(board):
    assert validate_settlement(
        board, {CENTER: 1}, 0, CENTER, roads={}, initial=False
    ) == [VERTEX_OCCUPIED, NOT_CONNECTED]


def test_city_on_own_settlement_is_valid(board):
    assert validate_city(board, {CENTER: 0}, set(), 0, CENTER) == []


def test_city_needs_an_own_settlement(board):
    assert validate_city(board, {}, set(), 0, CENTER) == [NO_SETTLEMENT_TO_UPGRADE]
    assert validate_city(board, {CENTER: 1}, set(), 0, CENTER) == [
        NO_SETTLEMENT_TO_UPGRADE
    ]


def test_a_city_cannot_be_upgraded_again(board):
    assert validate_city(board, {CENTER: 0}, {CENTER}, 0, CENTER) == [
        NO_SETTLEMENT_TO_UPGRADE
    ]


def test_city_on_unknown_vertex_raises(board):
    with pytest.raises(ValueError):
        validate_city(board, {}, set(), 0, Cube(100, 0, -100))
