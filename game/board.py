"""The game board, built from sets of hexes."""

from game.coordinates import ORIGIN, Cube, distance, neighbor
from game.equivalence import quotient

STANDARD_RADIUS = 2

Corner = tuple[Cube, int]  # (h, k): corner k of hex h, and also side k of hex h
Edge = frozenset[Cube]  # {u, v}: an unordered pair of vertices


def hexes_in_radius(n: int) -> frozenset[Cube]:
    """H_n = {h in C : d(h, O) <= n}, the hexes at distance at most n from the center."""
    if n < 0:
        raise ValueError(f"radius must be >= 0, got {n}")
    # If d(h, O) <= n then |q| <= n and |r| <= n, so this box contains all of H_n.
    box = (Cube(q, r, -q - r) for q in range(-n, n + 1) for r in range(-n, n + 1))
    return frozenset(h for h in box if distance(h, ORIGIN) <= n)


def ring(k: int) -> frozenset[Cube]:
    """R_k = {h in C : d(h, O) = k}, the hexes at distance exactly k."""
    return frozenset(h for h in hexes_in_radius(k) if distance(h, ORIGIN) == k)


def corner(h: Cube, k: int) -> Cube:
    """Corner k of hex h: the point where h, neighbor(h, k) and neighbor(h, k + 1) meet.

    It is stored as the sum of those three hexes (three times their centroid),
    so it has integer coordinates."""
    return h + neighbor(h, k) + neighbor(h, (k + 1) % 6)


def side(h: Cube, k: int) -> Edge:
    """Side k of hex h: the segment {corner k, corner k + 1}, an unordered pair."""
    return frozenset({corner(h, k), corner(h, (k + 1) % 6)})


class Board:
    """The board of radius n and its graph G = (V, E)."""

    def __init__(self, radius: int = STANDARD_RADIUS) -> None:
        self.radius = radius
        # Sorted row by row so the order never changes between runs:
        # the same seed must always deal the same resources to the same hexes.
        self.hexes: tuple[Cube, ...] = tuple(
            sorted(hexes_in_radius(radius), key=lambda h: (h.r, h.q))
        )

        # K = H x {0, ..., 5}: the 6 corners (and the 6 sides) of every hex.
        pairs: list[Corner] = [(h, k) for h in self.hexes for k in range(6)]
        # V = K/~ with (h, k) ~ (h', k') <=> corner(h, k) == corner(h', k').
        self.vertex_classes: dict[Cube, frozenset[Corner]] = quotient(
            pairs, key=lambda hk: corner(*hk)
        )
        # E = K/~ with (h, k) ~ (h', k') <=> side(h, k) == side(h', k').
        self.edge_classes: dict[Edge, frozenset[Corner]] = quotient(
            pairs, key=lambda hk: side(*hk)
        )
        # Each class is named by its point (or pair of points), sorted for a fixed order.
        self.vertices: tuple[Cube, ...] = tuple(sorted(self.vertex_classes))
        self.edges: tuple[Edge, ...] = tuple(sorted(self.edge_classes, key=sorted))

        adjacent: dict[Cube, set[Cube]] = {v: set() for v in self.vertices}
        for u, v in self.edges:
            adjacent[u].add(v)
            adjacent[v].add(u)
        self._neighbors = {v: frozenset(ws) for v, ws in adjacent.items()}

    def neighbors(self, v: Cube) -> frozenset[Cube]:
        """N(v) = {w in V : {v, w} in E}, the vertices joined to v by an edge."""
        if v not in self._neighbors:
            raise ValueError(f"{v.to_id()} is not a vertex of this board")
        return self._neighbors[v]
