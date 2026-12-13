"""The service of the game: what the API does, without HTTP.

Two doors lead here. routes.py serves these functions with FastAPI (the local mode, with
uvicorn), and the web runs them in the browser with Pyodide through call() (the online
mode, on GitHub Pages). FastAPI cannot run in Pyodide: it runs the endpoints in threads,
and Pyodide has none. So this module imports neither FastAPI nor Starlette: only the
standard library, game/ and the pydantic models of api/schemas.py.

There is one function per endpoint. It takes what the endpoint takes (the path, the query
and the body, as the models of schemas.py) and returns the payload of the answer, a dict
ready for JSON, or raises ServiceError. Error format: every 404 (GAME_NOT_FOUND,
VERTEX_NOT_FOUND, EDGE_NOT_FOUND) has a plain string as detail; every 400 has a LIST of
codes: the codes of an illegal move (IllegalMove), or ["NO_PATH"] from find_path.
"""

import json
import traceback
from collections.abc import Callable
from http import HTTPStatus
from typing import Any, get_type_hints
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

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

Payload = dict[str, Any]  # the JSON of an answer, as Python values

# In-memory store: game id -> Game.
games_store: dict[str, Game] = {}


class ServiceError(Exception):
    """An answer that is an error: its HTTP status and its detail.

    detail is a list of codes for a 400 and one code, as text, for a 404."""

    def __init__(self, status: int, detail: str | list[str]) -> None:
        self.status = int(status)
        self.detail = detail
        super().__init__(f"{self.status}: {detail}")


def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "catan-api",
    }


def get_game(game_id: str) -> Payload:
    """The state of a stored game."""
    return to_game_state(game_id, find_game(game_id))


def create_game() -> Payload:
    """A new game, kept under a new id; its state."""
    game_id = uuid4().hex[:8]
    game = Game()
    games_store[game_id] = game

    return to_game_state(game_id, game)


def get_legal_moves(game_id: str, player: int) -> Payload:
    """What `player` can build right now; empty lists if it is not their turn."""
    moves = legal_moves(find_game(game_id), player)
    return LegalMoves(
        settlements=[v.to_id() for v in moves.settlements],
        roads=[edge_to_id(e) for e in moves.roads],
        cities=[v.to_id() for v in moves.cities],
    ).model_dump(mode="json")


def put_settlement(game_id: str, body: PutSettlement) -> Payload:
    return run_move(
        game_id,
        lambda game: game.place_settlement(body.player, Cube.from_id(body.vertex)),
        not_found="VERTEX_NOT_FOUND",
    )


def put_road(game_id: str, body: PutRoad) -> Payload:
    return run_move(
        game_id,
        lambda game: game.place_road(body.player, parse_edge(body.edge)),
        not_found="EDGE_NOT_FOUND",
    )


def put_city(game_id: str, body: PutCity) -> Payload:
    return run_move(
        game_id,
        lambda game: game.upgrade_to_city(body.player, Cube.from_id(body.vertex)),
        not_found="VERTEX_NOT_FOUND",
    )


def roll(game_id: str, body: PlayerAction) -> Payload:
    return run_move(
        game_id,
        lambda game: game.roll_dice(body.player),
    )


def end_turn(game_id: str, body: PlayerAction) -> Payload:
    return run_move(
        game_id,
        lambda game: game.end_turn(body.player),
    )


def trade(game_id: str, body: Trade) -> Payload:
    return run_move(
        game_id,
        lambda game: game.trade(body.player, body.give, body.get),
    )


def find_path(game_id: str, body: PathRequest) -> Payload:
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
        raise ServiceError(HTTPStatus.NOT_FOUND, "VERTEX_NOT_FOUND")

    if found is None:
        raise ServiceError(HTTPStatus.BAD_REQUEST, ["NO_PATH"])

    vertices, cost = found
    return PathResponse(
        vertices=[v.to_id() for v in vertices],
        cost=cost,
    ).model_dump(mode="json")


def find_network(game_id: str, body: NetworkRequest) -> Payload:
    """A light tree of the whole board that joins `vertices` (minimum_network, M7).

    Every edge weighs 1, so cost is the number of edges. With unit weights the board is
    connected, so minimum_network never returns None here."""
    game = find_game(game_id)
    try:
        terminals = [Cube.from_id(v) for v in body.vertices]
        tree, cost = minimum_network(game.board, terminals)
    except ValueError:
        raise ServiceError(HTTPStatus.NOT_FOUND, "VERTEX_NOT_FOUND")
    return NetworkResponse(
        edges=sorted(edge_to_id(e) for e in tree),
        cost=cost,
    ).model_dump(mode="json")


