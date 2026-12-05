# Project rules
- Code, comments, docstrings, tests and commit messages in English.
- All player-facing text in Spanish, and only in `web/js/texts.js`.
- `game/` returns English codes (e.g. "DISTANCE_RULE"); the web translates them.
- `game/` is pure Python: it never imports FastAPI or anything from `api/`.
- All logic and math live in `game/`; `api/` only translates HTTP; `web/` only draws.
- Graph algorithms (Dijkstra, Kruskal, Prim, union-find, DFS) are implemented by hand.
  networkx is allowed only in tests.
- Every math function has a docstring naming the course concept it applies.
- No change without a test. Run with `python -m pytest`.
- Never commit to `main`: one branch per task, merged through a pull request.

# Glossary (UI in Spanish -> code in English)
| UI | Code |
| --- | --- |
| Hexágono / terreno | `hex`, `tile` |
| Intersección (vértice) | `vertex` |
| Borde (arista) | `edge` |
| Camino | `road` |
| Poblado | `settlement` |
| Ciudad | `city` |
| Ladrón | `robber` |
| Ladrillo, madera, lana, trigo, mineral | `brick`, `lumber`, `wool`, `grain`, `ore` |
| Desierto | `desert` |
| Puerto | `harbor` |
| Puntos de victoria | `victory_points` |
| Camino más largo | `longest_road` |
| Partida / turno / jugador | `game` / `turn` / `player` |
