from typing import Literal

from pydantic import BaseModel

ResourceName = Literal["brick", "lumber", "wool", "grain", "ore"]  # R, without the desert


class Hexagon(BaseModel):
    id: str
    resource: Literal["brick", "lumber", "wool", "grain", "ore", "desert"]
    number: int | None
    x: float
    y: float


class Resources(BaseModel):
    brick: int
    lumber: int
    wool: int
    grain: int
    ore: int


class Player(BaseModel):
    id: int
    resources: Resources
    victory_points: int
    longest_road: bool  # True = holds the longest road bonus


class Vertex(BaseModel):
    id: str
    x: float
    y: float
    owner: int | None
    building: Literal["settlement", "city"] | None


class Edge(BaseModel):
    id: str
    a: str
    b: str
    owner: int | None


class GameState(BaseModel):
    id: str
    hexes: list[Hexagon]
    vertices: list[Vertex]
    edges: list[Edge]
    players: list[Player]
    current_player: int | None  # None only once the game is finished
    phase: Literal["setup", "roll", "build", "finished"]
    dice: list[int] | None  # [d1, d2] after rolling, None before
    winner: int | None


class LegalMoves(BaseModel):  # body of GET /legal-moves
    settlements: list[str]  # vertex ids
    roads: list[str]  # edge ids "a|b"
    cities: list[str]  # vertex ids


class PlayerAction(BaseModel):  # body of /roll and /end-turn
    player: int


class PutCity(BaseModel):
    player: int
    vertex: str


class PutSettlement(BaseModel):
    player: int
    vertex: str


class PutRoad(BaseModel):
    player: int
    edge: str  # "a|b": the ids of its two vertices


class Trade(BaseModel):  # body of /trade: TRADE_RATE cards of `give` for 1 of `get`
    player: int
    give: ResourceName
    get: ResourceName
