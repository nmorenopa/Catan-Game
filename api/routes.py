from collections.abc import Callable
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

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
from game.board import Edge, edge_to_id
from game.coordinates import Cube
from game.game import Game, IllegalMove
from game.graphs import cheapest_path, minimum_network
from game.legal import legal_moves

router = APIRouter(prefix="/api", tags=["games"])

# In-memory store: game id -> Game.
games_store: dict[str, Game] = {}

# Error format: every 404 (GAME_NOT_FOUND, VERTEX_NOT_FOUND, EDGE_NOT_FOUND) is a plain
# string in "detail"; every 400 is a LIST of codes in "detail": the codes of an illegal
# move (IllegalMove), or ["NO_PATH"] from /path.


def run_move(game_id: str, move: Callable[[Game], None], not_found: str | None = None) -> GameState:
    """Apply a move to a stored game and translate its errors to HTTP.

    IllegalMove -> 400 with the list of codes; ValueError -> 404 with `not_found`
    (a malformed id, or a vertex or edge that is not on the board)."""
    game = find_game(game_id)
    try:
        move(game)
    except ValueError:
        if not_found is None:
            raise
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=not_found)
    except IllegalMove as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=error.codes)

    return to_game_state(game_id, game)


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


@router.get("/games/{game_id}/legal-moves", response_model=LegalMoves)
def get_legal_moves(game_id: str, player: int) -> LegalMoves:
    """What `player` can build right now; empty lists if it is not their turn."""
    moves = legal_moves(find_game(game_id), player)
    return LegalMoves(
        settlements=[v.to_id() for v in moves.settlements],
        roads=[edge_to_id(e) for e in moves.roads],
        cities=[v.to_id() for v in moves.cities],
    )


@router.post("/games/{game_id}/settlements", response_model=GameState)
def put_settlement(game_id: str, body: PutSettlement) -> GameState:
    return run_move(
        game_id,
        lambda game: game.place_settlement(body.player, Cube.from_id(body.vertex)),
        not_found="VERTEX_NOT_FOUND",
    )


@router.post("/games/{game_id}/roads", response_model=GameState)
def put_road(game_id: str, body: PutRoad) -> GameState:
    return run_move(
        game_id,
        lambda game: game.place_road(body.player, parse_edge(body.edge)),
        not_found="EDGE_NOT_FOUND",
    )


@router.post("/games/{game_id}/cities", response_model=GameState)
def put_city(game_id: str, body: PutCity) -> GameState:
    return run_move(
        game_id,
        lambda game: game.upgrade_to_city(body.player, Cube.from_id(body.vertex)),
        not_found="VERTEX_NOT_FOUND",
    )


@router.post("/games/{game_id}/roll", response_model=GameState)
def roll(game_id: str, body: PlayerAction) -> GameState:
    return run_move(
        game_id,
        lambda game: game.roll_dice(body.player),
    )


@router.post("/games/{game_id}/end-turn", response_model=GameState)
def end_turn(game_id: str, body: PlayerAction) -> GameState:
    return run_move(
        game_id,
        lambda game: game.end_turn(body.player),
    )


@router.post("/games/{game_id}/trade", response_model=GameState)
def trade(game_id: str, body: Trade) -> GameState:
    return run_move(
        game_id,
        lambda game: game.trade(body.player, body.give, body.get),
    )


@router.post("/games/{game_id}/path", response_model=PathResponse)
def find_path(game_id: str, body: PathRequest) -> PathResponse:
    """A cheapest way for `player` to join `from` and `to` with roads (cheapest_path, M6).

    A question, not a move: no turn or phase check, and the game does not change."""
    game = find_game(game_id)
    try:
        found = cheapest_path(
            game.board,
            game.roads,
            game.settlements,
            body.player,
            Cube.from_id(body.start),
            Cube.from_id(body.end),
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="VERTEX_NOT_FOUND",
        )

    if found is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=["NO_PATH"],
        )

    vertices, cost = found
    return PathResponse(
        vertices=[v.to_id() for v in vertices],
        cost=cost,
    )


@router.post("/games/{game_id}/network", response_model=NetworkResponse)
def find_network(game_id: str, body: NetworkRequest) -> NetworkResponse:
    """A light tree of the whole board that joins `vertices` (minimum_network, M7).

    Every edge weighs 1, so cost is the number of edges. With unit weights the board is
    connected, so minimum_network never returns None here."""
    game = find_game(game_id)
    try:
        terminals = [Cube.from_id(v) for v in body.vertices]
        tree, cost = minimum_network(game.board, terminals)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="VERTEX_NOT_FOUND",
        )
    return NetworkResponse(
        edges=sorted(edge_to_id(e) for e in tree),
        cost=cost,
    )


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
        cities=game.cities,
    )
    points = game.victory_points()
    players = [
        {
            "id": i,
            "resources": game.inventories[i],
            "victory_points": points[i],
            "longest_road": game.longest_road_holder == i,
        }
        for i in range(game.num_players)
    ]
    return GameState(
        id=game_id,
        hexes=board["hexes"],
        vertices=board["vertices"],
        edges=board["edges"],
        players=players,
        current_player=game.current_player,
        phase=game.phase,
        dice=list(game.dice) if game.dice is not None else None,
        winner=game.winner,
    )
