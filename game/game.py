import random
import secrets

from game.board import Board, Edge
from game.coordinates import Cube
from game.costs import (
    CITY,
    COSTS,
    RESOURCES,
    ROAD,
    SETTLEMENT,
    TRADE_RATE,
    bank_trade,
    empty_inventory,
    pay,
    receive,
)
from game.dice import hexes_by_number
from game.resources import deal
from game.rules import validate_city, validate_cost, validate_road, validate_settlement
from game.scoring import longest_road_holder, road_lengths, scores, winner

# Error codes
NOT_YOUR_TURN = "NOT_YOUR_TURN"
WRONG_PHASE = "WRONG_PHASE"
GAME_OVER = "GAME_OVER"
SAME_RESOURCE = "SAME_RESOURCE"

# Phases
SETUP = "setup"
ROLL = "roll"
BUILD = "build"
FINISHED = "finished"

SETTLEMENT_YIELD = 1
CITY_YIELD = 2


def production(
    board: Board,
    resources: dict[Cube, str],
    numbers: dict[Cube, int],
    owners: dict[Cube, int],
    cities: set[Cube],
    total: int,
    num_players: int,
) -> list[dict[str, int]]:
    """What each player collects when the dice add up to `total`.

    The hexes that produce are the class of `total` in the quotient
    hexes_by_number (the preimage number^-1(total)). Each one pays its resource
    to every building on its corners (the incidence relation vertices_of):
    1 per settlement, 2 per city. A 7 has no hexes, so it produces nothing."""
    gains = [empty_inventory() for _ in range(num_players)]
    for h in hexes_by_number(numbers).get(total, frozenset()):
        for v in board.vertices_of(h):
            if v in owners:
                amount = CITY_YIELD if v in cities else SETTLEMENT_YIELD
                gains[owners[v]][resources[h]] += amount
    return gains


class IllegalMove(Exception):
    """Raised when a player attempts an action that violates turn or board rules."""

    def __init__(self, codes: list[str]) -> None:
        self.codes = codes
        super().__init__(f"Illegal move: {', '.join(codes)}")


