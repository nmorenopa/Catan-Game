"""Tests for N13: the bank trade 4:1 is I' = (I - c) + g, and Game.trade applies it in build."""

import pytest

from game.board import Board
from game.costs import (
    BRICK,
    GRAIN,
    LUMBER,
    ORE,
    TRADE_RATE,
    WOOL,
    bank_trade,
    empty_inventory,
    receive,
)
from game.game import (
    BUILD,
    FINISHED,
    GAME_OVER,
    NOT_YOUR_TURN,
    SAME_RESOURCE,
    WRONG_PHASE,
    Game,
    IllegalMove,
)
from game.rules import NOT_ENOUGH_RESOURCES
from test_roads import _after_setup, _building_turn


@pytest.fixture(scope="module")
def board():
    return Board()


def test_bank_trade_takes_four_and_gives_one():
    inventory = receive(empty_inventory(), {BRICK: 5})
    assert bank_trade(inventory, BRICK, ORE) == {**empty_inventory(), BRICK: 1, ORE: 1}


def test_bank_trade_does_not_mutate_original_inventory():
    inventory = receive(empty_inventory(), {BRICK: 4, LUMBER: 2})
    snapshot = dict(inventory)

    bank_trade(inventory, BRICK, ORE)

    assert inventory == snapshot


def test_bank_trade_with_fewer_than_four_cards_raises_value_error():
    inventory = receive(empty_inventory(), {BRICK: TRADE_RATE - 1})

    with pytest.raises(ValueError):
        bank_trade(inventory, BRICK, ORE)


def test_bank_trade_reduces_total_cards_by_trade_rate_minus_one():
    inventory = receive(empty_inventory(), {BRICK: 5, LUMBER: 2, WOOL: 1})

    result = bank_trade(inventory, BRICK, GRAIN)

    assert sum(result.values()) == sum(inventory.values()) - (TRADE_RATE - 1)


def test_game_trade_in_build_phase_updates_inventory(board):
    game = _building_turn(board)
    player = game.current_player
    assert player is not None
    game.inventories[player] = receive(empty_inventory(), {BRICK: 5, WOOL: 1})

    game.trade(player, BRICK, ORE)

    assert game.inventories[player] == {
        **empty_inventory(),
        BRICK: 1,
        WOOL: 1,
        ORE: 1,
    }


def test_game_trade_twice_in_one_turn_keeps_build_and_the_rival_inventory(board):
    game = _building_turn(board)
    game.inventories[0] = receive(empty_inventory(), {BRICK: 8})
    rival_before = dict(game.inventories[1])

    game.trade(0, BRICK, ORE)
    game.trade(0, BRICK, GRAIN)

    assert game.inventories[0] == {**empty_inventory(), ORE: 1, GRAIN: 1}
    assert game.inventories[1] == rival_before
    assert game.phase == BUILD
    assert game.current_player == 0


def test_game_trade_with_three_cards_raises_not_enough_resources_and_keeps_inventory(board):
    game = _building_turn(board)
    player = game.current_player
    assert player is not None
    game.inventories[player] = receive(empty_inventory(), {BRICK: 3})
    before = dict(game.inventories[player])

    with pytest.raises(IllegalMove) as exc_info:
        game.trade(player, BRICK, ORE)

    assert exc_info.value.codes == [NOT_ENOUGH_RESOURCES]
    assert game.inventories[player] == before


def test_game_trade_same_resource_raises_same_resource(board):
    game = _building_turn(board)
    player = game.current_player
    assert player is not None
    game.inventories[player] = receive(empty_inventory(), {BRICK: 4})

    with pytest.raises(IllegalMove) as exc_info:
        game.trade(player, BRICK, BRICK)

    assert exc_info.value.codes == [SAME_RESOURCE]


def test_game_trade_same_resource_and_insufficient_cards_reports_both_codes(board):
    game = _building_turn(board)
    player = game.current_player
    assert player is not None
    game.inventories[player] = receive(empty_inventory(), {BRICK: 2})

    with pytest.raises(IllegalMove) as exc_info:
        game.trade(player, BRICK, BRICK)

    assert exc_info.value.codes == [SAME_RESOURCE, NOT_ENOUGH_RESOURCES]


def test_game_trade_by_opponent_raises_not_your_turn(board):
    game = _building_turn(board)
    assert game.current_player is not None
    rival = (game.current_player + 1) % game.num_players
    game.inventories[rival] = receive(empty_inventory(), {BRICK: 4})

    with pytest.raises(IllegalMove) as exc_info:
        game.trade(rival, BRICK, ORE)

    assert exc_info.value.codes == [NOT_YOUR_TURN]


def test_game_trade_in_setup_phase_raises_wrong_phase():
    game = Game(seed=0)
    player = game.current_player
    assert player is not None
    game.inventories[player] = receive(empty_inventory(), {BRICK: 4})

    with pytest.raises(IllegalMove) as exc_info:
        game.trade(player, BRICK, ORE)

    assert exc_info.value.codes == [WRONG_PHASE]


def test_game_trade_in_roll_phase_raises_wrong_phase(board):
    game = _after_setup(board)
    player = game.current_player
    assert player is not None
    game.inventories[player] = receive(empty_inventory(), {BRICK: 4})

    with pytest.raises(IllegalMove) as exc_info:
        game.trade(player, BRICK, ORE)

    assert exc_info.value.codes == [WRONG_PHASE]


def test_game_trade_when_game_over_raises_game_over(board):
    game = _building_turn(board)
    player = game.current_player
    assert player is not None
    game.inventories[player] = receive(empty_inventory(), {BRICK: 4})
    game.phase = FINISHED

    with pytest.raises(IllegalMove) as exc_info:
        game.trade(player, BRICK, ORE)

    assert exc_info.value.codes == [GAME_OVER]


def test_game_trade_with_invented_resource_raises_value_error(board):
    game = _building_turn(board)
    player = game.current_player
    assert player is not None
    game.inventories[player] = receive(empty_inventory(), {BRICK: 4})

    with pytest.raises(ValueError):
        game.trade(player, "gold", ORE)

    with pytest.raises(ValueError):
        game.trade(player, BRICK, "gold")
