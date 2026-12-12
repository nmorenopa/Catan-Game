import secrets

from game.board import Board
from game.coordinates import Cube
from game.costs import empty_inventory
from game.resources import deal
from game.rules import validate_settlement

# Error codes
NOT_YOUR_TURN = "NOT_YOUR_TURN"
INITIAL_PHASE_OVER = "INITIAL_PHASE_OVER"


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
        self.num_players: int = num_players
        self.inventories: list[dict[str, int]] = [
            empty_inventory() for _ in range(num_players)
        ]
        self.settlements: dict[Cube, int] = {}
        self.turn_index: int = 0

        # Snake order of the initial phase: 0, 1, ..., n-1, n-1, ..., 1, 0.
        self.turn_order = [
            i
            for seq in (range(num_players), range(num_players - 1, -1, -1))
            for i in seq
        ]

    @property
    def current_player(self) -> int | None:
        """Return the ID of the player who must act, or None if the initial phase is over."""
        if self.turn_index >= len(self.turn_order):
            return None
        return self.turn_order[self.turn_index]

    def place_settlement(self, player: int, vertex: Cube) -> None:
        """Validate turn and board rules before placing a settlement."""
        if self.current_player is None:
            raise IllegalMove([INITIAL_PHASE_OVER])

        if player != self.current_player:
            raise IllegalMove([NOT_YOUR_TURN])

        errors = validate_settlement(self.board, self.settlements, player, vertex)
        if errors:
            raise IllegalMove(errors)

        self.settlements[vertex] = player
        self.turn_index += 1
