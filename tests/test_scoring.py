import pytest

from game.board import Board
from game.coordinates import ORIGIN
from game.scoring import (
    LONGEST_ROAD_MIN,
    WINNING_POINTS,
    longest_road_holder,
    road_lengths,
    scores,
    victory_points,
    winner,
)


@pytest.fixture(scope="module")
def board():
    return Board()


def _path(*vertices):
    return {frozenset(pair) for pair in zip(vertices, vertices[1:])}


# --- victory points ---


@pytest.mark.parametrize(
    ("settlements", "cities", "bonus", "expected"),
    [
        (0, 0, False, 0),
        (2, 0, False, 2),  # right after the initial placement
        (1, 1, False, 3),
        (2, 0, True, 4),
        (1, 2, True, 7),
        (0, 5, False, 10),
        (4, 2, True, 10),
    ],
)
def test_victory_points_is_a_weighted_sum(settlements, cities, bonus, expected):
    assert victory_points(settlements, cities, bonus) == expected


def test_scores_count_settlements_and_cities(board):
    a, b, c = board.vertices[0], board.vertices[10], board.vertices[20]
    owners = {a: 0, b: 0, c: 1}
    assert scores(2, owners, cities=set(), longest_road_holder=None) == [2, 1]
    assert scores(2, owners, cities={b}, longest_road_holder=None) == [3, 1]


def test_a_city_replaces_its_settlement(board):
    v = board.vertices[0]
    assert scores(1, {v: 0}, cities={v}, longest_road_holder=None) == [2]  # not 1 + 2


def test_scores_add_the_longest_road_bonus(board):
    owners = {board.vertices[0]: 0, board.vertices[10]: 1}
    assert scores(2, owners, cities=set(), longest_road_holder=1) == [1, 3]


def test_a_player_with_nothing_has_zero_points(board):
    assert scores(3, {board.vertices[0]: 0}, cities=set(), longest_road_holder=None) == [1, 0, 0]


# --- longest road bonus ---


@pytest.mark.parametrize(
    ("lengths", "holder", "expected"),
    [
        ([4, 3], None, None),  # nobody reaches the minimum
        ([5, 4], None, 0),
        ([4, 5], None, 1),
        ([5, 5], None, None),  # a tie with no holder: nobody gets it
        ([5, 5], 0, 0),  # a tie: the holder keeps it
        ([6, 7], 0, 1),  # a strictly longer road takes it
        ([6, 7, 7], 0, None),  # the holder lost it and the others tie
        ([3, 4], 0, None),  # the holder's road was cut below the minimum
        ([], None, None),
    ],
)
def test_longest_road_holder(lengths, holder, expected):
    assert longest_road_holder(lengths, holder) == expected


def test_the_minimum_is_five():
    assert LONGEST_ROAD_MIN == 5


def test_road_lengths_per_player(board):
    corners = board.vertices_of(ORIGIN)
    roads = {edge: 0 for edge in _path(*corners)}  # 5 roads for player 0
    roads[next(iter(_path(*board.vertices_of(board.hexes[0]))))] = 1  # 1 road for player 1
    assert road_lengths(2, roads, owners={}) == [5, 1]


def test_a_rival_building_cuts_a_road_but_an_own_one_does_not(board):
    corners = board.vertices_of(ORIGIN)
    roads = {edge: 0 for edge in _path(*corners)}
    assert road_lengths(2, roads, owners={corners[2]: 0}) == [5, 0]
    assert road_lengths(2, roads, owners={corners[2]: 1}) == [3, 0]


def test_cutting_a_road_moves_the_bonus(board):
    corners = board.vertices_of(ORIGIN)
    roads = {edge: 0 for edge in _path(*corners)}
    lengths = road_lengths(2, roads, owners={})
    holder = longest_road_holder(lengths)
    assert holder == 0
    lengths = road_lengths(2, roads, owners={corners[2]: 1})
    assert longest_road_holder(lengths, holder) is None


# --- end of the game ---


def test_ten_points_on_your_turn_wins():
    assert winner([WINNING_POINTS, 3], current_player=0) == 0
    assert winner([12, 3], current_player=0) == 0


def test_nine_points_do_not_win():
    assert winner([9, 3], current_player=0) is None


def test_only_the_current_player_can_win():
    assert winner([3, 10], current_player=0) is None
    assert winner([3, 10], current_player=1) == 1


def test_a_full_count_reaches_the_winner(board):
    vertices = board.vertices[:6]
    owners = {v: 0 for v in vertices}
    cities = set(vertices[:2])  # 4 settlements and 2 cities = 8 points
    assert winner(scores(1, owners, cities, longest_road_holder=None), 0) is None
    assert winner(scores(1, owners, cities, longest_road_holder=0), 0) == 0  # + 2 = 10
