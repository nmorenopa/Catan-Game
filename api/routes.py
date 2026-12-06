from fastapi import APIRouter

from api.schemas import PutSettlement

router = APIRouter(prefix="/api", tags=["games"])

@router.get("/health")
def health() -> dict[str, str]:
    return {
      "status": "ok",
      "service": "catan-api",
    }


@router.get("/games/{game_id}")
def get_game(game_id: str, algorithm: str | None = None) -> dict[str,str | None]:
    return {
      "id": game_id,
      "name": f"Catan Web Game number {game_id}",
      "algorithm": algorithm,
    }


@router.post("/games/{game_id}/settlements")
def put_settlement(game_id: str, element: PutSettlement)-> dict[str, str | PutSettlement]:
    return {
      "game_id": game_id,
      "settlement": element,
    }