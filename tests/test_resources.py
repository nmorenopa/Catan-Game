import random
from collections import Counter

import pytest

from api.schemas import GameState
from game.board import Board
from game.resources import deal

BOARD = Board()
SEEDS = range(50)

# Written here on purpose, not imported: the tests state the rules independently.
TERRAIN_COUNTS = Counter(lumber=4, wool=4, grain=4, brick=3, ore=3, desert=1)
TOKENS = Counter([2, 3, 3, 4, 4, 5, 5, 6, 6, 8, 8, 9, 9, 10, 10, 11, 11, 12])


@pytest.mark.parametrize("seed", SEEDS)
def test_every_hex_gets_a_terrain_with_the_exact_counts(seed):
    resources, _ = deal(BOARD, seed)
    assert list(resources) == list(BOARD.hexes)
    assert Counter(resources.values()) == TERRAIN_COUNTS


@pytest.mark.parametrize("seed", SEEDS)
def test_only_the_desert_has_no_number_and_the_tokens_are_the_multiset(seed):
    resources, numbers = deal(BOARD, seed)
    assert set(numbers) == {h for h in BOARD.hexes if resources[h] != "desert"}
    assert Counter(numbers.values()) == TOKENS


def test_the_same_seed_gives_the_same_deal():
    for seed in SEEDS:
        assert deal(Board(), seed) == deal(Board(), seed)


def test_different_seeds_give_different_deals():
    deals = [deal(BOARD, seed) for seed in SEEDS]
    terrain_layouts = {tuple(resources[h] for h in BOARD.hexes) for resources, _ in deals}
    number_layouts = {tuple(numbers.get(h) for h in BOARD.hexes) for _, numbers in deals}
    assert len(terrain_layouts) == len(SEEDS)
    assert len(number_layouts) == len(SEEDS)


def test_resource_is_surjective_and_not_injective():
    resources, _ = deal(BOARD, 7)
    image = set(resources.values())
    assert image == set(TERRAIN_COUNTS)  # surjective: every terrain is reached
    assert len(image) < len(resources)  # not injective: two hexes share a terrain


def test_the_global_random_generator_is_not_used():
    random.seed(1)
    first = deal(BOARD, 5)
    after_dealing = random.random()

    random.seed(1)
    assert random.random() == after_dealing  # deal() consumed nothing from it

    random.seed(2)
    assert deal(BOARD, 5) == first  # and its state does not change the deal


@pytest.mark.parametrize("radius", [0, 1, 3])
def test_only_the_standard_board_can_be_dealt(radius):
    with pytest.raises(ValueError, match="radius 2"):
        deal(Board(radius), 0)


def test_the_deal_fits_the_json_contract():
    board = Board()
    data = board.to_dict(*deal(board, 2026))
    players = [
        {
            "id": i,
            "resources": {"brick": 0, "lumber": 0, "wool": 0, "grain": 0, "ore": 0},
            "victory_points": 0,
            "longest_road": False,
        }
        for i in range(2)
    ]
    game = {
        "id": "a1b2c3",
        **data,
        "players": players,
        "current_player": 0,
        "phase": "setup",
        "dice": None,
        "winner": None,
    }

    state = GameState.model_validate(game)

    assert Counter(h.resource for h in state.hexes) == TERRAIN_COUNTS
    assert all((h.number is None) == (h.resource == "desert") for h in state.hexes)
