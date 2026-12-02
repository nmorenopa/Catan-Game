# Catan - Web Game 🎮🎲♟️

Versión web del juego de mesa **Catan**, hecha para Matemáticas Discretas I (2026-2).
El tablero se modela como un grafo, y las reglas se apoyan en los temas del curso.

## Conceptos del curso aplicados
- **Teoría de grafos (eje principal):** el tablero es un grafo de 54 vértices y 72 aristas. Usamos Dijkstra, Kruskal y Prim.
- **Relaciones de equivalencia:** construcción de los vértices, redes de caminos (union-find) y sumas de los dados.
- **Lógica proposicional:** cada regla es una fórmula; si una jugada falla, se explica con De Morgan.

## Estructura
| Carpeta | Contenido |
| --- | --- |
| `game/` | Lógica del juego y matemática. Python puro, no importa FastAPI. |
| `api/` | API con FastAPI que conecta `game/` con la web. |
| `web/` | Interfaz con HTML, CSS y JavaScript, sin frameworks. |
| `tests/` | Pruebas con pytest. |

## Cómo correrlo (Windows, PowerShell)
```powershell
git clone https://github.com/nmorenopa/Catan-Game.git
cd Catan-Game
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn api.main:app --reload
```
Abrir http://127.0.0.1:8000

## Pruebas
```powershell
python -m pytest
```

## Forma de trabajo
1. Antes de empezar: `git pull` en `main`.
2. Trabajar en una rama propia: `git checkout -b nombre/tarea`.
3. Correr `python -m pytest` antes de cada commit.
4. Subir la rama y abrir un pull request; otro integrante lo revisa.

## Equipo
- Moreno Parra Nicolás
- Rincón Rodríguez Brayan Santiago
- Romero Torres Marlon Camilo