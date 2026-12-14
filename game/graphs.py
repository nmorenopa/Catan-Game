"""Graph algorithms on the board, written by hand.

A player's road network is the subgraph G_j = (V_j, E_j) of the board graph:
E_j is the set of the player's roads and V_j is the set of their endpoints.
"""

from collections import Counter
from collections.abc import Callable, Collection, Hashable, Iterable, Mapping
from typing import Generic, TypeVar

from game.board import Board, Edge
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


FREE_EDGE_COST = 1  # an edge without a road: one road still to build
OWN_ROAD_COST = 0  # a road the player already has


def dijkstra(
    board: Board,
    weight: Callable[[Cube, Cube], int | None],
    source: Cube,
    blocked: Collection[Cube] = frozenset(),
) -> tuple[dict[Cube, int], dict[Cube, Cube]]:
    """Dijkstra's algorithm on the board graph with weights w(u, v) >= 0.

    weight(u, v) is the weight of the edge {u, v}, or None if the edge cannot be
    used. A vertex of `blocked` can be reached but not crossed: no edge leaves
    it, unless it is the source.

    Every step picks the unvisited vertex u with the smallest label L(u), fixes
    it, and tries the shortcut L(u) + w(u, v) < L(v) for each neighbor v. A
    vertex without a label has L = infinity. Returns (L, previous): L(v) is the
    weight of a cheapest path from source to v, only for the vertices it can
    reach, and previous[v] is the vertex before v on that path (the
    shortest-path tree).

    Raises ValueError if source is not a vertex of the board."""
    board.neighbors(source)  # only to raise ValueError on a vertex off the board
    label: dict[Cube, int] = {source: 0}
    previous: dict[Cube, Cube] = {}
    visited: set[Cube] = set()
    while unvisited := [v for v in label if v not in visited]:
        u = min(unvisited, key=lambda v: (label[v], v))  # ties: the smallest vertex
        visited.add(u)
        if u in blocked and u != source:
            continue  # the path may end at u but not go on from it
        for v in board.neighbors(u):
            w = weight(u, v)
            if w is None or v in visited:
                continue
            if v not in label or label[u] + w < label[v]:
                label[v] = label[u] + w
                previous[v] = u
    return label, previous


def cheapest_path(
    board: Board,
    roads: Mapping[Edge, int],
    owners: Mapping[Cube, int],
    player: int,
    start: Cube,
    end: Cube,
) -> tuple[tuple[Cube, ...], int] | None:
    """A cheapest way for `player` to join start and end with roads (Dijkstra).

    Weighted graph: an edge without a road weighs 1, a road of the player
    weighs 0, and a rival's road cannot be used. A vertex with a rival's
    building may be an end of the path but not a middle vertex, because it cuts
    the network (the rule of validate_road). So the weight of the path is the
    number of roads the player still has to build.

    Returns (the vertices of the path in order, its weight), or None if there is
    no path. Raises ValueError if start or end is not a vertex of the board."""
    board.neighbors(end)  # only to raise ValueError on a vertex off the board

    def weight(u: Cube, v: Cube) -> int | None:
        owner = roads.get(frozenset({u, v}))
        if owner is None:
            return FREE_EDGE_COST
        return OWN_ROAD_COST if owner == player else None

    rivals = {v for v, owner in owners.items() if owner != player}
    label, previous = dijkstra(board, weight, start, blocked=rivals)
    if end not in label:
        return None
    path = [end]
    while path[-1] != start:
        path.append(previous[path[-1]])  # walk back up the shortest-path tree
    return tuple(reversed(path)), label[end]


WeightedEdge = tuple[T, T, int]  # (u, v, w): the edge {u, v} with weight w


def kruskal(vertices: Iterable[T], edges: Iterable[WeightedEdge[T]]) -> list[WeightedEdge[T]]:
    """Kruskal's algorithm: a minimum spanning forest of the weighted graph (V, E).

    Takes the edges from the lightest to the heaviest and keeps an edge when its
    ends are still in different components, that is, when it closes no cycle
    (checked with the union-find of M4). On a connected graph the result is a
    minimum spanning tree, with |V| - 1 edges. Ties keep the order of `edges`.

    Every end of an edge must be in `vertices`. Returns the chosen edges in the
    order they were taken."""
    forest: UnionFind[T] = UnionFind(vertices)
    chosen: list[WeightedEdge[T]] = []
    for u, v, w in sorted(edges, key=lambda edge: edge[2]):
        if forest.union(u, v):  # False if u and v were already joined: a cycle
            chosen.append((u, v, w))
    return chosen


