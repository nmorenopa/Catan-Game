"""Tests for M9: the legal moves are the truth sets of Can(j, x), and exactly what Game accepts."""

import copy
import random
from collections import Counter

import pytest

from game.board import Board
from game.coordinates import Cube
from game.costs import CITY, COSTS, RESOURCES, ROAD, SETTLEMENT, receive
from game.game import BUILD, FINISHED, ROLL, Game, IllegalMove
from game.legal import (
    LegalMoves,
    legal_cities,
    legal_moves,
    legal_roads,
    legal_settlements,
)
from test_roads import _after_setup, _building_turn

# A vertex in the middle of the board: it touches three hexes and has three neighbors.
CENTER = Cube(2, -1, -1)
ORIGIN = Cube(0, 0, 0)  # the central hex (a hex, not a vertex)

NOTHING = LegalMoves([], [], [])


@pytest.fixture(scope="module")
def board():
    return Board()


def _edge(a, b):
    return frozenset({a, b})


def _edges_at(board, v):
    return {_edge(v, w) for w in board.neighbors(v)}


# --- legal_settlements: {v in V : p and q and (r or s)} ---


def test_every_vertex_is_legal_on_an_empty_board(board):
    assert legal_settlements(board, {}, 0) == list(board.vertices)


def test_a_settlement_rules_out_itself_and_its_neighbors(board):
    legal = legal_settlements(board, {CENTER: 1}, 0)
    assert set(legal) == set(board.vertices) - {CENTER} - board.neighbors(CENTER)
    assert len(legal) == 54 - 1 - 3


def test_after_setup_a_settlement_needs_a_road(board):
    ring = board.vertices_of(ORIGIN)
    assert legal_settlements(board, {ring[0]: 0}, 0, roads={}, initial=False) == []

    roads = {_edge(ring[0], ring[1]): 0, _edge(ring[1], ring[2]): 0}
    # ring[1] breaks the distance rule; ring[2] is two roads away from the settlement.
    assert legal_settlements(board, {ring[0]: 0}, 0, roads=roads, initial=False) == [ring[2]]
    # The rival's roads do not help player 1.
    assert legal_settlements(board, {ring[0]: 0}, 1, roads=roads, initial=False) == []


# --- legal_roads: {e in E : p and (r or s)} ---


def test_setup_roads_touch_the_settlement_just_placed(board):
    legal = legal_roads(board, {}, {CENTER: 0}, 0, anchor=CENTER)
    assert set(legal) == _edges_at(board, CENTER)


def test_build_roads_extend_the_network(board):
    ring = board.vertices_of(ORIGIN)
    first = _edge(ring[0], ring[1])

    legal = legal_roads(board, {first: 0}, {ring[0]: 0}, 0)

    assert set(legal) == (_edges_at(board, ring[0]) | _edges_at(board, ring[1])) - {first}


def test_a_rival_building_cuts_the_network(board):
    ring = board.vertices_of(ORIGIN)
    first = _edge(ring[0], ring[1])

    legal = legal_roads(board, {first: 0}, {ring[0]: 0, ring[1]: 1}, 0)

    # Past ring[1] the network is cut; around the own settlement ring[0] it is not.
    assert set(legal) == _edges_at(board, ring[0]) - {first}


def test_a_player_without_buildings_or_roads_has_no_build_roads(board):
    assert legal_roads(board, {}, {CENTER: 1}, 0) == []


# --- legal_cities: {v in V : settlements(v) = j and v not in cities} ---


def test_cities_are_own_settlements_that_are_not_cities_yet(board):
    a, b, c = board.vertices[0], board.vertices[10], board.vertices[20]
    assert legal_cities(board, {a: 0, b: 0, c: 1}, {b}, 0) == [a]
    assert legal_cities(board, {a: 0, b: 0, c: 1}, {b}, 1) == [c]


# --- costs: with an inventory, the move must also be paid ---


@pytest.mark.parametrize(
    ("building", "legal"),
    [
        (SETTLEMENT, lambda b, inv: legal_settlements(b, {}, 0, inventory=inv)),
        (ROAD, lambda b, inv: legal_roads(b, {}, {CENTER: 0}, 0, inventory=inv)),
        (CITY, lambda b, inv: legal_cities(b, {CENTER: 0}, set(), 0, inventory=inv)),
    ],
)
def test_the_exact_cost_is_enough_and_one_card_less_is_not(board, building, legal):
    cost = COSTS[building]
    assert legal(board, dict(cost)) == legal(board, None) != []

    for resource in cost:
        short = dict(cost) | {resource: cost[resource] - 1}
        assert legal(board, short) == []


