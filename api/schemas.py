from typing import Literal

from pydantic import BaseModel


class Hexagon(BaseModel):
    id: str
    resource: Literal["brick", "lumber", "wool", "grain", "ore", "desert"]
    number: int | None
    x: float
    y: float


class Player(BaseModel):
    id: int


class Vertex(BaseModel):
    id: str
    x: float
    y: float
    owner: int | None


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


class PutSettlement(BaseModel):
    player: int
    vertex: str


class PutRoad(BaseModel):
    player: int
    edge: str  # "a|b": the ids of its two vertices
