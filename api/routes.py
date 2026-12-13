"""The HTTP API: FastAPI serves the functions of api/service.py.

Every route hands its path, query and body to the service, which returns the payload of
the answer; a ServiceError becomes an HTTPException with the same status and detail. The
logic and the error codes live in the service, which the web also runs with Pyodide; here
are only the routes and their models, the JSON contract that /docs shows.
"""

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, status

from api import service
from api.schemas import (
    GameState,
    LegalMoves,
    NetworkRequest,
    NetworkResponse,
    PathRequest,
    PathResponse,
    PlayerAction,
    PutCity,
    PutRoad,
    PutSettlement,
    Trade,
)
from api.service import Payload, ServiceError
from api.service import games_store  # noqa: F401 (the store of the service; tests reach it here)

router = APIRouter(prefix="/api", tags=["games"])

# Error format (see service.py): every 404 (GAME_NOT_FOUND, VERTEX_NOT_FOUND,
# EDGE_NOT_FOUND) is a plain string in "detail"; every 400 is a LIST of codes in "detail":
# the codes of an illegal move (IllegalMove), or ["NO_PATH"] from /path.


def serve(operation: Callable[..., Payload], *arguments: Any) -> Payload:
    """Run an operation of the service and translate its errors to HTTP."""
    try:
        return operation(*arguments)
    except ServiceError as error:
        raise HTTPException(status_code=error.status, detail=error.detail)


@router.get("/health")
def health() -> dict[str, str]:
    return service.health()


@router.get("/games/{game_id}", response_model=GameState)
def get_game(game_id: str) -> Payload:
    return serve(service.get_game, game_id)


@router.post("/games", status_code=status.HTTP_201_CREATED, response_model=GameState)
def create_game() -> Payload:
    return serve(service.create_game)


@router.get("/games/{game_id}/legal-moves", response_model=LegalMoves)
def get_legal_moves(game_id: str, player: int) -> Payload:
    """What `player` can build right now; empty lists if it is not their turn."""
    return serve(service.get_legal_moves, game_id, player)


@router.post("/games/{game_id}/settlements", response_model=GameState)
def put_settlement(game_id: str, body: PutSettlement) -> Payload:
    return serve(service.put_settlement, game_id, body)


@router.post("/games/{game_id}/roads", response_model=GameState)
def put_road(game_id: str, body: PutRoad) -> Payload:
    return serve(service.put_road, game_id, body)


@router.post("/games/{game_id}/cities", response_model=GameState)
def put_city(game_id: str, body: PutCity) -> Payload:
    return serve(service.put_city, game_id, body)


@router.post("/games/{game_id}/roll", response_model=GameState)
def roll(game_id: str, body: PlayerAction) -> Payload:
    return serve(service.roll, game_id, body)


@router.post("/games/{game_id}/end-turn", response_model=GameState)
def end_turn(game_id: str, body: PlayerAction) -> Payload:
    return serve(service.end_turn, game_id, body)


@router.post("/games/{game_id}/trade", response_model=GameState)
def trade(game_id: str, body: Trade) -> Payload:
    return serve(service.trade, game_id, body)


@router.post("/games/{game_id}/path", response_model=PathResponse)
def find_path(game_id: str, body: PathRequest) -> Payload:
    """A cheapest way for `player` to join `from` and `to` with roads (cheapest_path, M6).

    A question, not a move: no turn or phase check, and the game does not change."""
    return serve(service.find_path, game_id, body)


@router.post("/games/{game_id}/network", response_model=NetworkResponse)
def find_network(game_id: str, body: NetworkRequest) -> Payload:
    """A light tree of the whole board that joins `vertices` (minimum_network, M7).

    Every edge weighs 1, so cost is the number of edges. With unit weights the board is
    connected, so minimum_network never returns None here."""
    return serve(service.find_network, game_id, body)
