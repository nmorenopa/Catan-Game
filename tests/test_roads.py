import pytest

from game.board import Board
from game.coordinates import Cube
from game.costs import COSTS, ROAD, empty_inventory, pay, receive
from game.game import BUILD, FINISHED, NOT_YOUR_TURN, WRONG_PHASE, Game, IllegalMove
from game.rules import (
    EDGE_OCCUPIED,
    NOT_CONNECTED,
    NOT_ENOUGH_RESOURCES,
    validate_cost,
    validate_road,
)

# A vertex in the middle of the board: it touches three hexes and has three neighbors.
CENTER = Cube(2, -1, -1)


@pytest.fixture(scope="module")
def board():
    return Board()


def _edge(a, b):
    return frozenset({a, b})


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


def _graph_distance(board, a, b):
    """Number of edges of a shortest path from a to b (breadth-first search)."""
    frontier, seen, steps = {a}, {a}, 0
    while b not in frontier:
        frontier = {w for v in frontier for w in board.neighbors(v)} - seen
        seen |= frontier
        steps += 1
    return steps


def _spread_vertices(board, count, gap=4):
    """`count` vertices at least `gap` edges apart, so their setup roads never meet."""
    chosen = []
    for v in board.vertices:
        if all(_graph_distance(board, v, c) >= gap for c in chosen):
            chosen.append(v)
            if len(chosen) == count:
                return chosen
    raise AssertionError("not enough spread vertices")


def _after_setup(board, seed=1):
    """A game with the initial phase done: phase roll, player 0 to move."""
    game = Game(board, seed=seed)
    for player, v in zip(game.turn_order, _spread_vertices(board, len(game.turn_order))):
        game.place_settlement(player, v)
        game.place_road(player, _road_from(board, v))
    return game


def _building_turn(board):
    """A game after setup where player 0 has rolled and holds no resources."""
    game = _after_setup(board)
    game.roll_dice(0)
    game.inventories[0] = empty_inventory()
    return game


def _chain(board, game, player, count):
    """`count` free edges that extend the first setup road of player, one after another."""
    settlement = next(v for v, owner in game.settlements.items() if owner == player)
    (start,) = _road_from(board, settlement) - {settlement}
    avoid = set(game.settlements) | set().union(*game.roads)

    def search(path):
        """A simple path of count + 1 vertices that starts with `path` (backtracking)."""
        if len(path) == count + 1:
            return path
        for w in sorted(board.neighbors(path[-1])):
            if w not in avoid and w not in path:
                found = search(path + [w])
                if found:
                    return found
        return None

    path = search([start])
    assert path, "no free chain on this board"
    return [_edge(a, b) for a, b in zip(path, path[1:])]


# --- validate_road: Can(j, e) = p and (r or s) ---


def test_road_next_to_own_settlement_is_valid(board):
    n0 = min(board.neighbors(CENTER))
    assert validate_road(board, {}, {CENTER: 0}, 0, _edge(CENTER, n0)) == []


def test_road_extending_own_road_is_valid(board):
    n0, n1, _ = sorted(board.neighbors(CENTER))
    roads = {_edge(CENTER, n0): 0}
    assert validate_road(board, roads, {}, 0, _edge(CENTER, n1)) == []


def test_occupied_edge_is_rejected_even_if_it_is_yours(board):
    n0 = min(board.neighbors(CENTER))
    edge = _edge(CENTER, n0)
    for owner in (0, 1):
        assert validate_road(board, {edge: owner}, {CENTER: 0}, 0, edge) == [EDGE_OCCUPIED]


def test_isolated_road_is_not_connected(board):
    n0 = min(board.neighbors(CENTER))
    assert validate_road(board, {}, {}, 0, _edge(CENTER, n0)) == [NOT_CONNECTED]


def test_rival_road_does_not_connect(board):
    n0, n1, _ = sorted(board.neighbors(CENTER))
    roads = {_edge(CENTER, n0): 1}
    assert validate_road(board, roads, {}, 0, _edge(CENTER, n1)) == [NOT_CONNECTED]


def test_rival_building_cuts_the_network(board):
    n0, n1, _ = sorted(board.neighbors(CENTER))
    roads = {_edge(n0, CENTER): 0}
    owners = {CENTER: 1}  # a rival settlement where the road would go on
    assert validate_road(board, roads, owners, 0, _edge(CENTER, n1)) == [NOT_CONNECTED]


def test_occupied_and_not_connected_are_both_reported(board):
    n0 = min(board.neighbors(CENTER))
    edge = _edge(CENTER, n0)
    assert validate_road(board, {edge: 1}, {}, 0, edge) == [EDGE_OCCUPIED, NOT_CONNECTED]


def test_setup_road_must_touch_the_anchor(board):
    other = _far_vertices(board, 2)[1]
    owners = {CENTER: 0, other: 0}
    n0 = min(board.neighbors(CENTER))
    # It touches a settlement of player 0, but not the one just placed.
    assert validate_road(board, {}, owners, 0, _edge(CENTER, n0), anchor=other) == [
        NOT_CONNECTED
    ]
    assert validate_road(board, {}, owners, 0, _edge(CENTER, n0), anchor=CENTER) == []