def prim(vertices: Iterable[T], edges: Iterable[WeightedEdge[T]]) -> list[WeightedEdge[T]]:
    """Prim's algorithm: a minimum spanning forest of the weighted graph (V, E).

    Grows a tree from one vertex: every step adds the lightest edge with exactly
    one end in the tree. When no edge leaves the tree, its connected component
    is spanned, and a new tree starts at the next vertex not yet reached. Ties
    go to the vertex that comes first in `vertices`.

    Every end of an edge must be in `vertices`. Returns the chosen edges in the
    order they were added, each one as (vertex in the tree, new vertex, weight)."""
    order = {v: i for i, v in enumerate(dict.fromkeys(vertices))}
    adjacency: dict[T, list[tuple[T, int]]] = {v: [] for v in order}
    for u, v, w in edges:
        adjacency[u].append((v, w))
        adjacency[v].append((u, w))

    in_tree: set[T] = set()
    # crossing[v]: the lightest edge seen so far that joins v, still outside, to the tree
    crossing: dict[T, WeightedEdge[T]] = {}

    def add_to_tree(u: T) -> None:
        in_tree.add(u)
        for v, w in adjacency[u]:
            if v not in in_tree and (v not in crossing or w < crossing[v][2]):
                crossing[v] = (u, v, w)

    chosen: list[WeightedEdge[T]] = []
    for root in order:
        if root in in_tree:
            continue
        add_to_tree(root)  # a new tree: one for each connected component
        while crossing:
            v = min(crossing, key=lambda x: (crossing[x][2], order[x]))
            chosen.append(crossing.pop(v))
            add_to_tree(v)
    return chosen


def _unit_weight(u: Cube, v: Cube) -> int:
    """Every edge weighs 1, so the weight of a tree is its number of edges."""
    return 1


def minimum_network(
    board: Board,
    terminals: Iterable[Cube],
    weight: Callable[[Cube, Cube], int | None] = _unit_weight,
) -> tuple[frozenset[Edge], int] | None:
    """A light tree of the board that joins every vertex of `terminals`: an
    approximation of the Steiner tree through the metric closure (Kou, Markowsky
    and Berman). Weights w(u, v) >= 0, or None if the edge cannot be used.

    1. Metric closure: the complete graph on the terminals where the edge {a, b}
       weighs d(a, b), the weight of a cheapest path (one Dijkstra per terminal).
    2. A minimum spanning tree of the closure (Prim, which suits a complete graph).
    3. Each edge {a, b} of that tree becomes a cheapest path from a to b.
    4. A minimum spanning tree of the subgraph made by those paths (Kruskal),
       which drops the cycles left where two paths meet.
    5. Leaves that are not terminals are removed, one at a time.

    The weight of the result is at most 2(1 - 1/k) times the weight of a
    lightest tree that joins the k terminals. With the default weight every edge
    weighs 1, so the weight is the number of edges of the tree.

    Returns (the edges of the tree, its weight), or None if two terminals are
    not connected. Raises ValueError if a terminal is not a vertex of the board."""
    terminals = sorted(set(terminals))
    searches = {t: dijkstra(board, weight, t) for t in terminals}

    closure: list[WeightedEdge[Cube]] = []
    for i, a in enumerate(terminals):
        label, _ = searches[a]
        for b in terminals[i + 1 :]:
            if b not in label:
                return None
            closure.append((a, b, label[b]))

    paths: set[Edge] = set()
    for a, b, _ in prim(terminals, closure):
        previous = searches[a][1]  # the shortest-path tree of a
        v = b
        while v != a:
            paths.add(frozenset({v, previous[v]}))
            v = previous[v]

    edges = [(u, v, weight(u, v)) for u, v in sorted(sorted(edge) for edge in paths)]
    vertices = {v for edge in paths for v in edge}
    tree = {frozenset({u, v}) for u, v, _ in kruskal(vertices, edges)}
    _prune_leaves(tree, keep=terminals)
    return frozenset(tree), sum(w for u, v, w in edges if frozenset({u, v}) in tree)


def _prune_leaves(tree: set[Edge], keep: Collection[Cube]) -> None:
    """Remove from the tree, one at a time, the leaves (degree 1) not in `keep`."""
    degree = Counter(v for edge in tree for v in edge)
    leaves = [v for v, d in degree.items() if d == 1 and v not in keep]
    while leaves:
        v = leaves.pop()
        if degree[v] != 1:
            continue  # no longer a leaf
        (edge,) = (e for e in tree if v in e)
        tree.remove(edge)
        (u,) = edge - {v}
        degree[u] -= 1
        if degree[u] == 1 and u not in keep:
            leaves.append(u)
