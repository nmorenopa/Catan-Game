from fastapi import FastAPI

app = FastAPI()

@app.get("/api/health")
def health():
    return {
      "status": "ok",
      "service": "catan-api"
    }


@app.get("/api/games/{game_id}")
def get_game(game_id: int, algorithm: str | None = None):
    return {
      "id": game_id,
      "name": f"Catan Web Game number {game_id}",
      "algorithm": algorithm
    }