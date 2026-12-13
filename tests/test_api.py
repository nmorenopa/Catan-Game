from collections import Counter

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)

CONTRACT_KEYS = {
    "id", "hexes", "vertices", "edges", "players", "current_player", "phase", "dice", "winner",
}
NO_RESOURCES = {"brick": 0, "lumber": 0, "wool": 0, "grain": 0, "ore": 0}


def new_game() -> dict:
    return client.post("/api/games").json()


def settlements_url(game: dict) -> str:
    return f"/api/games/{game['id']}/settlements"


def roads_url(game: dict) -> str:
    return f"/api/games/{game['id']}/roads"


def edge_touching(game: dict, vertex_id: str) -> str:
    """The id of an edge of the game JSON that touches vertex_id."""
    return next(e["id"] for e in game["edges"] if vertex_id in (e["a"], e["b"]))


def settle_with_road(game: dict, player: int, vertex_id: str) -> dict:
    """Place a setup settlement and its road; return the last response body."""
    response = client.post(settlements_url(game), json={"player": player, "vertex": vertex_id})
    assert response.status_code == 200
    road = {"player": player, "edge": edge_touching(game, vertex_id)}
    response = client.post(roads_url(game), json=road)
    assert response.status_code == 200
    return response.json()


def neighbors_of(game: dict, vertex_id: str) -> list[str]:
    """Vertices joined to vertex_id by an edge of the game JSON."""
    result = []
    for edge in game["edges"]:
        if edge["a"] == vertex_id:
            result.append(edge["b"])
        elif edge["b"] == vertex_id:
            result.append(edge["a"])
    return result


def test_create_game_returns_201_with_contract_keys():
    response = client.post("/api/games")
    assert response.status_code == 201
    body = response.json()
    assert set(body) == CONTRACT_KEYS
    assert len(body["hexes"]) == 19
    assert len(body["vertices"]) == 54
    assert len(body["edges"]) == 72
    assert body["players"] == [
        {"id": i, "resources": NO_RESOURCES, "victory_points": 0, "longest_road": False}
        for i in (0, 1)
    ]
    assert body["current_player"] == 0
    assert body["phase"] == "setup"
    assert body["dice"] is None
    assert body["winner"] is None
    assert all(v["building"] is None for v in body["vertices"])


def test_new_game_sends_the_dealt_resources_and_numbers():
    hexes = new_game()["hexes"]
    assert Counter(h["resource"] for h in hexes) == {
        "lumber": 4, "wool": 4, "grain": 4, "brick": 3, "ore": 3, "desert": 1,
    }
    assert all((h["number"] is None) == (h["resource"] == "desert") for h in hexes)


def test_get_game_returns_what_was_created():
    created = new_game()
    response = client.get(f"/api/games/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_unknown_game_returns_404_game_not_found():
    response = client.get("/api/games/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"detail": "GAME_NOT_FOUND"}


def test_unknown_game_on_post_returns_404_game_not_found():
    response = client.post(
        "/api/games/does-not-exist/settlements", json={"player": 0, "vertex": "0,0,0"}
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "GAME_NOT_FOUND"}


def test_valid_settlement_sets_owner_and_waits_for_the_road():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]

    response = client.post(settlements_url(game), json={"player": 0, "vertex": vertex_id})

    assert response.status_code == 200
    body = response.json()
    owners = {v["id"]: v["owner"] for v in body["vertices"]}
    assert owners[vertex_id] == 0
    buildings = {v["id"]: v["building"] for v in body["vertices"]}
    assert buildings[vertex_id] == "settlement"
    assert body["current_player"] == 0
    assert body["players"][0]["victory_points"] == 1


def test_occupied_vertex_returns_vertex_occupied():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]
    settle_with_road(game, 0, vertex_id)

    response = client.post(settlements_url(game), json={"player": 1, "vertex": vertex_id})

    assert response.status_code == 400
    assert response.json()["detail"] == ["VERTEX_OCCUPIED"]


