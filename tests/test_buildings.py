import pytest

from game.board import Board
from game.costs import CITY, COSTS, SETTLEMENT, empty_inventory, receive
from game.game import FINISHED, WRONG_PHASE, Game, IllegalMove, production
from game.rules import NO_SETTLEMENT_TO_UPGRADE, NOT_CONNECTED, NOT_ENOUGH_RESOURCES
from test_roads import _after_setup, _building_turn, _chain


@pytest.fixture(scope="module")
def board():
    return Board()


def _far_vertex(board, *taken):
    """A vertex that is neither in `taken` nor adjacent to any of them."""
    blocked = set(taken)
    for t in taken:
        blocked |= board.neighbors(t)
    return next(v for v in board.vertices if v not in blocked)


# --- settlements after setup ---
def test_build_settlement_at_the_end_of_own_roads(board):
    game = _building_turn(board)
    game.inventories[0] = receive(
        game.inventories[0], COSTS[SETTLEMENT] | {"brick": 3, "lumber": 3}
    )
    road1, road2 = _chain(board, game, 0, 2)
    game.place_road(0, road1)
    game.place_road(0, road2)
    (end,) = road2 - road1  # the last vertex of the chain, 3 edges away from the settlement
    before = dict(game.inventories[0])

    game.place_settlement(0, end)

    assert game.settlements[end] == 0
    assert game.inventories[0] == {
        r: before[r] - COSTS[SETTLEMENT].get(r, 0) for r in before
    }
    assert game.victory_points()[0] == 3


def test_settlement_without_a_road_is_not_connected(board):
    game = _building_turn(board)
    game.inventories[0] = receive(game.inventories[0], COSTS[SETTLEMENT])
    far = _far_vertex(board, *game.settlements)

    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(0, far)

    assert exc.value.codes == [NOT_CONNECTED]


def test_settlement_without_resources_fails(board):
    game = _building_turn(board)
    game.inventories[0] = receive(game.inventories[0], {"brick": 2, "lumber": 2})
    road1, road2 = _chain(board, game, 0, 2)
    game.place_road(0, road1)
    game.place_road(0, road2)
    (end,) = road2 - road1
    game.inventories[0] = empty_inventory()

    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(0, end)

    assert exc.value.codes == [NOT_ENOUGH_RESOURCES]


def test_settlement_before_rolling_is_wrong_phase(board):
    game = _after_setup(board)
    game.inventories[0] = receive(game.inventories[0], COSTS[SETTLEMENT])
    far = _far_vertex(board, *game.settlements)

    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(0, far)

    assert exc.value.codes == [WRONG_PHASE]


def test_a_settlement_cuts_the_rival_longest_road(board):
    game = _building_turn(board)
    chain = _chain(board, game, 1, 5)
    for edge in chain:
        game.roads[edge] = 1
    game.longest_road_holder = 1

    (start,) = chain[0] - chain[1]
    path = [start]
    for edge in chain:
        (nxt,) = edge - {path[-1]}
        path.append(nxt)

    cut, x = next(
        (v, w)
        for v in path[1:-2]
        if v not in game.settlements and board.neighbors(v).isdisjoint(game.settlements)
        for w in board.neighbors(v)
        if w not in path and w not in game.settlements
    )
    game.roads[frozenset({cut, x})] = 0
    game.inventories[0] = receive(game.inventories[0], COSTS[SETTLEMENT])

    game.place_settlement(0, cut)

    assert game.settlements[cut] == 0
    assert game.longest_road_holder is None


# --- cities ---
def test_upgrade_own_settlement_to_city(board):
    game = _building_turn(board)
    vertex = next(v for v, owner in game.settlements.items() if owner == 0)
    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])
    before = dict(game.inventories[0])

    game.upgrade_to_city(0, vertex)

    assert vertex in game.cities
    assert game.settlements[vertex] == 0
    assert game.inventories[0] == {
        r: before[r] - COSTS[CITY].get(r, 0) for r in before
    }
    assert game.victory_points()[0] == 3


def test_city_doubles_the_production(board):
    game = _building_turn(board)
    vertex = next(v for v, owner in game.settlements.items() if owner == 0)
    # A hex of the vertex with a number token (the desert has none).
    hex_cube = next(h for h in sorted(board.hexes_of(vertex)) if h in game.numbers)
    number = game.numbers[hex_cube]
    resource = game.resources[hex_cube]
    # Hexes of the vertex that pay that resource on that number: usually 1.
    paying = sum(
        1
        for h in board.hexes_of(vertex)
        if game.numbers.get(h) == number and game.resources[h] == resource
    )

    before = production(
        board,
        game.resources,
        game.numbers,
        game.settlements,
        game.cities,
        number,
        game.num_players,
    )

    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])
    game.upgrade_to_city(0, vertex)

    after = production(
        board,
        game.resources,
        game.numbers,
        game.settlements,
        game.cities,
        number,
        game.num_players,
    )

    # Each paying hex now gives 2 cards to the vertex instead of 1.
    assert after[0][resource] == before[0][resource] + paying


def test_city_on_rival_settlement_is_rejected(board):
    game = _building_turn(board)
    rival_vertex = next(v for v, owner in game.settlements.items() if owner == 1)
    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])

    with pytest.raises(IllegalMove) as exc:
        game.upgrade_to_city(0, rival_vertex)

    assert exc.value.codes == [NO_SETTLEMENT_TO_UPGRADE]


def test_city_on_a_city_is_rejected(board):
    game = _building_turn(board)
    vertex = next(v for v, owner in game.settlements.items() if owner == 0)
    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])
    game.upgrade_to_city(0, vertex)
    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])

    with pytest.raises(IllegalMove) as exc:
        game.upgrade_to_city(0, vertex)

    assert exc.value.codes == [NO_SETTLEMENT_TO_UPGRADE]


def test_city_without_resources_fails(board):
    game = _building_turn(board)
    vertex = next(v for v, owner in game.settlements.items() if owner == 0)
    game.inventories[0] = empty_inventory()

    with pytest.raises(IllegalMove) as exc:
        game.upgrade_to_city(0, vertex)

    assert exc.value.codes == [NOT_ENOUGH_RESOURCES]


def test_city_in_setup_is_wrong_phase(board):
    game = Game(board)
    vertex = board.vertices[0]
    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])

    with pytest.raises(IllegalMove) as exc:
        game.upgrade_to_city(0, vertex)

    assert exc.value.codes == [WRONG_PHASE]


def test_rejected_city_changes_nothing(board):
    game = _building_turn(board)
    rival_vertex = next(v for v, owner in game.settlements.items() if owner == 1)
    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])
    cities_before = set(game.cities)
    inventory_before = dict(game.inventories[0])

    with pytest.raises(IllegalMove):
        game.upgrade_to_city(0, rival_vertex)

    assert game.cities == cities_before
    assert game.inventories[0] == inventory_before


def test_the_city_that_reaches_ten_points_ends_the_game(board):
    game = _building_turn(board)
    v0, v1, v2, v3, v4 = board.vertices[:5]
    game.settlements = {v0: 0, v1: 0, v2: 0, v3: 0, v4: 0}
    game.cities = {v0, v1, v2, v3}
    game.longest_road_holder = None
    assert game.victory_points()[0] == 9

    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])
    game.upgrade_to_city(0, v4)

    assert game.victory_points()[0] == 10
    assert game.phase == FINISHED
    assert game.winner == 0
