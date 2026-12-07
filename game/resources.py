"""Terrains and number tokens, dealt over the hexes of the board.

Let H be the 19 hexes of the standard board and
R = {brick, lumber, wool, grain, ore, desert}. A deal is a function
resource: H -> R together with a function number: H - {desert hex} -> {2, ..., 12} - {7}.
"""

import random

from game.board import STANDARD_RADIUS, Board
from game.coordinates import Cube

DESERT = "desert"

# The multiset of terrains, with multiplicities 4-4-4-3-3-1: one copy per hex.
TERRAINS: tuple[str, ...] = (
    ("lumber",) * 4
    + ("wool",) * 4
    + ("grain",) * 4
    + ("brick",) * 3
    + ("ore",) * 3
    + (DESERT,)
)

# The multiset of number tokens: one per hex that is not the desert. There is no 7.
NUMBER_TOKENS: tuple[int, ...] = (2, 3, 3, 4, 4, 5, 5, 6, 6, 8, 8, 9, 9, 10, 10, 11, 11, 12)


def deal(board: Board, seed: int) -> tuple[dict[Cube, str], dict[Cube, int]]:
    """Deal the terrains and the number tokens over the hexes of the standard board.

    The deal is a permutation of the multiset of terrains (4-4-4-3-3-1) laid on the
    hexes in order. So resource: H -> R is surjective (every terrain appears at least
    once) and not injective (19 hexes and 6 terrains: by the pigeonhole principle some
    terrain repeats). The numbers are a permutation of the multiset of tokens, laid on
    the 18 hexes that are not the desert.

    The same seed gives the same deal: the generator is a local random.Random(seed) and
    the hexes are visited in the fixed order of board.hexes.

    Returns (resources, numbers), ready for board.to_dict(resources, numbers). The
    desert hex is a key of resources but not of numbers.

    Raises ValueError if the board does not have radius 2.
    """
    if board.radius != STANDARD_RADIUS:
        raise ValueError(
            f"deal() needs the standard board of radius {STANDARD_RADIUS} "
            f"({len(TERRAINS)} hexes), got radius {board.radius}"
        )

    generator = random.Random(seed)
    terrains = list(TERRAINS)
    tokens = list(NUMBER_TOKENS)
    generator.shuffle(terrains)
    generator.shuffle(tokens)

    resources = dict(zip(board.hexes, terrains, strict=True))
    land = [h for h in board.hexes if resources[h] != DESERT]
    numbers = dict(zip(land, tokens, strict=True))
    return resources, numbers
