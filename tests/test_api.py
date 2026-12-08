from collections import Counter

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)

CONTRACT_KEYS = {"id", "hexes", "vertices", "edges", "players", "current_player"}


def new_game() -> dict:
    return client.post("/api/games").json()


def settlements_url(game: dict) -> str:
    return f"/api/games/{game['id']}/settlements"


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
    assert body["players"] == [{"id": 0}, {"id": 1}]
    assert body["current_player"] == 0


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


def test_valid_settlement_sets_owner_and_advances_turn():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]

    response = client.post(settlements_url(game), json={"player": 0, "vertex": vertex_id})

    assert response.status_code == 200
    body = response.json()
    owners = {v["id"]: v["owner"] for v in body["vertices"]}
    assert owners[vertex_id] == 0
    assert body["current_player"] == 1


def test_occupied_vertex_returns_vertex_occupied():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]
    client.post(settlements_url(game), json={"player": 0, "vertex": vertex_id})

    response = client.post(settlements_url(game), json={"player": 1, "vertex": vertex_id})

    assert response.status_code == 400
    assert response.json()["detail"] == ["VERTEX_OCCUPIED"]


def test_neighbor_of_occupied_vertex_returns_distance_rule():
    game = new_game()
    vertex_id = game["vertices"][0]["id"]
    neighbor_id = neighbors_of(game, vertex_id)[0]
    client.post(settlements_url(game), json={"player": 0, "vertex": vertex_id})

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


def test_fifth_settlement_returns_initial_phase_over():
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
        response = client.post(settlements_url(game), json={"player": player, "vertex": vertex_id})
        assert response.status_code == 200
    assert response.json()["current_player"] is None

    response = client.post(settlements_url(game), json={"player": 0, "vertex": chosen[4]})

    assert response.status_code == 400
    assert response.json()["detail"] == ["INITIAL_PHASE_OVER"]
