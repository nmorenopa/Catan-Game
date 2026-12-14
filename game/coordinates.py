"""Cube coordinates for the hexagonal grid.

Every hex is a point of the set

    C = {(q, r, s) in Z^3 : q + r + s = 0},

a plane inside the integer lattice Z^3.
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class Cube:
    """A point (q, r, s) of C = {(q, r, s) in Z^3 : q + r + s = 0}."""

    q: int
    r: int
    s: int

    def __post_init__(self) -> None:
        total = self.q + self.r + self.s
        if total != 0:
            raise ValueError(f"not a cube coordinate: q + r + s = {total}, expected 0")

    def __add__(self, other: "Cube") -> "Cube":
        """Vector sum."""
        return Cube(self.q + other.q, self.r + other.r, self.s + other.s)

    def __sub__(self, other: "Cube") -> "Cube":
        """Vector difference. C is closed under -, for the same reason as +."""
        return Cube(self.q - other.q, self.r - other.r, self.s - other.s)

    def to_id(self) -> str:
        """Text id "q,r,s" used in the JSON contract (JSON keys cannot be tuples)."""
        return f"{self.q},{self.r},{self.s}"

    @classmethod
    def from_id(cls, text: str) -> "Cube":
        """Inverse of to_id: from_id(c.to_id()) == c for every c in C.

        Raises ValueError if the text is not three integers that add up to 0.
        """
        q, r, s = (int(part) for part in text.split(","))
        return cls(q, r, s)


ORIGIN = Cube(0, 0, 0)

# The six unit steps from a hex to its neighbors. They are listed in cyclic
# order: each one is next to the following one (and the last to the first).
DIRECTIONS: tuple[Cube, ...] = (
    Cube(1, 0, -1),
    Cube(1, -1, 0),
    Cube(0, -1, 1),
    Cube(-1, 0, 1),
    Cube(-1, 1, 0),
    Cube(0, 1, -1),
)


def neighbor(h: Cube, k: int) -> Cube:
    """The hex next to h in direction k, for k in {0, ..., 5}."""
    return h + DIRECTIONS[k]


def distance(a: Cube, b: Cube) -> int:
    """Hex-grid distance d(a, b) = max(|q - q'|, |r - r'|, |s - s'|)."""
    diff = a - b
    return max(abs(diff.q), abs(diff.r), abs(diff.s))


def to_pixel(c: Cube) -> tuple[float, float]:
    """Drawing position (x, y) = (sqrt(3) * (q + r/2), 3r/2), for hexes of size 1."""
    return math.sqrt(3) * (c.q + c.r / 2), 1.5 * c.r
