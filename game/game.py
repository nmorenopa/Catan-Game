import random
import secrets

from game.board import Board
from game.coordinates import Cube
from game.costs import empty_inventory, receive
from game.dice import hexes_by_number
from game.resources import deal
from game.rules import validate_settlement
from game.scoring import scores, winner

# Error codes
NOT_YOUR_TURN = "NOT_YOUR_TURN"
WRONG_PHASE = "WRONG_PHASE"
GAME_OVER = "GAME_OVER"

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
        self.longest_road_holder: int | None = None
        self.phase: str = SETUP
        self.dice: tuple[int, int] | None = None
        self.winner: int | None = None
        self.turn_index: int = 0  # step of the snake order, used only in setup
        self._turn_player: int = 0  # whose turn it is after setup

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

    def _require(self, player: int, phase: str) -> None:
        """Raise IllegalMove unless `player` may act in `phase` right now."""
        if self.phase == FINISHED:
            raise IllegalMove([GAME_OVER])
        if player != self.current_player:
            raise IllegalMove([NOT_YOUR_TURN])
        if self.phase != phase:
            raise IllegalMove([WRONG_PHASE])

    def place_settlement(self, player: int, vertex: Cube) -> None:
        """Validate turn, phase and board rules before placing a settlement."""
        self._require(player, SETUP)  # N9 will also allow BUILD, paying the cost
        errors = validate_settlement(self.board, self.settlements, player, vertex)
        if errors:
            raise IllegalMove(errors)
        self.settlements[vertex] = player
        self._advance_setup()  # N8 moves this call to place_road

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