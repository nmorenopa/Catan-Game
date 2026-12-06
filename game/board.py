"""The game board, built from sets of hexes.

Course concepts: set-builder notation, partitions and induction.
"""

from game.coordinates import ORIGIN, Cube, distance

STANDARD_RADIUS = 2


def hexes_in_radius(n: int) -> frozenset[Cube]:
    """H_n = {h in C : d(h, O) <= n}, the hexes at distance at most n from the center.    """
    if n < 0:
        raise ValueError(f"radius must be >= 0, got {n}")
    # If d(h, O) <= n then |q| <= n and |r| <= n, so this box contains all of H_n.
    box = (Cube(q, r, -q - r) for q in range(-n, n + 1) for r in range(-n, n + 1))
    return frozenset(h for h in box if distance(h, ORIGIN) <= n)


def ring(k: int) -> frozenset[Cube]:
    """R_k = {h in C : d(h, O) = k}, the hexes at distance exactly k.    """
    return frozenset(h for h in hexes_in_radius(k) if distance(h, ORIGIN) == k)


class Board:
    """The game board of radius n: its set of hexes H_n."""

    def __init__(self, radius: int = STANDARD_RADIUS) -> None:
        self.radius = radius
        # Sorted row by row so the order never changes between runs:
        # the same seed must always deal the same resources to the same hexes.
        self.hexes: tuple[Cube, ...] = tuple(
            sorted(hexes_in_radius(radius), key=lambda h: (h.r, h.q))
        )
