"""Victory points and the end of the game.

The points of player j are a weighted sum

    VP(j) = 1 * S(j) + 2 * C(j) + 2 * L(j),

where S(j) and C(j) count the settlements and cities of j, and L(j) is 1 if j
holds the longest road bonus and 0 otherwise.
"""

from collections.abc import Collection, Mapping, Sequence

from game.board import Edge
from game.coordinates import Cube
from game.graphs import longest_road

SETTLEMENT_POINTS = 1
CITY_POINTS = 2
LONGEST_ROAD_POINTS = 2
LONGEST_ROAD_MIN = 5  # a road network needs a trail of at least 5 roads for the bonus
WINNING_POINTS = 10


def victory_points(settlements: int, cities: int, has_longest_road: bool) -> int:
    """VP = 1 * settlements + 2 * cities + 2 * [has the longest road bonus]."""
    return (
        SETTLEMENT_POINTS * settlements
        + CITY_POINTS * cities
        + LONGEST_ROAD_POINTS * int(has_longest_road)
    )


def scores(
    num_players: int,
    owners: Mapping[Cube, int],
    cities: Collection[Cube],
    longest_road_holder: int | None,
) -> list[int]:
    """The victory points of every player, as a list indexed by player id.

    owners maps each vertex with a building to its owner (a city keeps the owner
    of the settlement it replaced); cities holds the vertices upgraded to a city."""
    settlement_count = [0] * num_players
    city_count = [0] * num_players
    for v, player in owners.items():
        if v in cities:
            city_count[player] += 1
        else:
            settlement_count[player] += 1
    return [
        victory_points(settlement_count[j], city_count[j], j == longest_road_holder)
        for j in range(num_players)
    ]


def road_lengths(
    num_players: int, roads: Mapping[Edge, int], owners: Mapping[Cube, int]
) -> list[int]:
    """The length of each player's longest road; a rival's building cuts it.

    roads maps each built edge to its owner, owners each vertex with a building."""
    lengths = []
    for player in range(num_players):
        own_roads = [edge for edge, owner in roads.items() if owner == player]
        rivals = {v for v, owner in owners.items() if owner != player}
        lengths.append(longest_road(own_roads, blocked=rivals))
    return lengths


def longest_road_holder(lengths: Sequence[int], holder: int | None = None) -> int | None:
    """Who holds the longest road bonus, given every player's road length.

    The bonus needs at least LONGEST_ROAD_MIN roads and the longest of all. On a
    tie the current holder keeps it; if the holder is not among the tied players,
    nobody gets it."""
    best = max(lengths, default=0)
    if best < LONGEST_ROAD_MIN:
        return None
    leaders = [player for player, length in enumerate(lengths) if length == best]
    if holder in leaders:
        return holder
    if len(leaders) == 1:
        return leaders[0]
    return None


def winner(points: Sequence[int], current_player: int) -> int | None:
    """The current player wins when they have at least WINNING_POINTS on their turn."""
    if points[current_player] >= WINNING_POINTS:
        return current_player
    return None
