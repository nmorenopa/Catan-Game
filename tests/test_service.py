"""The service of the game (api/service.py): the API without HTTP.

routes.py serves it with FastAPI and the web runs it with Pyodide through call(), so it
must answer exactly what the HTTP API answers, and it must not need FastAPI. Some tests
prepare a game by writing to games_store directly, as the other API tests do."""

import ast
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import service
from api.main import app
from api.schemas import (
    NetworkRequest,
    PathRequest,
    PlayerAction,
    PutCity,
    PutRoad,
    PutSettlement,
    Trade,
)
from api.service import ServiceError, games_store
from game.costs import empty_inventory

ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)


def setup(game_id: str) -> dict:
    """The initial phase through the service, in the snake order 0, 1, 1, 0: each player
    takes the first legal vertex and then the first legal edge. Returns the last state."""
    for player in (0, 1, 1, 0):
        vertex = service.get_legal_moves(game_id, player)["settlements"][0]
        service.put_settlement(game_id, PutSettlement(player=player, vertex=vertex))
        edge = service.get_legal_moves(game_id, player)["roads"][0]
        state = service.put_road(game_id, PutRoad(player=player, edge=edge))
    return state


def path_request(player: int, start: str, end: str) -> PathRequest:
    """The body of /path; "from" is a Python keyword, so it is built from its JSON."""
    return PathRequest.model_validate({"player": player, "from": start, "to": end})


def closed_corner(game_id: str) -> str:
    """A vertex of the coast that player 2 (id 1) closes: both of its edges become their
    roads, so nobody else can reach it."""
    stored = games_store[game_id]
    corner = next(
        v
        for v in stored.board.vertices
        if len(stored.board.neighbors(v)) == 2
        and v not in stored.settlements
        and all(frozenset({v, w}) not in stored.roads for w in stored.board.neighbors(v))
    )
    for neighbor in stored.board.neighbors(corner):
        stored.roads[frozenset({corner, neighbor})] = 1
    return corner.to_id()


def raised(operation, *arguments) -> tuple[int, object]:
    """The status and the detail of the ServiceError that the operation raises."""
    with pytest.raises(ServiceError) as caught:
        operation(*arguments)
    return caught.value.status, caught.value.detail


# --- the functions, one per endpoint ---


def test_a_short_game_through_the_service():
    created = service.create_game()
    game_id = created["id"]
    assert game_id in games_store
    assert (created["phase"], created["current_player"]) == ("setup", 0)

    state = setup(game_id)
    assert (state["phase"], state["current_player"]) == ("roll", 0)
    assert [p["victory_points"] for p in state["players"]] == [2, 2]

    state = service.roll(game_id, PlayerAction(player=0))
    assert state["phase"] == "build"
    assert all(1 <= d <= 6 for d in state["dice"])

    road = next(e for e in state["edges"] if e["owner"] == 0)
    path = service.find_path(game_id, path_request(0, road["a"], road["b"]))
    assert path == {"vertices": [road["a"], road["b"]], "cost": 0}  # along its own road

    own = [v["id"] for v in state["vertices"] if v["owner"] == 0]
    network = service.find_network(game_id, NetworkRequest(vertices=own))
    assert network["cost"] == len(network["edges"]) > 0

    state = service.end_turn(game_id, PlayerAction(player=0))
    assert (state["phase"], state["current_player"], state["dice"]) == ("roll", 1, None)
    assert service.get_game(game_id) == state


def test_an_illegal_move_raises_400_with_the_list_of_its_codes():
    state = service.create_game()
    game_id = state["id"]
    vertex = state["vertices"][0]["id"]

    assert raised(service.put_settlement, game_id, PutSettlement(player=1, vertex=vertex)) == (
        400,
        ["NOT_YOUR_TURN"],
    )
    assert service.get_game(game_id) == state  # the game did not change


def test_a_move_that_breaks_two_rules_gets_both_codes():
    game_id = service.create_game()["id"]
    setup(game_id)
    service.roll(game_id, PlayerAction(player=0))
    games_store[game_id].inventories[0] = empty_inventory()

    assert raised(service.trade, game_id, Trade(player=0, give="ore", get="ore")) == (
        400,
        ["SAME_RESOURCE", "NOT_ENOUGH_RESOURCES"],
    )