# --- legal_moves(game, player) by phase ---


def test_a_new_game_lets_the_first_player_settle_anywhere(board):
    game = Game(board, seed=0)
    assert legal_moves(game, 0) == LegalMoves(list(board.vertices), [], [])
    assert legal_moves(game, 1) == NOTHING


def test_after_the_setup_settlement_only_its_roads_are_legal(board):
    game = Game(board, seed=0)
    game.place_settlement(0, CENTER)

    legal = legal_moves(game, 0)

    assert legal.settlements == [] and legal.cities == []
    assert set(legal.roads) == _edges_at(board, CENTER)
    assert legal_moves(game, 1) == NOTHING


def test_nothing_is_legal_before_rolling(board):
    game = _after_setup(board)
    assert game.phase == ROLL
    assert legal_moves(game, 0) == NOTHING
    assert legal_moves(game, 1) == NOTHING


def test_build_phase_follows_the_inventory(board):
    game = _building_turn(board)  # player 0 rolled and holds no cards
    assert game.phase == BUILD
    assert legal_moves(game, 0) == NOTHING

    game.inventories[0] = receive(game.inventories[0], COSTS[ROAD])
    legal = legal_moves(game, 0)
    assert legal.roads != [] and legal.settlements == [] and legal.cities == []

    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])
    own = sorted(v for v, owner in game.settlements.items() if owner == 0)
    assert legal_moves(game, 0).cities == own
    assert legal_moves(game, 1) == NOTHING


def test_nothing_is_legal_once_the_game_is_finished(board):
    game = _building_turn(board)
    game.inventories[0] = receive(game.inventories[0], COSTS[CITY])
    game.phase, game.winner = FINISHED, 0  # as check_winner leaves it
    assert legal_moves(game, 0) == NOTHING
    assert legal_moves(game, 1) == NOTHING


# --- the legal moves are exactly the moves Game accepts ---


def _clone(game):
    """An independent copy of the game that shares the board (it never changes)."""
    return copy.deepcopy(game, {id(game.board): game.board})


def _snapshot(game):
    """Everything a move can change."""
    return (
        dict(game.settlements),
        set(game.cities),
        dict(game.roads),
        [dict(inventory) for inventory in game.inventories],
        game.phase,
        game.current_player,
        game.pending_settlement,
        game.longest_road_holder,
        game.winner,
    )


def _accepted(game, player):
    """The moves Game accepts from `player` right now, found by trying every one.

    All the tries run on one copy of the game: a rejected move must leave it
    unchanged, and after an accepted move a fresh copy is made."""
    trial = _clone(game)

    def accepts(method, x):
        nonlocal trial
        try:
            getattr(trial, method)(player, x)
        except IllegalMove:
            assert _snapshot(trial) == _snapshot(game), "a rejected move changed the game"
            return False
        trial = _clone(game)
        return True

    return LegalMoves(
        [v for v in game.board.vertices if accepts("place_settlement", v)],
        [e for e in game.board.edges if accepts("place_road", e)],
        [v for v in game.board.vertices if accepts("upgrade_to_city", v)],
    )


def test_legal_moves_are_exactly_what_game_accepts(board):
    seen = Counter()  # build turns where each kind of move was legal
    for seed in range(4):
        rng = random.Random(seed)
        game = Game(board, seed=seed)
        for _ in range(70):
            for player in range(game.num_players):
                assert legal_moves(game, player) == _accepted(game, player)
            if game.phase == FINISHED:
                break

            player = game.current_player
            if game.phase == ROLL:
                game.roll_dice(player)
                # Random cards, so that some builds can be paid and others cannot.
                game.inventories[player] = {r: rng.randrange(4) for r in RESOURCES}
                continue

            legal = legal_moves(game, player)
            moves = (
                [("place_settlement", v) for v in legal.settlements]
                + [("place_road", e) for e in legal.roads]
                + [("upgrade_to_city", v) for v in legal.cities]
            )
            if game.phase == BUILD:
                seen.update(kind for kind in legal._fields if getattr(legal, kind))
                if not moves or rng.random() < 0.25:
                    game.end_turn(player)
                    continue
            method, x = rng.choice(moves)
            getattr(game, method)(player, x)

    # The random games really built every kind of thing after the setup.
    assert min(seen[kind] for kind in LegalMoves._fields) >= 3, seen
