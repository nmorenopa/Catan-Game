"""The game board, built from sets of hexes."""

from collections.abc import Collection, Mapping

from game.coordinates import ORIGIN, Cube, distance, neighbor, to_pixel
from game.equivalence import quotient

STANDARD_RADIUS = 2

Corner = tuple[Cube, int]  # (h, k): corner k of hex h, and also side k of hex h
Edge = frozenset[Cube]  # {u, v}: an unordered pair of vertices


def edge_to_id(edge: Edge) -> str:
    """Text id "a|b" of the edge {a, b} in the JSON contract, with a < b.

    {a, b} is an unordered pair, so a and b are sorted first: the id is a
    function of the set, the same for {a, b} and {b, a}."""
    a, b = sorted(edge)
    return f"{a.to_id()}|{b.to_id()}"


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

        # The production map: which hexes touch each vertex, and the other way round.
        self._hexes_of = {
            v: frozenset(h for h, _ in members) for v, members in self.vertex_classes.items()
        }
        self._vertices_of = {h: tuple(corner(h, k) for k in range(6)) for h in self.hexes}

    def neighbors(self, v: Cube) -> frozenset[Cube]:
        """N(v) = {w in V : {v, w} in E}, the vertices joined to v by an edge."""
        if v not in self._neighbors:
            raise ValueError(f"{v.to_id()} is not a vertex of this board")
        return self._neighbors[v]

    def hexes_of(self, v: Cube) -> frozenset[Cube]:
        """The hexes that touch vertex v: the ones a building on v collects from."""
        if v not in self._hexes_of:
            raise ValueError(f"{v.to_id()} is not a vertex of this board")
        return self._hexes_of[v]

    def vertices_of(self, h: Cube) -> tuple[Cube, ...]:
        """The 6 corners of hex h, in order k = 0, ..., 5 (consecutive ones share a side)."""
        if h not in self._vertices_of:
            raise ValueError(f"{h.to_id()} is not a hex of this board")
        return self._vertices_of[h]

    def to_dict(
        self,
        resources: Mapping[Cube, str] | None = None,
        numbers: Mapping[Cube, int] | None = None,
        settlements: Mapping[Cube, int] | None = None,
        roads: Mapping[Edge, int] | None = None,
        cities: Collection[Cube] | None = None,
    ) -> dict[str, list[dict[str, object]]]:
        """The board in the shape of the JSON contract: "hexes", "vertices" and "edges".

        resources and numbers give each hex its terrain and token; a hex with no
        resource is "desert" (until resources.py deals the terrain). settlements
        maps a vertex to the player that owns it, and roads maps an edge to the
        player that built it; an edge with no road has owner None. cities holds
        the vertices upgraded to a city, so the building of a vertex is None,
        "settlement" or "city".
        """
        resources = resources or {}
        numbers = numbers or {}
        settlements = settlements or {}
        roads = roads or {}
        cities = cities or set()

        hexes = []
        for h in self.hexes:
            x, y = to_pixel(h)
            hexes.append({
                "id": h.to_id(),
                "resource": resources.get(h, "desert"),
                "number": numbers.get(h),
                "x": x,
                "y": y,
            })

        vertices = []
        for v in self.vertices:
            # v is the sum of its three hexes and to_pixel is linear, so
            # to_pixel(v) / 3 is the average of their centers: the corner.
            x, y = to_pixel(v)
            building = (
                "city" if v in cities else "settlement" if v in settlements else None
            )
            vertices.append({
                "id": v.to_id(),
                "x": x / 3,
                "y": y / 3,
                "owner": settlements.get(v),
                "building": building,
            })

        edges = []
        for edge in self.edges:
            a, b = sorted(edge)
            edges.append({
                "id": edge_to_id(edge),
                "a": a.to_id(),
                "b": b.to_id(),
                "owner": roads.get(edge),
            })

        return {"hexes": hexes, "vertices": vertices, "edges": edges}