def test_no_path_raises_400_with_a_list():
    state = service.create_game()
    game_id = state["id"]
    corner = closed_corner(game_id)
    start = next(v["id"] for v in state["vertices"] if v["id"] != corner)

    assert raised(service.find_path, game_id, path_request(0, start, corner)) == (400, ["NO_PATH"])


@pytest.mark.parametrize(
    ("code", "operation"),
    [
        pytest.param(
            "GAME_NOT_FOUND",
            lambda game_id: service.get_game("does-not-exist"),
            id="get_game",
        ),
        pytest.param(
            "GAME_NOT_FOUND",
            lambda game_id: service.roll("does-not-exist", PlayerAction(player=0)),
            id="roll",
        ),
        pytest.param(
            "VERTEX_NOT_FOUND",
            lambda game_id: service.put_settlement(game_id, PutSettlement(player=0, vertex="99,0,-99")),
            id="put_settlement",
        ),
        pytest.param(
            "VERTEX_NOT_FOUND",
            lambda game_id: service.put_city(game_id, PutCity(player=0, vertex="1,2")),
            id="put_city",
        ),
        pytest.param(
            "EDGE_NOT_FOUND",
            lambda game_id: service.put_road(game_id, PutRoad(player=0, edge="garbage")),
            id="put_road",
        ),
        pytest.param(
            "VERTEX_NOT_FOUND",
            lambda game_id: service.find_path(game_id, path_request(0, "garbage", "99,0,-99")),
            id="find_path",
        ),
        pytest.param(
            "VERTEX_NOT_FOUND",
            lambda game_id: service.find_network(game_id, NetworkRequest(vertices=["99,0,-99"])),
            id="find_network",
        ),
    ],
)
def test_a_missing_game_vertex_or_edge_raises_404_with_its_code_as_text(code, operation):
    game_id = service.create_game()["id"]
    assert raised(operation, game_id) == (404, code)


# --- call(): JSON in, JSON out, as the web sends it in Pyodide ---


def http(method: str, path: str, body: object = None) -> tuple[int, object]:
    """The status and the JSON of a request to the HTTP API (the path after /api)."""
    response = client.request(method, f"/api{path}", json=body)
    return response.status_code, response.json()


def called(operation: str, **arguments: object) -> tuple[int, object]:
    """The status and the body that call() answers, with the arguments sent as JSON."""
    answer = json.loads(service.call(operation, json.dumps(arguments)))
    return answer["status"], answer["body"]


def without_id(body: object) -> object:
    """A body with no game id: two copies of a game have the same state but not the same id."""
    return {k: v for k, v in body.items() if k != "id"} if isinstance(body, dict) else body


def test_call_answers_what_the_http_api_sends():
    """Two copies of one game: each request goes to one of them through HTTP and to the
    other through call(), and both answers must be equal, but for the game id."""
    game_id = http("POST", "/games")[1]["id"]
    twin = f"{game_id}-twin"
    games_store[twin] = copy.deepcopy(games_store[game_id])  # the same dice to come, too
    statuses = []

    def same(operation: str, method: str, route: str, player=None, body=None):
        query = "" if player is None else f"?player={player}"
        status, expected = http(method, f"/games/{game_id}{route}{query}", body)
        arguments = {"game_id": twin, "player": player, "body": body}
        got = called(operation, **{k: v for k, v in arguments.items() if v is not None})
        assert (got[0], without_id(got[1])) == (status, without_id(expected)), operation
        statuses.append(status)
        return expected

    same("get_game", "GET", "")
    for player in (0, 1, 1, 0):
        vertex = same("get_legal_moves", "GET", "/legal-moves", player=player)["settlements"][0]
        same("put_settlement", "POST", "/settlements", body={"player": 1 - player, "vertex": vertex})
        same("put_settlement", "POST", "/settlements", body={"player": player, "vertex": vertex})
        edge = same("get_legal_moves", "GET", "/legal-moves", player=player)["roads"][0]
        same("put_road", "POST", "/roads", body={"player": player, "edge": "garbage"})
        same("put_road", "POST", "/roads", body={"player": player, "edge": edge})
    same("end_turn", "POST", "/end-turn", body={"player": 0})
    state = same("roll", "POST", "/roll", body={"player": 0})
    same("get_legal_moves", "GET", "/legal-moves", player=0)
    same("trade", "POST", "/trade", body={"player": 0, "give": "ore", "get": "ore"})
    same("put_city", "POST", "/cities", body={"player": 0, "vertex": "1,2"})
    own = [v["id"] for v in state["vertices"] if v["owner"] == 0]
    same("find_path", "POST", "/path", body={"player": 0, "from": own[0], "to": own[1]})
    same("find_path", "POST", "/path", body={"player": 0, "from": own[0], "to": "99,0,-99"})
    same("find_network", "POST", "/network", body={"vertices": [*own, state["vertices"][0]["id"]]})
    corner = closed_corner(game_id)
    closed_corner(twin)
    no_path = same("find_path", "POST", "/path", body={"player": 0, "from": own[0], "to": corner})
    same("end_turn", "POST", "/end-turn", body={"player": 0})
    same("roll", "POST", "/roll", body={"player": 0})
    same("roll", "POST", "/roll", body={"player": 1})
    same("get_game", "GET", "")

    assert no_path == {"detail": ["NO_PATH"]}
    assert {200, 400, 404} <= set(statuses)


