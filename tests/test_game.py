from collections import Counter

import pytest

from game.board import Board
from game.game import NOT_YOUR_TURN, WRONG_PHASE, Game, IllegalMove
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


def _road_from(board, v):
    """An edge that touches v."""
    return frozenset({v, min(board.neighbors(v))})


def test_new_game_deals_the_six_resources(board):
    game = Game(board, seed=1)
    assert set(game.resources) == set(board.hexes)
    assert Counter(game.resources.values()) == {
        "lumber": 4, "wool": 4, "grain": 4, "brick": 3, "ore": 3, "desert": 1,
    }
    desert = next(h for h, resource in game.resources.items() if resource == "desert")
    assert set(game.numbers) == set(board.hexes) - {desert}


def test_same_seed_gives_the_same_board(board):
    first, second = Game(board, seed=7), Game(board, seed=7)
    assert first.resources == second.resources
    assert first.numbers == second.numbers


def test_games_without_a_seed_differ(board):
    deals = {tuple(sorted(Game(board).resources.items())) for _ in range(5)}
    assert len(deals) > 1


def test_turn_order_two_players(board):
    assert Game(board).turn_order == [0, 1, 1, 0]


def test_turn_order_three_players(board):
    assert Game(board, num_players=3).turn_order == [0, 1, 2, 2, 1, 0]


def test_methods_belong_to_the_class(board):
    game = Game(board)
    assert game.current_player == 0
    assert callable(game.place_settlement)


def test_settlement_waits_for_its_road(board):
    game = Game(board)
    v = board.vertices[0]
    game.place_settlement(0, v)
    assert game.settlements == {v: 0}
    assert game.current_player == 0
    game.place_road(0, _road_from(board, v))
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
    game.place_road(0, _road_from(board, v))
    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(1, v)
    assert VERTEX_OCCUPIED in exc.value.codes
    assert game.turn_index == 1
    assert game.current_player == 1


def test_distance_rule_is_reported(board):
    game = Game(board)
    v = board.vertices[0]
    game.place_settlement(0, v)
    game.place_road(0, _road_from(board, v))
    neighbor = next(iter(board.neighbors(v)))
    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(1, neighbor)
    assert exc.value.codes == [DISTANCE_RULE]


def test_full_initial_phase_then_first_turn(board):
    game = Game(board)
    vertices = _far_vertices(board, 5)
    for player, vertex in zip(game.turn_order, vertices):
        game.place_settlement(player, vertex)
        game.place_road(player, _road_from(board, vertex))
    assert game.phase == "roll"
    assert game.current_player == 0
    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(0, vertices[4])
    assert exc.value.codes == [WRONG_PHASE]
