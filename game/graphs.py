"""Graph algorithms on the board, written by hand.

A player's road network is the subgraph G_j = (V_j, E_j) of the board graph:
E_j is the set of the player's roads and V_j is the set of their endpoints.
"""

from collections.abc import Collection, Hashable, Iterable
from typing import Generic, TypeVar

from game.board import Edge
from game.coordinates import Cube
from game.equivalence import quotient

T = TypeVar("T", bound=Hashable)


class UnionFind(Generic[T]):
    """Disjoint sets with path compression and union by size."""

    def __init__(self, elements: Iterable[T] = ()) -> None:
        self._parent: dict[T, T] = {}
        self._size: dict[T, int] = {}
        for x in elements:
            self.add(x)

    def add(self, x: T) -> None:
        """Add x as a class of its own, {x}, if it is not there yet."""
        if x not in self._parent:
            self._parent[x] = x
            self._size[x] = 1

    def find(self, x: T) -> T:
        """The representative of the class of x. Raises KeyError if x was never added."""
        root = x
        while self._parent[root] != root:
            root = self._parent[root]
        # Path compression: every node on the way now points straight at the root.
        while x != root:
            next_x = self._parent[x]
            self._parent[x] = root
            x = next_x
        return root

    def union(self, a: T, b: T) -> bool:
        """Join the classes of a and b. Returns False if they were already one class."""
        root_a, root_b = self.find(a), self.find(b)
        if root_a == root_b:
            return False
        # Union by size: the smaller tree hangs from the root of the larger one.
        if self._size[root_a] < self._size[root_b]:
            root_a, root_b = root_b, root_a
        self._parent[root_b] = root_a
        self._size[root_a] += self._size[root_b]
        return True

    def connected(self, a: T, b: T) -> bool:
        """a ~ b: a and b are in the same class."""
        return self.find(a) == self.find(b)

    def classes(self) -> list[frozenset[T]]:
        """The partition into classes."""
        return list(quotient(self._parent, key=self.find).values())


def road_components(roads: Iterable[Edge]) -> list[frozenset[Cube]]:
    """The connected components of the road network G_j = (V_j, E_j)."""
    sets: UnionFind[Cube] = UnionFind()
    for u, v in roads:
        sets.add(u)
        sets.add(v)
        sets.union(u, v)
    return sorted(sets.classes(), key=min)


def longest_trail(
    roads: Iterable[Edge], blocked: Collection[Cube] = frozenset()
) -> tuple[Cube, ...]:
    """A longest trail of the road network: a walk that never repeats an edge.

    A trail may start or end at a vertex of `blocked` (a rival's building) but
    may not go through it. Returns the vertices of the trail in order, or ()
    if there are no roads.
    """
    adjacency: dict[Cube, list[Edge]] = {}
    for edge in sorted(set(roads), key=sorted):
        for v in edge:
            adjacency.setdefault(v, []).append(edge)

    used: set[Edge] = set()

    def extend(v: Cube) -> list[Cube]:
        """The longest trail that starts at v and uses only roads not in `used`."""
        best = [v]
        if used and v in blocked:
            return best  # the trail reached a rival's building: it stops here
        for edge in adjacency[v]:
            if edge not in used:
                (w,) = edge - {v}
                used.add(edge)
                candidate = [v] + extend(w)
                used.remove(edge)
                if len(candidate) > len(best):
                    best = candidate
        return best

    best: list[Cube] = []
    for start in sorted(adjacency):
        trail = extend(start)
        if len(trail) > len(best):
            best = trail
    return tuple(best)


def longest_road(roads: Iterable[Edge], blocked: Collection[Cube] = frozenset()) -> int:
    """The number of roads in a longest trail (see longest_trail), 0 with no roads."""
    return max(len(longest_trail(roads, blocked)) - 1, 0)
