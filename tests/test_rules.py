import pytest

from game.board import Board
from game.rules import DISTANCE_RULE, VERTEX_OCCUPIED, validate_settlement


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
    from game.coordinates import Cube

    bogus = Cube(100, 0, -100)
    with pytest.raises(ValueError):
        validate_settlement(board, {}, 0, bogus)
