"""Legal moves: the truth sets of the predicates Can(j, x) of rules.py.

The truth set of a predicate P(x) over a finite universe U is {x in U : P(x)}.
The legal settlements of player j are the truth set of Can(j, v) over the
vertices V, the legal roads that of Can(j, e) over the edges E, and the legal
cities that of "v holds a settlement of j that is not a city yet" over V.
"""

from collections.abc import Collection, Mapping
from typing import NamedTuple

from game.board import Board, Edge
from game.coordinates import Cube
from game.costs import CITY, COSTS, ROAD, SETTLEMENT
from game.game import BUILD, SETUP, Game
from game.rules import validate_city, validate_cost, validate_road, validate_settlement


class LegalMoves(NamedTuple):
    """What a player can build right now, in the order of board.vertices and board.edges."""

    settlements: list[Cube]
    roads: list[Edge]
    cities: list[Cube]


def _affordable(inventory: Mapping[str, int] | None, building: str) -> bool:
    """True if the building is free (inventory None, as in setup) or the inventory pays it."""
    return inventory is None or not validate_cost(inventory, COSTS[building])


def legal_settlements(
    board: Board,
    settlements: Mapping[Cube, int],
    player: int,
    roads: Mapping[Edge, int] | None = None,
    initial: bool = True,
    inventory: Mapping[str, int] | None = None,
) -> list[Cube]:
    """The truth set {v in V : Can(j, v)}, with Can(j, v) = p and q and (r or s)
    as in validate_settlement.

    With an inventory the settlement must also be paid. The cost does not depend
    on v, so when it fails the conjunction is false for every v and the set is
    empty."""
    if not _affordable(inventory, SETTLEMENT):
        return []
    return [
        v
        for v in board.vertices
        if not validate_settlement(board, settlements, player, v, roads=roads, initial=initial)
    ]


def legal_roads(
    board: Board,
    roads: Mapping[Edge, int],
    owners: Mapping[Cube, int],
    player: int,
    anchor: Cube | None = None,
    inventory: Mapping[str, int] | None = None,
) -> list[Edge]:
    """The truth set {e in E : Can(j, e)}, with Can(j, e) = p and (r or s) as in
    validate_road (in setup, "anchor is an endpoint of e" replaces r or s).

    With an inventory the road must also be paid, as in legal_settlements."""
    if not _affordable(inventory, ROAD):
        return []
    return [
        e
        for e in board.edges
        if not validate_road(board, roads, owners, player, e, anchor=anchor)
    ]


def legal_cities(
    board: Board,
    settlements: Mapping[Cube, int],
    cities: Collection[Cube],
    player: int,
    inventory: Mapping[str, int] | None = None,
) -> list[Cube]:
    """The truth set {v in V : settlements(v) = j and v not in cities}, as in
    validate_city.

    With an inventory the city must also be paid, as in legal_settlements."""
    if not _affordable(inventory, CITY):
        return []
    return [
        v
        for v in board.vertices
        if not validate_city(board, settlements, cities, player, v)
    ]


def legal_moves(game: Game, player: int) -> LegalMoves:
    """Everything `player` can build right now in `game` (the body of GET /legal-moves).

    The lists are empty if it is not the player's turn, before rolling the dice,
    and once the game is finished. In setup: first the free vertices that keep
    the distance rule, then the edges at the settlement just placed. In build:
    everything the rules allow and the inventory can pay for. A move is in the
    lists exactly when Game would accept it."""
    nothing = LegalMoves([], [], [])
    if player != game.current_player:  # also when finished: current_player is None
        return nothing

    board = game.board
    if game.phase == SETUP:
        anchor = game.pending_settlement
        if anchor is None:
            return LegalMoves(legal_settlements(board, game.settlements, player), [], [])
        return LegalMoves(
            [], legal_roads(board, game.roads, game.settlements, player, anchor=anchor), []
        )

    if game.phase == BUILD:
        inventory = game.inventories[player]
        return LegalMoves(
            legal_settlements(
                board,
                game.settlements,
                player,
                roads=game.roads,
                initial=False,
                inventory=inventory,
            ),
            legal_roads(board, game.roads, game.settlements, player, inventory=inventory),
            legal_cities(board, game.settlements, game.cities, player, inventory=inventory),
        )

    return nothing  # roll: the dice come first