def test_call_creates_a_game_and_answers_201_like_post_games():
    status, created = called("create_game")
    assert status == 201 == http("POST", "/games")[0]
    assert created == http("GET", f"/games/{created['id']}")[1]  # stored, as through HTTP


def test_call_answers_health_and_unknown_operations_like_http():
    assert called("health") == http("GET", "/health")
    assert called("does_not_exist") == http("GET", "/does-not-exist") == (404, {"detail": "Not Found"})


@pytest.mark.parametrize(
    ("operation", "route", "body"),
    [
        pytest.param("put_settlement", "/settlements", {"vertex": "0,0,0"}, id="no player"),
        pytest.param("trade", "/trade", {"player": 0, "give": "gold", "get": "ore"}, id="no resource"),
        pytest.param("find_path", "/path", {"player": 0, "start": "a", "to": "b"}, id="no from"),
        pytest.param("roll", "/roll", None, id="no body"),
    ],
)
def test_call_rejects_a_malformed_body_with_the_422_of_fastapi(operation, route, body):
    game_id = http("POST", "/games")[1]["id"]
    arguments = {"game_id": game_id} if body is None else {"game_id": game_id, "body": body}

    status, answer = called(operation, **arguments)

    assert (status, answer) == http("POST", f"/games/{game_id}{route}", body)
    assert status == 422


def test_call_rejects_a_player_that_is_not_a_number():
    game_id = http("POST", "/games")[1]["id"]
    status, answer = called("get_legal_moves", game_id=game_id, player="abc")
    assert status == 422 == http("GET", f"/games/{game_id}/legal-moves?player=abc")[0]
    assert answer["detail"][0]["loc"] == ["player"]


def test_call_answers_500_with_no_body_if_the_code_fails(monkeypatch, capsys):
    monkeypatch.setitem(games_store, "broken", object())  # not a Game: any move fails

    assert called("roll", game_id="broken", body={"player": 0}) == (500, None)
    assert "AttributeError" in capsys.readouterr().err  # the traceback, for the console
    response = TestClient(app, raise_server_exceptions=False).post(
        "/api/games/broken/roll", json={"player": 0}
    )
    assert response.status_code == 500


# --- what the service needs: what Pyodide has ---


def test_importing_the_service_loads_neither_fastapi_nor_starlette():
    """Pyodide cannot run them: in a clean process, the service must not import them."""
    code = (
        "import sys, api.service; "
        "print(sorted({m.split('.')[0] for m in sys.modules} & {'fastapi', 'starlette'}))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "[]"


def test_the_service_and_the_game_import_only_the_standard_library_and_pydantic():
    """The web runs these files in Pyodide, which only loads pydantic for them."""
    allowed = set(sys.stdlib_module_names) | {"pydantic", "api", "game"}
    files = [ROOT / "api" / name for name in ("__init__.py", "schemas.py", "service.py")]
    files += sorted((ROOT / "game").glob("*.py"))
    for path in files:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [node.module]
            else:
                continue
            for module in modules:
                assert module.split(".")[0] in allowed, f"{path.name} imports {module}"
