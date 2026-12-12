from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from api.schemas import GameState, PutRoad, PutSettlement
from game.board import Edge
from game.coordinates import Cube
from game.game import Game, IllegalMove

router = APIRouter(prefix="/api", tags=["games"])

# In-memory store: game id -> Game.
games_store: dict[str, Game] = {}

# Error format: GAME_NOT_FOUND, VERTEX_NOT_FOUND and EDGE_NOT_FOUND are a plain string in "detail";
# an illegal move (IllegalMove) is a LIST of codes in "detail".


@router.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "catan-api",
    }


@router.get("/games/{game_id}", response_model=GameState)
def get_game(game_id: str) -> GameState:
    return to_game_state(game_id, find_game(game_id))


@router.post("/games", status_code=status.HTTP_201_CREATED, response_model=GameState)
def create_game() -> GameState:
    game_id = uuid4().hex[:8]
    game = Game()
    games_store[game_id] = game

    return to_game_state(game_id, game)


@router.post("/games/{game_id}/settlements", response_model=GameState)
def put_settlement(game_id: str, element: PutSettlement) -> GameState:
    game = find_game(game_id)

    try:
        vertex = Cube.from_id(element.vertex)
        game.place_settlement(element.player, vertex)
    except ValueError:
        # Malformed id, or a vertex that is not on the board.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="VERTEX_NOT_FOUND",
        )
    except IllegalMove as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error.codes,
        )

    return to_game_state(game_id, game)


@router.post("/games/{game_id}/roads", response_model=GameState)
def put_road(game_id: str, element: PutRoad) -> GameState:
    game = find_game(game_id)

    try:
        edge = parse_edge(element.edge)
        game.place_road(element.player, edge)
    except ValueError:
        # Malformed id, or a pair of vertices that is not an edge of the board.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="EDGE_NOT_FOUND",
        )
    except IllegalMove as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error.codes,
        )

    return to_game_state(game_id, game)


def parse_edge(text: str) -> Edge:
    """Translate the id "a|b" into the pair {a, b}. Raises ValueError if it is malformed."""
    parts = text.split("|")
    if len(parts) != 2:
        raise ValueError(f"an edge id has two vertex ids, got {text!r}")
    return frozenset(Cube.from_id(part) for part in parts)


def find_game(game_id: str) -> Game:
    """Return the stored game or raise 404 GAME_NOT_FOUND."""
    game = games_store.get(game_id)
    if game is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GAME_NOT_FOUND",
        )
    return game


def to_game_state(game_id: str, game: Game) -> GameState:
    """Convert a Game into the GameState of the JSON contract."""
    board = game.board.to_dict(
        resources=game.resources,
        numbers=game.numbers,
        settlements=game.settlements,
        roads=game.roads,
    )
    return GameState(
        id=game_id,
        hexes=board["hexes"],
        vertices=board["vertices"],
        edges=board["edges"],
        players=[{"id": i} for i in range(game.num_players)],
        current_player=game.current_player,
    )
