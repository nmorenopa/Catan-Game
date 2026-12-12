import pytest

from game.board import Board
from game.costs import empty_inventory, receive
from game.game import (
    BUILD,
    FINISHED,
    GAME_OVER,
    NOT_YOUR_TURN,
    ROLL,
    WRONG_PHASE,
    Game,
    IllegalMove,
    production,
)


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


def _after_setup(board, seed=1):
    """A game with the initial phase done: phase roll, player 0 to move."""
    game = Game(board, seed=seed)
    for player, v in zip(game.turn_order, _far_vertices(board, len(game.turn_order))):
        game.place_settlement(player, v)
        game.place_road(player, _road_from(board, v))
    return game


# --- receive (costs.py) ---
def test_receive_adds_pointwise_without_mutating():
    inv = {"ore": 1}
    assert receive(inv, {"ore": 2, "wool": 1}) == {"ore": 3, "wool": 1}
    assert inv == {"ore": 1}


# --- production (pure function, hand-made map) ---
def test_production_pays_one_per_settlement_and_two_per_city(board):
    h = board.hexes[0]
    a, b = board.vertices_of(h)[0], board.vertices_of(h)[3]
    gains = production(board, {h: "ore"}, {h: 6}, {a: 0, b: 1}, {b}, 6, 2)
    assert gains[0]["ore"] == 1
    assert gains[1]["ore"] == 2


def test_production_of_another_total_is_empty(board):
    h = board.hexes[0]
    a, b = board.vertices_of(h)[0], board.vertices_of(h)[3]
    gains = production(board, {h: "ore"}, {h: 6}, {a: 0, b: 1}, {b}, 8, 2)
    assert gains == [empty_inventory(), empty_inventory()]


def test_seven_produces_nothing(board):
    game = Game(board, seed=3)
    # A building on every vertex of the board: still nothing, no hex has a 7.
    owners = {v: i % game.num_players for i, v in enumerate(board.vertices)}
    gains = production(
        board, game.resources, game.numbers, owners, set(), 7, game.num_players
    )
    assert gains == [empty_inventory() for _ in range(game.num_players)]


# --- roll_dice ---
def test_roll_gives_two_dice_and_moves_to_build(board):
    game = _after_setup(board)
    d = game.roll_dice(0)
    assert len(d) == 2
    assert 1 <= d[0] <= 6
    assert 1 <= d[1] <= 6
    assert game.dice == d
    assert game.phase == BUILD


def test_same_seed_gives_the_same_rolls(board):
    first = _after_setup(board, seed=5)
    second = _after_setup(board, seed=5)
    assert first.roll_dice(0) == second.roll_dice(0)


def test_roll_distributes_the_production(board):
    # Seed 5 rolls an 8 that pays lumber; seed 1 rolls a 7 and would prove nothing.
    game = _after_setup(board, seed=5)
    before = [dict(i) for i in game.inventories]
    d = game.roll_dice(0)
    expected = production(
        game.board,
        game.resources,
        game.numbers,
        game.settlements,
        game.cities,
        sum(d),
        game.num_players,
    )
    assert any(any(g.values()) for g in expected), "pick a seed whose roll produces"
    assert game.inventories == [receive(b, g) for b, g in zip(before, expected)]


def test_rolling_twice_is_wrong_phase(board):
    game = _after_setup(board)
    game.roll_dice(0)
    with pytest.raises(IllegalMove) as exc:
        game.roll_dice(0)
    assert exc.value.codes == [WRONG_PHASE]


def test_rolling_during_setup_is_wrong_phase(board):
    game = Game(board)
    with pytest.raises(IllegalMove) as exc:
        game.roll_dice(0)
    assert exc.value.codes == [WRONG_PHASE]


def test_rolling_on_a_rival_turn_is_not_your_turn(board):
    game = _after_setup(board)
    with pytest.raises(IllegalMove) as exc:
        game.roll_dice(1)
    assert exc.value.codes == [NOT_YOUR_TURN]


# --- end_turn ---
def test_end_turn_passes_to_the_next_player(board):
    game = _after_setup(board)
    game.roll_dice(0)
    game.end_turn(0)
    assert game.current_player == 1
    assert game.phase == ROLL
    assert game.dice is None


def test_turns_cycle_back_to_player_zero(board):
    game = _after_setup(board)
    game.roll_dice(0)
    game.end_turn(0)
    game.roll_dice(1)
    game.end_turn(1)
    assert game.current_player == 0


def test_end_turn_before_rolling_is_wrong_phase(board):
    game = _after_setup(board)
    with pytest.raises(IllegalMove) as exc:
        game.end_turn(0)
    assert exc.value.codes == [WRONG_PHASE]


# --- winner and finished ---
def test_ten_points_finish_the_game(board):
    game = _after_setup(board)
    game.roll_dice(0)
    five = _far_vertices(board, 5)
    game.settlements = {v: 0 for v in five}
    game.cities = set(five)  # 5 cities = 10 points
    game.check_winner()
    assert game.phase == FINISHED
    assert game.winner == 0
    assert game.current_player is None


def test_after_the_end_every_action_is_game_over(board):
    game = _after_setup(board)
    game.roll_dice(0)
    five = _far_vertices(board, 5)
    game.settlements = {v: 0 for v in five}
    game.cities = set(five)
    game.check_winner()

    with pytest.raises(IllegalMove) as exc_roll:
        game.roll_dice(0)
    assert exc_roll.value.codes == [GAME_OVER]

    with pytest.raises(IllegalMove) as exc_end:
        game.end_turn(0)
    assert exc_end.value.codes == [GAME_OVER]
