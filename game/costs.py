"""Building costs and player inventories.

Let R = {brick, lumber, wool, grain, ore}. An inventory is a function
I: R -> N (how many cards of each resource a player holds) and a cost is a function
c: R -> N. A resource missing from a dict means its value is 0.
"""

from collections.abc import Mapping

BRICK = "brick"
LUMBER = "lumber"
WOOL = "wool"
GRAIN = "grain"
ORE = "ore"

RESOURCES: tuple[str, ...] = (BRICK, LUMBER, WOOL, GRAIN, ORE)

ROAD = "road"
SETTLEMENT = "settlement"
CITY = "city"

COSTS: dict[str, dict[str, int]] = {
    ROAD: {BRICK: 1, LUMBER: 1},
    SETTLEMENT: {BRICK: 1, LUMBER: 1, WOOL: 1, GRAIN: 1},
    CITY: {ORE: 3, GRAIN: 2},
}

TRADE_RATE = 4  # cards of one resource the bank asks for one card of another


def empty_inventory() -> dict[str, int]:
    """The zero function I(r) = 0 for every r in R."""
    return {r: 0 for r in RESOURCES}


def can_afford(inventory: Mapping[str, int], cost: Mapping[str, int]) -> bool:
    """For all r in R: I(r) >= c(r). A universal quantifier over the finite set R,
    i.e. the pointwise (product) order on functions R -> N."""
    return all(inventory.get(r, 0) >= amount for r, amount in cost.items())


def pay(inventory: Mapping[str, int], cost: Mapping[str, int]) -> dict[str, int]:
    """The pointwise difference I - c, as a NEW inventory (the input is not changed).

    Raises ValueError if not can_afford(inventory, cost): I - c would leave N."""
    if not can_afford(inventory, cost):
        raise ValueError("Insufficient resources to pay cost")

    result = dict(inventory)
    for r, amount in cost.items():
        result[r] = result.get(r, 0) - amount
    return result


def receive(inventory: Mapping[str, int], gains: Mapping[str, int]) -> dict[str, int]:
    """The pointwise sum I + g, as a NEW inventory (the inverse of pay)."""
    result = dict(inventory)
    for r, amount in gains.items():
        result[r] = result.get(r, 0) + amount
    return result


def bank_trade(inventory: Mapping[str, int], give: str, get: str) -> dict[str, int]:
    """Bank trade 4:1 as composition of pointwise operations on functions R -> N:
    I' = (I - c) + g with c = {give: TRADE_RATE} and g = {get: 1}.

    Raises ValueError if not can_afford(inventory, c), as pay does."""
    cost = {give: TRADE_RATE}
    gain = {get: 1}
    return receive(pay(inventory, cost), gain)
