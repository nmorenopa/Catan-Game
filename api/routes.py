from math import cos, radians, sin

from uuid import uuid4

from fastapi import APIRouter, status, HTTPException

from api.schemas import GameState, Hexagon, PutSettlement, Vertex, Edge, Player
from game.coordinates import DIRECTIONS


router = APIRouter(prefix="/api", tags=["games"])

games_store: dict[str, GameState] = {}

@router.get("/health")
def health() -> dict[str, str]:
    return {
      "status": "ok",
      "service": "catan-api",
    }


@router.get("/games/{game_id}", response_model = GameState)
def get_game(game_id: str) -> GameState:
    game = games_store.get(game_id)
    
    if game is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GAME_NOT_FOUND"
        )
    
    return game


@router.post("/games", status_code=status.HTTP_201_CREATED, response_model=GameState)
def create_game() -> GameState:
    game_id = uuid4().hex[:8]
    game_state = build_game_state(game_id)
    games_store[game_id] = game_state
    
    return game_state


@router.post("/games/{game_id}/settlements")
def put_settlement(game_id: str, element: PutSettlement)-> dict[str, str | PutSettlement]:
    return {
      "game_id": game_id,
      "settlement": element,
    }


def build_game_state(game_id: str) -> GameState:
    center_hexagon = Hexagon(
      id="0,0,0",
      resource="desert",
      number=None,
      x=0.0,
      y=0.0,
    )
    
    vertices = [
      Vertex(
        id=(DIRECTIONS[k] + DIRECTIONS[(k+1)%6]).to_id(),
        x=round(cos(radians(60*k + 30)), 3),
        y=round(sin(radians(60*k + 30)),3),
        owner=None
      )
      for k in range(6)
    ]
    
    edges = [
      Edge(
        id = f"{vertices[k].id}|{vertices [(k+1) % 6].id}",
        a = vertices[k].id,
        b = vertices [(k+1) % 6].id,
        owner = None
      )
      for k in range(6)
    ]
    
    players = [Player(id = i) for i in range(2)]
    
    current_player = 0
    
    return GameState(
      id=game_id,
      hexes=[center_hexagon],
      vertices=vertices,
      edges=edges,
      players=players,
      current_player=current_player
    )