def test_neighbor_of_occupied_vertex_returns_distance_rule():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]
    neighbor_id = neighbors_of(game, vertex_id)[0]
    settle_with_road(game, 0, vertex_id)

    response = client.post(settlements_url(game), json={"player": 1, "vertex": neighbor_id})

    assert response.status_code == 400
    assert response.json()["detail"] == ["DISTANCE_RULE"]


def test_wrong_player_returns_not_your_turn_and_keeps_state():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]

    response = client.post(settlements_url(game), json={"player": 1, "vertex": vertex_id})

    assert response.status_code == 400
    assert response.json()["detail"] == ["NOT_YOUR_TURN"]
    assert client.get(f"/api/games/{game['id']}").json() == game


def test_nonexistent_vertex_returns_404_vertex_not_found():
    game = new_game()
    response = client.post(settlements_url(game), json={"player": 0, "vertex": "99,0,-99"})
    assert response.status_code == 404
    assert response.json() == {"detail": "VERTEX_NOT_FOUND"}


def test_malformed_vertex_id_returns_404_vertex_not_found():
    game = new_game()
    for bad_id in ("garbage", "1,2", "1,2,4"):
        response = client.post(settlements_url(game), json={"player": 0, "vertex": bad_id})
        assert response.status_code == 404
        assert response.json() == {"detail": "VERTEX_NOT_FOUND"}


def test_fifth_settlement_returns_wrong_phase():
    game = new_game()
    chosen: list[str] = []
    for vertex in game["vertices"]:
        vertex_id = vertex["id"]
        if all(n not in chosen for n in neighbors_of(game, vertex_id)):
            chosen.append(vertex_id)
        if len(chosen) == 5:
            break

    # Snake order with 2 players: 0, 1, 1, 0.
    for player, vertex_id in zip([0, 1, 1, 0], chosen):
        body = settle_with_road(game, player, vertex_id)
    assert body["current_player"] == 0

    response = client.post(settlements_url(game), json={"player": 0, "vertex": chosen[4]})

    assert response.status_code == 400
    assert response.json()["detail"] == ["WRONG_PHASE"]


def test_road_sets_edge_owner_and_advances_turn():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]
    edge_id = edge_touching(game, vertex_id)

    body = settle_with_road(game, 0, vertex_id)

    owners = {e["id"]: e["owner"] for e in body["edges"]}
    assert owners[edge_id] == 0
    assert sum(owner is not None for owner in owners.values()) == 1
    assert body["current_player"] == 1


def test_road_before_settlement_returns_wrong_phase():
    game = new_game()
    edge_id = game["edges"][0]["id"]

    response = client.post(roads_url(game), json={"player": 0, "edge": edge_id})

    assert response.status_code == 400
    assert response.json()["detail"] == ["WRONG_PHASE"]


def test_road_away_from_the_settlement_returns_not_connected():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]
    client.post(settlements_url(game), json={"player": 0, "vertex": vertex_id})
    far_edge = next(e["id"] for e in game["edges"] if vertex_id not in (e["a"], e["b"]))

    response = client.post(roads_url(game), json={"player": 0, "edge": far_edge})

    assert response.status_code == 400
    assert response.json()["detail"] == ["NOT_CONNECTED"]


def test_unknown_edge_returns_404_edge_not_found():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]
    client.post(settlements_url(game), json={"player": 0, "vertex": vertex_id})
    not_a_neighbor = next(
        v["id"]
        for v in game["vertices"]
        if v["id"] != vertex_id and v["id"] not in neighbors_of(game, vertex_id)
    )

    for bad_id in ("garbage", "1,2,3", f"{vertex_id}|99,0,-99", f"{vertex_id}|{not_a_neighbor}"):
        response = client.post(roads_url(game), json={"player": 0, "edge": bad_id})
        assert response.status_code == 404
        assert response.json() == {"detail": "EDGE_NOT_FOUND"}


def test_road_on_unknown_game_returns_404_game_not_found():
    response = client.post(
        "/api/games/does-not-exist/roads", json={"player": 0, "edge": "0,0,0|1,1,1"}
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "GAME_NOT_FOUND"}