def run_move(game_id: str, move: Callable[[Game], None], not_found: str | None = None) -> Payload:
    """Apply a move to a stored game and return its new state.

    IllegalMove -> 400 with the list of codes; ValueError -> 404 with `not_found`
    (a malformed id, or a vertex or edge that is not on the board)."""
    game = find_game(game_id)
    try:
        move(game)
    except ValueError:
        if not_found is None:
            raise
        raise ServiceError(HTTPStatus.NOT_FOUND, not_found)
    except IllegalMove as error:
        raise ServiceError(HTTPStatus.BAD_REQUEST, error.codes)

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
        raise ServiceError(HTTPStatus.NOT_FOUND, "GAME_NOT_FOUND")
    return game


def to_game_state(game_id: str, game: Game) -> Payload:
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
    ).model_dump(mode="json")


# --- The door of the web in Pyodide: JSON in, JSON out ---

# The operations of call(), by name: one per endpoint.
OPERATIONS: dict[str, Callable[..., Payload]] = {
    operation.__name__: operation
    for operation in (
        health,
        get_game,
        create_game,
        get_legal_moves,
        put_settlement,
        put_road,
        put_city,
        roll,
        end_turn,
        trade,
        find_path,
        find_network,
    )
}
CREATES = {"create_game"}  # answers 201, as POST /games; every other one answers 200


def argument_validators(operation: Callable[..., Payload]) -> dict[str, TypeAdapter[Any]]:
    """One validator per argument of `operation`, from its annotations: the models of
    schemas.py for a body, a plain type (str, int) for the path and the query. FastAPI
    reads the same signature to validate an HTTP request."""
    hints = get_type_hints(operation)
    hints.pop("return", None)
    return {name: TypeAdapter(hint) for name, hint in hints.items()}


VALIDATORS = {name: argument_validators(operation) for name, operation in OPERATIONS.items()}


def call(operation: str, arguments: str) -> str:
    """Run an operation from JSON and answer in JSON (the web, in Pyodide).

    `arguments` is a JSON object with the arguments of the operation by name: "game_id",
    "player" (get_legal_moves) and "body", the values of the path, the query and the
    body of the HTTP request. The answer is the JSON object {"status": s, "body": b},
    what the HTTP API sends for the same request:
      - 200 and the payload (201 for create_game);
      - the status of a ServiceError and {"detail": its detail};
      - 422 and {"detail": [errors]} if an argument is missing or does not validate,
        as FastAPI answers (each error starts its "loc" with the name of the argument);
      - 404 and {"detail": "Not Found"} for an unknown operation, as an unknown route;
      - 500 and no body if the code itself fails; the traceback goes to stderr, which
        Pyodide shows in the console of the browser.
    Only text crosses between Python and JavaScript, so no object stays shared."""
    if operation not in OPERATIONS:
        return answer(HTTPStatus.NOT_FOUND, {"detail": "Not Found"})
    try:
        values, errors = validated_arguments(operation, json.loads(arguments))
        if errors:
            return answer(HTTPStatus.UNPROCESSABLE_ENTITY, {"detail": errors})
        payload = OPERATIONS[operation](**values)
    except ServiceError as error:
        return answer(error.status, {"detail": error.detail})
    except Exception:
        traceback.print_exc()
        return answer(HTTPStatus.INTERNAL_SERVER_ERROR, None)
    return answer(HTTPStatus.CREATED if operation in CREATES else HTTPStatus.OK, payload)


def validated_arguments(
    operation: str, values: dict[str, Any]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The arguments of `operation` taken from `values` and validated, and the errors
    found, in the format FastAPI uses for a request that does not validate."""
    arguments: dict[str, Any] = {}
    errors: list[dict[str, Any]] = []
    for name, validator in VALIDATORS[operation].items():
        if name not in values:
            errors.append({"type": "missing", "loc": [name], "msg": "Field required", "input": None})
            continue
        try:
            arguments[name] = validator.validate_python(values[name])
        except ValidationError as error:
            for found in json.loads(error.json(include_url=False)):
                errors.append({**found, "loc": [name, *found["loc"]]})
    return arguments, errors


def answer(status: int, body: Any) -> str:
    """The JSON answer of call(): {"status": status, "body": body}."""
    return json.dumps({"status": int(status), "body": body})