class Game:
    """Holds the mutable state and turn flow of a Catan match."""

    def __init__(
        self, board: Board | None = None, num_players: int = 2, seed: int | None = None
    ) -> None:
        self.board: Board = board if board is not None else Board()
        # deal() needs a seed: without one, draw it so that every game is different.
        if seed is None:
            seed = secrets.randbits(32)
        self.resources, self.numbers = deal(self.board, seed)
        self._dice: random.Random = random.Random(seed)
        self.num_players: int = num_players
        self.inventories: list[dict[str, int]] = [
            empty_inventory() for _ in range(num_players)
        ]
        self.settlements: dict[Cube, int] = {}  # owner of every building; a city keeps it
        self.cities: set[Cube] = set()
        self.roads: dict[Edge, int] = {}  # owner of every built road
        self.longest_road_holder: int | None = None
        self.phase: str = SETUP
        self.dice: tuple[int, int] | None = None
        self.winner: int | None = None
        self.turn_index: int = 0  # step of the snake order, used only in setup
        self._turn_player: int = 0  # whose turn it is after setup
        self._pending_settlement: Cube | None = None  # setup: the settlement waiting for its road

        # Snake order of the initial phase: 0, 1, ..., n-1, n-1, ..., 1, 0.
        self.turn_order = [
            i
            for seq in (range(num_players), range(num_players - 1, -1, -1))
            for i in seq
        ]

    @property
    def current_player(self) -> int | None:
        """Who must act: snake order in setup, round robin after it, None once finished."""
        if self.phase == FINISHED:
            return None
        if self.phase == SETUP:
            return self.turn_order[self.turn_index]
        return self._turn_player

    @property
    def pending_settlement(self) -> Cube | None:
        """In setup, the settlement just placed that still waits for its road; else None."""
        return self._pending_settlement

    def _require(self, player: int, *phases: str) -> None:
        """Raise IllegalMove unless `player` may act right now in one of `phases`."""
        if self.phase == FINISHED:
            raise IllegalMove([GAME_OVER])
        if player != self.current_player:
            raise IllegalMove([NOT_YOUR_TURN])
        if self.phase not in phases:
            raise IllegalMove([WRONG_PHASE])

    def place_settlement(self, player: int, vertex: Cube) -> None:
        """Place a settlement: free in setup (then its road comes), paying its cost in build.

        Raises ValueError if vertex is not a vertex of the board."""
        self._require(player, SETUP, BUILD)
        if self.phase == SETUP:
            if self._pending_settlement is not None:
                raise IllegalMove([WRONG_PHASE])
            errors = validate_settlement(self.board, self.settlements, player, vertex)
        else:
            errors = validate_settlement(
                self.board,
                self.settlements,
                player,
                vertex,
                roads=self.roads,
                initial=False,
            ) + validate_cost(self.inventories[player], COSTS[SETTLEMENT])
        if errors:
            raise IllegalMove(errors)

        self.settlements[vertex] = player
        if self.phase == SETUP:
            self._pending_settlement = vertex
        else:
            self.inventories[player] = pay(self.inventories[player], COSTS[SETTLEMENT])
            self._update_longest_road()
            self.check_winner()

    def upgrade_to_city(self, player: int, vertex: Cube) -> None:
        """Turn a settlement of player into a city: 1 point becomes 2, and it collects 2 cards.

        Raises ValueError if vertex is not a vertex of the board."""
        self._require(player, BUILD)
        errors = validate_city(
            self.board,
            self.settlements,
            self.cities,
            player,
            vertex,
        ) + validate_cost(self.inventories[player], COSTS[CITY])
        if errors:
            raise IllegalMove(errors)

        self.cities.add(vertex)  # the owner in self.settlements stays the same
        self.inventories[player] = pay(self.inventories[player], COSTS[CITY])
        self.check_winner()

    def trade(self, player: int, give: str, get: str) -> None:
        """Trade TRADE_RATE cards of `give` for 1 card of `get` with the bank (only in build).

        Raises ValueError if give or get is not a resource of R."""
        self._require(player, BUILD)
        if give not in RESOURCES or get not in RESOURCES:
            raise ValueError(f"cannot trade {give!r} for {get!r}: both must be in {RESOURCES}")

        errors = []
        if give == get:
            errors.append(SAME_RESOURCE)
        errors += validate_cost(self.inventories[player], {give: TRADE_RATE})
        if errors:
            raise IllegalMove(errors)

        self.inventories[player] = bank_trade(self.inventories[player], give, get)

    def place_road(self, player: int, edge: Edge) -> None:
        """Place a road: free beside the new settlement in setup, paying its cost in build.

        Raises ValueError if edge is not an edge of the board."""
        self._require(player, SETUP, BUILD)
        if self.phase == SETUP:
            if self._pending_settlement is None:
                raise IllegalMove([WRONG_PHASE])  # the settlement comes first
            errors = validate_road(
                self.board, self.roads, self.settlements, player, edge,
                anchor=self._pending_settlement,
            )
        else:
            errors = validate_road(
                self.board, self.roads, self.settlements, player, edge
            ) + validate_cost(self.inventories[player], COSTS[ROAD])
        if errors:
            raise IllegalMove(errors)

        self.roads[edge] = player
        if self.phase == SETUP:
            self._pending_settlement = None
            self._advance_setup()
        else:
            self.inventories[player] = pay(self.inventories[player], COSTS[ROAD])
            self._update_longest_road()
            self.check_winner()

    def _update_longest_road(self) -> None:
        """Recompute who holds the longest road bonus.

        Uses the longest trail of every network (M5: a DFS that never repeats an
        edge) and the holder rule of M10."""
        lengths = road_lengths(self.num_players, self.roads, self.settlements)
        self.longest_road_holder = longest_road_holder(lengths, self.longest_road_holder)

    def _advance_setup(self) -> None:
        """Next step of the snake order; after the last one, the first normal turn begins."""
        self.turn_index += 1
        if self.turn_index >= len(self.turn_order):
            self.phase = ROLL
            self._turn_player = 0

    def roll_dice(self, player: int) -> tuple[int, int]:
        """Roll two fair dice: a uniform outcome (a, b) of Omega = {1..6} x {1..6} (36 cases).

        Every player collects the production of a + b, then the phase moves to build."""
        self._require(player, ROLL)
        d1 = self._dice.randint(1, 6)
        d2 = self._dice.randint(1, 6)
        self.dice = (d1, d2)
        gains = production(
            self.board,
            self.resources,
            self.numbers,
            self.settlements,
            self.cities,
            d1 + d2,
            self.num_players,
        )
        self.inventories = [
            receive(inv, g) for inv, g in zip(self.inventories, gains)
        ]
        self.phase = BUILD
        return self.dice

    def end_turn(self, player: int) -> None:
        """Pass the turn: j -> (j + 1) mod n, a cyclic order on the players."""
        self._require(player, BUILD)
        self.dice = None
        self._turn_player = (self._turn_player + 1) % self.num_players
        self.phase = ROLL

    def victory_points(self) -> list[int]:
        """The points of every player: the weighted sum of scoring.scores (M10)."""
        return scores(
            self.num_players, self.settlements, self.cities, self.longest_road_holder
        )

    def check_winner(self) -> None:
        """Finish the game if the current player has 10 or more points.

        N8 and N9 call it after every build."""
        if self.phase in (SETUP, FINISHED) or self.current_player is None:
            return
        w = winner(self.victory_points(), self.current_player)
        if w is not None:
            self.winner = w
            self.phase = FINISHED
