import pytest

from game.board import Board
from game.game import INITIAL_PHASE_OVER, NOT_YOUR_TURN, Game, IllegalMove
from game.rules import DISTANCE_RULE, VERTEX_OCCUPIED


@pytest.fixture(scope="module")
def board():
    return Board()


def _far_vertices(board, count):
    """Pick `count` vertices that are pairwise non-adjacent and distinct."""
    chosen = []
    blocked = set()
    for v in board.vertices:
        if v in blocked:
            continue
        chosen.append(v)
        blocked.add(v)
        blocked |= board.neighbors(v)
        if len(chosen) == count:
            return chosen
    raise AssertionError("not enough spaced vertices")


def test_turn_order_two_players(board):
    assert Game(board).turn_order == [0, 1, 1, 0]


def test_turn_order_three_players(board):
    assert Game(board, num_players=3).turn_order == [0, 1, 2, 2, 1, 0]


def test_methods_belong_to_the_class(board):
    game = Game(board)
    assert game.current_player == 0
    assert callable(game.place_settlement)


def test_place_settlement_records_and_advances_turn(board):
    game = Game(board)
    v = board.vertices[0]
    game.place_settlement(0, v)
    assert game.settlements == {v: 0}
    assert game.current_player == 1


def test_wrong_player_is_rejected_without_changes(board):
    game = Game(board)
    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(1, board.vertices[0])
    assert exc.value.codes == [NOT_YOUR_TURN]
    assert game.settlements == {}
    assert game.turn_index == 0


def test_rule_violation_is_rejected_without_changes(board):
    game = Game(board)
    v = board.vertices[0]
    game.place_settlement(0, v)
    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(1, v)
    assert VERTEX_OCCUPIED in exc.value.codes
    assert game.turn_index == 1
    assert game.current_player == 1


def test_distance_rule_is_reported(board):
    game = Game(board)
    v = board.vertices[0]
    game.place_settlement(0, v)
    neighbor = next(iter(board.neighbors(v)))
    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(1, neighbor)
    assert exc.value.codes == [DISTANCE_RULE]


def test_full_initial_phase_then_over(board):
    game = Game(board)
    vertices = _far_vertices(board, 5)
    for player, vertex in zip(game.turn_order, vertices):
        game.place_settlement(player, vertex)
    assert game.current_player is None
    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(0, vertices[4])
    assert exc.value.codes == [INITIAL_PHASE_OVER]
