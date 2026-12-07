from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)

CONTRACT_KEYS = {"id", "hexes", "vertices", "edges", "players", "current_player"}


def test_create_game_returns_201_with_contract_keys():
    response = client.post("/api/games")
    assert response.status_code == 201
    assert set(response.json()) == CONTRACT_KEYS


def test_get_game_returns_what_was_created():
    created = client.post("/api/games").json()
    response = client.get(f"/api/games/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_unknown_game_returns_404_game_not_found():
    response = client.get("/api/games/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"detail": "GAME_NOT_FOUND"}
