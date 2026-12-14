"""Two dice and the sum of their faces.

A roll is an ordered pair (a, b) of the set of outcomes
Omega = {1, ..., 6} x {1, ..., 6}, which has 36 equally likely elements.
"""

from collections.abc import Mapping

from game.coordinates import Cube
from game.equivalence import quotient

FACES = range(1, 7)
OUTCOMES: tuple[tuple[int, int], ...] = tuple((a, b) for a in FACES for b in FACES)

# Omega/~ for (a, b) ~ (c, d) <=> a + b == c + d: one class per sum, 2 to 12.
SUM_CLASSES: dict[int, frozenset[tuple[int, int]]] = quotient(OUTCOMES, key=sum)


def ways(total: int) -> int:
    """How many of the 36 outcomes add up to total: 6 - |total - 7| for 2 to 12, else 0."""
    return len(SUM_CLASSES.get(total, frozenset()))


def hexes_by_number(numbers: Mapping[Cube, int]) -> dict[int, frozenset[Cube]]:
    """For each number token s, the hexes that produce when the dice add up to s."""
    return quotient(numbers, key=numbers.__getitem__)
