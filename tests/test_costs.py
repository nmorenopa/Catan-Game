import pytest

from game.costs import (
    CITY,
    COSTS,
    RESOURCES,
    ROAD,
    SETTLEMENT,
    can_afford,
    empty_inventory,
    pay,
)
from game.game import Game


def test_costs_match_the_rules() -> None:
    assert COSTS[ROAD] == {"brick": 1, "lumber": 1}
    assert COSTS[SETTLEMENT] == {"brick": 1, "lumber": 1, "wool": 1, "grain": 1}
    assert COSTS[CITY] == {"ore": 3, "grain": 2}


def test_empty_inventory_is_zero_on_every_resource() -> None:
    inv = empty_inventory()
    assert set(inv.keys()) == set(RESOURCES)
    assert all(amount == 0 for amount in inv.values())


def test_exact_amount_is_affordable() -> None:
    inv = empty_inventory() | COSTS[CITY]
    assert can_afford(inv, COSTS[CITY]) is True


def test_one_card_short_is_not_affordable() -> None:
    inv = empty_inventory() | {"ore": 3, "grain": 1}
    assert can_afford(inv, COSTS[CITY]) is False


def test_empty_cost_is_always_affordable() -> None:
    assert can_afford(empty_inventory(), {}) is True


def test_pay_subtracts_pointwise() -> None:
    inv = empty_inventory() | {"brick": 2, "lumber": 1, "wool": 3}
    remaining = pay(inv, COSTS[ROAD])
    assert remaining == empty_inventory() | {"brick": 1, "lumber": 0, "wool": 3}


def test_pay_does_not_mutate_the_input() -> None:
    inv = empty_inventory() | {"brick": 2, "lumber": 2}
    original = dict(inv)
    pay(inv, COSTS[ROAD])
    assert inv == original


def test_pay_accepts_a_cost_with_a_resource_missing_from_the_inventory() -> None:
    # A missing key means 0 cards, so a zero cost on it is payable.
    assert pay({"ore": 3}, {"ore": 3, "wool": 0}) == {"ore": 0, "wool": 0}


def test_pay_without_enough_raises() -> None:
    with pytest.raises(ValueError):
        pay(empty_inventory(), COSTS[ROAD])


def test_each_player_has_an_independent_inventory() -> None:
    game = Game(seed=1)
    game.inventories[0]["ore"] += 2
    assert game.inventories[1]["ore"] == 0