def test_non_edges_raise(board):
    far = next(v for v in board.vertices if v != CENTER and v not in board.neighbors(CENTER))
    for bogus in (
        _edge(CENTER, far),  # two vertices that are not neighbors
        frozenset({CENTER}),  # one vertex
        _edge(CENTER, Cube(100, 0, -100)),  # a point off the board
    ):
        with pytest.raises(ValueError):
            validate_road(board, {}, {}, 0, bogus)


def test_validate_cost():
    assert validate_cost(COSTS[ROAD], COSTS[ROAD]) == []
    assert validate_cost(empty_inventory(), COSTS[ROAD]) == [NOT_ENOUGH_RESOURCES]


# --- Game.place_road in the initial phase ---


def test_second_settlement_before_the_road_is_wrong_phase(board):
    game = Game(board)
    first, second = _far_vertices(board, 2)
    game.place_settlement(0, first)
    with pytest.raises(IllegalMove) as exc:
        game.place_settlement(0, second)
    assert exc.value.codes == [WRONG_PHASE]


def test_road_before_the_settlement_is_wrong_phase(board):
    game = Game(board)
    with pytest.raises(IllegalMove) as exc:
        game.place_road(0, _road_from(board, CENTER))
    assert exc.value.codes == [WRONG_PHASE]


def test_rejected_setup_road_changes_nothing(board):
    game = Game(board)
    v, w = _far_vertices(board, 2)
    game.place_settlement(0, v)
    with pytest.raises(IllegalMove) as exc:
        game.place_road(0, _road_from(board, w))
    assert exc.value.codes == [NOT_CONNECTED]
    assert game.roads == {}
    assert game.turn_index == 0
    assert game.current_player == 0


def test_second_setup_road_must_touch_the_second_settlement(board):
    game = Game(board)
    v0, v1, v2, v3 = _far_vertices(board, 4)
    for player, v in ((0, v0), (1, v1), (1, v2)):
        game.place_settlement(player, v)
        game.place_road(player, _road_from(board, v))
    game.place_settlement(0, v3)
    other_road_of_v0 = _edge(v0, max(board.neighbors(v0)))
    with pytest.raises(IllegalMove) as exc:
        game.place_road(0, other_road_of_v0)
    assert exc.value.codes == [NOT_CONNECTED]


def test_setup_roads_are_free(board):
    game = _after_setup(board)
    assert len(game.roads) == 4
    assert game.inventories == [empty_inventory(), empty_inventory()]


# --- Game.place_road after the initial phase ---


def test_build_road_pays_its_cost(board):
    game = _building_turn(board)
    game.inventories[0] = receive(game.inventories[0], {"brick": 2, "lumber": 1})
    before = dict(game.inventories[0])
    (edge,) = _chain(board, game, 0, 1)
    game.place_road(0, edge)
    assert game.roads[edge] == 0
    assert game.inventories[0] == pay(before, COSTS[ROAD])
    assert game.phase == BUILD


def test_build_road_without_resources_fails(board):
    game = _building_turn(board)
    (edge,) = _chain(board, game, 0, 1)
    with pytest.raises(IllegalMove) as exc:
        game.place_road(0, edge)
    assert exc.value.codes == [NOT_ENOUGH_RESOURCES]
    assert edge not in game.roads


def test_build_road_reports_every_broken_rule(board):
    game = _building_turn(board)
    taken = next(edge for edge, owner in game.roads.items() if owner == 1)
    with pytest.raises(IllegalMove) as exc:
        game.place_road(0, taken)
    assert exc.value.codes == [EDGE_OCCUPIED, NOT_CONNECTED, NOT_ENOUGH_RESOURCES]


def test_road_before_rolling_is_wrong_phase(board):
    game = _after_setup(board)
    (edge,) = _chain(board, game, 0, 1)
    with pytest.raises(IllegalMove) as exc:
        game.place_road(0, edge)
    assert exc.value.codes == [WRONG_PHASE]


def test_road_on_a_rival_turn_is_not_your_turn(board):
    game = _building_turn(board)
    (edge,) = _chain(board, game, 1, 1)
    with pytest.raises(IllegalMove) as exc:
        game.place_road(1, edge)
    assert exc.value.codes == [NOT_YOUR_TURN]


def test_five_roads_in_a_row_give_the_longest_road(board):
    game = _building_turn(board)
    game.inventories[0] = receive(game.inventories[0], {"brick": 4, "lumber": 4})
    chain = _chain(board, game, 0, 4)
    for edge in chain[:3]:
        game.place_road(0, edge)
    assert game.longest_road_holder is None  # 4 roads in a row are not enough
    game.place_road(0, chain[3])
    assert game.longest_road_holder == 0
    assert game.victory_points() == [2 + 2, 2]


def test_the_road_that_reaches_ten_points_ends_the_game(board):
    game = _building_turn(board)
    game.inventories[0] = receive(game.inventories[0], {"brick": 4, "lumber": 4})
    chain = _chain(board, game, 0, 4)
    for edge in chain[:3]:
        game.place_road(0, edge)
    # Four cities for player 0 (8 points) on vertices away from the chain.
    on_chain = set().union(*chain)
    extra = [v for v in board.vertices if v not in on_chain and v not in game.settlements][:2]
    for v in extra:
        game.settlements[v] = 0
    game.cities = {v for v, owner in game.settlements.items() if owner == 0}
    assert game.phase == BUILD
    game.place_road(0, chain[3])  # longest road: 8 + 2 = 10
    assert game.phase == FINISHED
    assert game.winner == 0
