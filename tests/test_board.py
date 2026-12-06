import pytest

from game.board import Board, hexes_in_radius, ring
from game.coordinates import ORIGIN


def test_standard_board_has_19_hexes():
    assert len(Board().hexes) == 19


@pytest.mark.parametrize("n", range(5))
def test_hex_count_matches_the_formula(n):
    assert len(hexes_in_radius(n)) == 3 * n * (n + 1) + 1


def test_ring_zero_is_the_center():
    assert ring(0) == {ORIGIN}


@pytest.mark.parametrize("k", range(1, 5))
def test_ring_k_has_6k_hexes(k):
    assert len(ring(k)) == 6 * k


@pytest.mark.parametrize("n", range(1, 5))
def test_rings_split_the_board_without_overlap(n):
    previous, new_ring = hexes_in_radius(n - 1), ring(n)
    assert previous | new_ring == hexes_in_radius(n)
    assert previous & new_ring == frozenset()


def test_negative_radius_is_rejected():
    with pytest.raises(ValueError):
        hexes_in_radius(-1)


def test_board_lists_each_hex_once_in_a_fixed_order():
    board = Board()
    assert set(board.hexes) == hexes_in_radius(2)
    assert len(set(board.hexes)) == len(board.hexes)
    assert board.hexes == Board().hexes
