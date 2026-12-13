"""Tests for N13: POST /trade exchanges 4 cards of one resource for 1 of another."""

import pytest

from api.routes import games_store
from game.costs import BRICK, ORE, TRADE_RATE, empty_inventory
from test_api_turns import (
    assert_error,
    client,
    give,
    new_game,
    play_setup,
    post,
    rolled,
)


def test_trade_returns_200_and_updates_player_resources():
    game = new_game()
    rolled(game)
    games_store[game["id"]].inventories[0] = empty_inventory()
    give(game, 0, {BRICK: 5})

    response = post(game, "trade", player=0, give=BRICK, get=ORE)

    assert response.status_code == 200
    state = response.json()
    assert state["players"][0]["resources"] == {
        **empty_inventory(),
        BRICK: 1,
        ORE: 1,
    }


def test_trade_without_enough_resources_returns_400():
    game = new_game()
    rolled(game)
    games_store[game["id"]].inventories[0] = empty_inventory()
    give(game, 0, {BRICK: TRADE_RATE - 1})

    response = post(game, "trade", player=0, give=BRICK, get=ORE)

    assert_error(response, ["NOT_ENOUGH_RESOURCES"])


def test_trade_same_resource_returns_400():
    game = new_game()
    rolled(game)
    give(game, 0, {BRICK: TRADE_RATE})

    response = post(game, "trade", player=0, give=BRICK, get=BRICK)

    assert_error(response, ["SAME_RESOURCE"])


def test_trade_by_rival_returns_not_your_turn():
    game = new_game()
    rolled(game)
    give(game, 1, {BRICK: TRADE_RATE})

    response = post(game, "trade", player=1, give=BRICK, get=ORE)

    assert_error(response, ["NOT_YOUR_TURN"])


def test_trade_before_rolling_returns_wrong_phase():
    game = new_game()
    play_setup(game)
    give(game, 0, {BRICK: TRADE_RATE})

    response = post(game, "trade", player=0, give=BRICK, get=ORE)

    assert_error(response, ["WRONG_PHASE"])


@pytest.mark.parametrize(
    ("give_res", "get_res"),
    [
        ("gold", ORE),
        ("desert", ORE),
        (BRICK, "gold"),
        (BRICK, "desert"),
    ],
)
def test_trade_with_invalid_resource_returns_422(give_res, get_res):
    game = new_game()
    rolled(game)

    response = post(game, "trade", player=0, give=give_res, get=get_res)

    assert response.status_code == 422


def test_trade_on_unknown_game_returns_404_game_not_found():
    response = client.post(
        "/api/games/does-not-exist/trade",
        json={"player": 0, "give": BRICK, "get": ORE},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "GAME_NOT_FOUND"}
