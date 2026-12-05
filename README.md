# Catan - Web Game 🎮🎲♟️

Versión web del juego de mesa **Catan**, hecha para Matemáticas Discretas I (2026-2).
El tablero se modela como un grafo, y las reglas se apoyan en los temas del curso.
El código está en inglés; la interfaz del juego, en español.

## Conceptos del curso aplicados
- **Teoría de grafos (eje principal):** el tablero es un grafo de 54 vértices y 72 aristas. Usamos Dijkstra, Kruskal y Prim.
- **Relaciones de equivalencia:** construcción de los vértices, redes de caminos (union-find) y sumas de los dados.
- **Lógica proposicional:** cada regla es una fórmula; si una jugada falla, se explica con De Morgan.

## Estructura
| Carpeta | Contenido |
| --- | --- |
| `game/` | Lógica del juego y matemática. Python puro, no importa FastAPI. |
| `api/` | API con FastAPI que conecta `game/` con la web. |
| `web/` | Interfaz con HTML, CSS y JavaScript, sin frameworks. Todo el texto en español vive en `web/js/texts.js`. |
| `tests/` | Pruebas con pytest. |

---

## 1. Preparar el proyecto (solo la primera vez)

Todo se hace en **Git Bash**. Necesitan Git, Python 3.10 o superior y acceso de colaborador al repositorio.

**1.1 Decirle a Git quién eres** (una sola vez por computador):
```bash
git config --global user.name "Tu Nombre"
git config --global user.email "tu_correo@unal.edu.co"
```

**1.2 Descargar el repositorio:**
```bash
cd ~/Desktop
git clone https://github.com/nmorenopa/Catan-Game.git
cd Catan-Game
```

**1.3 Crear y activar el entorno virtual, e instalar las librerías:**
```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
```
Si `python` no funciona, prueben con `py`. Cuando el entorno está activo, la terminal muestra `(.venv)` al inicio de la línea.

## 2. Ejecutar la app

Cada vez que abran una terminal nueva, primero activen el entorno:
```bash
cd ~/Desktop/Catan-Game
source .venv/Scripts/activate
uvicorn api.main:app --reload
```
- Juego: http://127.0.0.1:8000
- Documentación interactiva de la API: http://127.0.0.1:8000/docs
- Para detener el servidor: `Ctrl + C`

**Correr las pruebas:**
```bash
python -m pytest
```

---

## 3. Cómo trabajamos con Git: ramas y pull requests

**Regla principal: nadie trabaja ni hace push directo a `main`.** Cada tarea se hace en su propia rama y entra a `main` solo con un pull request (PR) que otro integrante revisa.

### Paso 1 — Actualizar `main` antes de empezar
```bash
git checkout main
git pull origin main
```

### Paso 2 — Crear una rama para la tarea
Nombre de la rama: `tu-nombre/tarea-corta`, en minúsculas y con guiones.
```bash
git checkout -b marlon/board-graph
```
Esto crea la rama y te cambia a ella. Para saber en qué rama estás: `git branch` (la actual tiene un `*`).

### Paso 3 — Trabajar y revisar los cambios
Programa normalmente. Para ver qué archivos cambiaste:
```bash
git status
git diff
```

### Paso 4 — Hacer commit
Primero agrega los archivos y luego guarda el commit con un mensaje corto **en inglés** que diga qué hace el cambio:
```bash
git add game/board.py tests/test_board.py
git commit -m "Build board vertices as equivalence classes"
```
Pueden hacer varios commits pequeños en la misma rama. Antes de cada commit, corran `python -m pytest`.

### Paso 5 — Subir la rama a GitHub
La primera vez que subes una rama:
```bash
git push -u origin marlon/board-graph
```
Las siguientes veces, en esa misma rama, basta con `git push`.

### Paso 6 — Abrir el pull request
1. Entra a https://github.com/nmorenopa/Catan-Game. Aparece un aviso amarillo con el botón **Compare & pull request**; dale clic.
2. Revisa que diga **base: `main`** ← **compare: `tu-rama`**.
3. Escribe un título claro y, en la descripción, qué hiciste y cómo probarlo.
4. En **Reviewers**, elige a un compañero.
5. Clic en **Create pull request**.

### Paso 7 — Revisar y unir (lo hace otro integrante)
1. En la pestaña **Files changed**, lee el código y deja comentarios si algo no se entiende.
2. Descarga la rama y pruébala en tu computador:
   ```bash
   git fetch origin
   git checkout marlon/board-graph
   python -m pytest
   ```
3. Si todo está bien: **Review changes → Approve**, y luego **Merge pull request**.

### Paso 8 — Después del merge
Vuelve a `main`, actualízala y borra la rama vieja. Para la siguiente tarea, crea una rama nueva (Paso 2).
```bash
git checkout main
git pull origin main
git branch -d marlon/board-graph
```

### Traer a tu rama lo último de `main`
Si un compañero ya unió algo que necesitas:
```bash
git checkout main
git pull origin main
git checkout marlon/board-graph
git merge main
```

### Si aparece un conflicto
Git marca el archivo con `<<<<<<<`, `=======` y `>>>>>>>`. Abre el archivo, deja la versión correcta, borra esas marcas y luego:
```bash
git add archivo-con-conflicto
git commit
```
Si no sabes cuál versión dejar, pregúntale al compañero que escribió la otra parte.

### Errores comunes
| Mensaje o situación | Solución |
| --- | --- |
| `uvicorn: command not found` | No activaste el entorno: `source .venv/Scripts/activate` |
| `rejected ... fetch first` al hacer push | Tu rama está atrasada: `git pull` y vuelve a hacer push |
| Hiciste cambios estando en `main` | Antes de hacer commit, crea la rama: `git checkout -b tu-nombre/tarea`; los cambios se van contigo |
| `Your local changes would be overwritten` | Guarda tus cambios con un commit (o `git stash`) antes de cambiar de rama |
| GitHub pide usuario y contraseña | Inicia sesión en la ventana del navegador que abre Git; la contraseña normal ya no funciona en la terminal |

---

## Equipo
- Moreno Parra Nicolás
- Rincón Rodríguez Brayan Santiago
- Romero Torres Marlon Camilo
