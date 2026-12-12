from collections.abc import Collection, Mapping

from game.board import Board, Edge
from game.coordinates import Cube
from game.costs import can_afford

# Error codes
VERTEX_OCCUPIED = "VERTEX_OCCUPIED"
DISTANCE_RULE = "DISTANCE_RULE"
EDGE_OCCUPIED = "EDGE_OCCUPIED"
NOT_CONNECTED = "NOT_CONNECTED"
NOT_ENOUGH_RESOURCES = "NOT_ENOUGH_RESOURCES"
NO_SETTLEMENT_TO_UPGRADE = "NO_SETTLEMENT_TO_UPGRADE"


def validate_settlement(
    board: Board,
    settlements: Mapping[Cube, int],
    player: int,
    vertex: Cube,
    roads: Mapping[Edge, int] | None = None,
    initial: bool = True,
) -> list[str]:
    """Violated rule codes for a settlement on vertex v (an empty list means a valid move).

    Propositional logic: Can(j, v) = p and q and (r or s), with
      p: v is free,
      q: no neighbor of v holds a building (the distance rule: the settlements
         form an independent set of the board graph),
      r: v touches a road of j,
      s: the game is in the initial phase.

    Raises ValueError if vertex is not a vertex of the board."""
    neighbors = board.neighbors(vertex)
    errors: list[str] = []

    if vertex in settlements:
        errors.append(VERTEX_OCCUPIED)

    if not neighbors.isdisjoint(settlements):
        errors.append(DISTANCE_RULE)

    active_roads = roads or {}
    r = any(active_roads.get(frozenset({vertex, w})) == player for w in neighbors)
    s = initial
    if not (r or s):
        errors.append(NOT_CONNECTED)

    return errors


def validate_city(
    board: Board,
    settlements: Mapping[Cube, int],
    cities: Collection[Cube],
    player: int,
    vertex: Cube,
) -> list[str]:
    """[NO_SETTLEMENT_TO_UPGRADE] unless v holds a settlement of j that is not a city yet:
    settlements(v) = j and v not in cities.

    Raises ValueError if vertex is not a vertex of the board."""
    board.neighbors(vertex)  # only to raise ValueError on a vertex off the board
    if settlements.get(vertex) != player or vertex in cities:
        return [NO_SETTLEMENT_TO_UPGRADE]
    return []


def validate_road(
    board: Board,
    roads: Mapping[Edge, int],
    owners: Mapping[Cube, int],
    player: int,
    edge: Edge,
    anchor: Cube | None = None,
) -> list[str]:
    """Violated rule codes for a road on edge = {a, b} (an empty list means a valid move).

    Propositional logic: Can(j, e) = p and (r or s), with
      p: e is free,
      r: a or b holds a building of j,
      s: a or b, with no rival building on it, touches another road of j
         (graph connectivity: the new road extends the network of j).
    In the initial phase `anchor` is the settlement just placed, and r or s is
    replaced by "anchor is an endpoint of e".

    Raises ValueError if edge is not an edge of the board."""
    if len(edge) != 2:
        raise ValueError("an edge needs two different vertices")
    a, b = sorted(edge)
    if b not in board.neighbors(a):  # neighbors() raises if a is not a vertex
        raise ValueError(f"{a.to_id()}|{b.to_id()} is not an edge of this board")

    errors: list[str] = []
    if edge in roads:
        errors.append(EDGE_OCCUPIED)

    if anchor is not None:
        connected = anchor in edge
    else:
        r = _has_building(owners, player, a) or _has_building(owners, player, b)
        s = _extends_network(board, roads, owners, player, a) or _extends_network(
            board, roads, owners, player, b
        )
        connected = r or s
    if not connected:
        errors.append(NOT_CONNECTED)
    return errors


def _has_building(owners: Mapping[Cube, int], player: int, x: Cube) -> bool:
    """Proposition r for one endpoint: x holds a building of player."""
    return owners.get(x) == player


def _extends_network(
    board: Board,
    roads: Mapping[Edge, int],
    owners: Mapping[Cube, int],
    player: int,
    x: Cube,
) -> bool:
    """Proposition s for one endpoint: x is not cut by a rival building and touches a road of player."""
    if owners.get(x) not in (None, player):
        return False
    return any(roads.get(frozenset({x, w})) == player for w in board.neighbors(x))


def validate_cost(inventory: Mapping[str, int], cost: Mapping[str, int]) -> list[str]:
    """[NOT_ENOUGH_RESOURCES] unless the inventory dominates the cost pointwise (can_afford)."""
    return [] if can_afford(inventory, cost) else [NOT_ENOUGH_RESOURCES]
