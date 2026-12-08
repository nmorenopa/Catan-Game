from game.board import Board
from game.coordinates import Cube

# Error codes
VERTEX_OCCUPIED = "VERTEX_OCCUPIED"
DISTANCE_RULE = "DISTANCE_RULE"

def validate_settlement(
    board: Board,
    settlements: dict[Cube, int],
    player: int,
    vertex: Cube
) ->list[str]:
    """Return a list of violated rule codes for placing a settlement (an empty list means a valid move).
    The `player` parameter is not used yet; it is reserved for upcoming rules r and s."""
    
    errors: list[str] = []
    
    if vertex in settlements:
        errors.append(VERTEX_OCCUPIED)
    
    neighbors = board.neighbors(vertex)
    keys_settlements = settlements.keys()
    
    if not neighbors.isdisjoint(keys_settlements):
        errors.append(DISTANCE_RULE)
    
    return errors