import itertools

import pytest

from game.coordinates import DIRECTIONS, ORIGIN, Cube, distance, neighbor

# Every point of C with coordinates in {-2, ..., 2}: a small sample of the plane.
SAMPLE = [
    Cube(q, r, -q - r)
    for q in range(-2, 3)
    for r in range(-2, 3)
    if abs(q + r) <= 2
]


def test_cube_rejects_points_outside_the_plane():
    with pytest.raises(ValueError):
        Cube(1, 1, 1)


def test_sum_and_difference_stay_in_the_plane():
    a, b = Cube(2, -1, -1), Cube(-3, 1, 2)
    assert a + b == Cube(-1, 0, 1)
    assert a - b == Cube(5, -2, -3)


def test_there_are_six_distinct_directions_and_opposites_cancel():
    assert len(set(DIRECTIONS)) == 6
    for k in range(3):
        assert DIRECTIONS[k] + DIRECTIONS[k + 3] == ORIGIN


def test_consecutive_directions_are_next_to_each_other():
    for k in range(6):
        assert distance(DIRECTIONS[k], DIRECTIONS[(k + 1) % 6]) == 1


def test_neighbors_are_exactly_the_hexes_at_distance_one():
    h = Cube(1, -2, 1)
    neighbors = {neighbor(h, k) for k in range(6)}
    at_distance_one = {h + p for p in SAMPLE if distance(p, ORIGIN) == 1}
    assert neighbors == at_distance_one


def test_distance_is_a_metric():
    for a, b in itertools.product(SAMPLE, repeat=2):
        assert (distance(a, b) == 0) == (a == b)
        assert distance(a, b) == distance(b, a)
    for a, b, c in itertools.product(SAMPLE, repeat=3):
        assert distance(a, c) <= distance(a, b) + distance(b, c)


def test_id_matches_the_json_contract():
    assert Cube(2, -1, -1).to_id() == "2,-1,-1"


def test_from_id_is_the_inverse_of_to_id():
    for c in SAMPLE:
        assert Cube.from_id(c.to_id()) == c


@pytest.mark.parametrize("text", ["1,2", "1,2,3,4", "a,b,c", "1,1,1"])
def test_from_id_rejects_bad_text(text):
    with pytest.raises(ValueError):
        Cube.from_id(text)
