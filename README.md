# Catan Web 🎮🎲♟️

Versión web del juego de mesa **Catan** para dos jugadores en el mismo computador, hecha para Matemáticas Discretas I (2026-2) en la UNAL.
El tablero se modela como un grafo (54 vértices y 72 aristas) y las reglas se apoyan en los temas del curso: Dijkstra, Kruskal, Prim, union-find, relaciones de equivalencia y lógica proposicional.
El código está en inglés; todo lo que ve el jugador, en español.

**Integrantes:** Moreno Parra Nicolás · Rincón Rodríguez Brayan Santiago · Romero Torres Marlon Camilo

---

## Jugar en línea

👉 **https://nmorenopa.github.io/Catan-Game/**

- No hay que instalar nada. La **primera carga tarda unos segundos**: el navegador descarga Python (unos 8 MB) para correr el juego. Las siguientes visitas son más rápidas.
- El enlace funciona cuando el código llegue a `main` y GitHub Pages esté activado (ver [Publicar](#publicar-en-github-pages)). Mientras tanto, jueguen en local.

---

## Correr en local

### Requisitos
- **Python 3.11 o superior** (probado con 3.14). Para saber cuál tienen: `python --version` (en Windows también `py --version`).
- **Git**.

### 1. Descargar el proyecto
Igual en todos los sistemas:
```bash
git clone https://github.com/nmorenopa/Catan-Game.git
cd Catan-Game
```

### 2. Crear y activar el entorno virtual
Elijan la terminal que usan:

**Windows, PowerShell**
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```
Si aparece un error que dice que *la ejecución de scripts está deshabilitada*, ejecuten esto y vuelvan a activar (solo cambia esa ventana):
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

**Windows, Git Bash**
```bash
py -m venv .venv
source .venv/Scripts/activate
```

**Mac y Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

En Windows, si `py` no existe, usen `python`. Con el entorno activo, la terminal muestra `(.venv)` al inicio de la línea, y desde ahí `python` es el del entorno en todos los sistemas.

### 3. Instalar las librerías
```bash
python -m pip install -r requirements.txt
```

### 4. Abrir el juego
```bash
python -m uvicorn api.main:app --reload
```
- **Juego:** http://127.0.0.1:8000
- **Documentación interactiva de la API:** http://127.0.0.1:8000/docs
- **Detener el servidor:** `Ctrl + C`

Usen `python -m uvicorn` y no solo `uvicorn`: en Windows el comando `uvicorn` a veces no está en el PATH.

**Cada vez que abran una terminal nueva**, entren a la carpeta y activen el entorno (paso 2, solo la línea de activación) antes de correr el juego.

---

## Pruebas
Con el entorno activo:
```bash
python -m pytest
```

---

## Probar el modo GitHub Pages en local (sin FastAPI)

Así se ve el juego publicado: el navegador corre el Python del juego con [Pyodide](https://pyodide.org), sin servidor de la API. Necesita internet para descargar Pyodide.
```bash
python scripts/build_pages.py
cd _site
python -m http.server 8080
```
Abran **http://127.0.0.1:8080/?backend=pyodide**. Sin `?backend=pyodide`, en una dirección local la página busca el servidor de FastAPI; en `*.github.io` usa Pyodide sola.

No sirve abrir `index.html` con doble clic: desde `file://` el navegador bloquea la carga de los archivos de Python.

`build_pages.py` arma la carpeta `_site/` (no se sube a Git). Vuelvan a correrlo después de cambiar el código.

---

## Publicar en GitHub Pages
- El workflow `.github/workflows/pages.yml` publica el sitio **cada vez que algo llega a `main`**: primero corre las pruebas y, si fallan, no publica. También se puede lanzar a mano en **Actions → Pages → Run workflow**.
- **Una sola vez, el dueño del repositorio** activa **Settings → Pages → Build and deployment → Source: GitHub Actions**. Si el workflow corrió antes de activarlo, vuelvan a lanzarlo.
- Con el plan gratis de GitHub, **el repositorio debe ser público** para tener Pages.

---

## Estructura del proyecto
| Carpeta | Contenido |
| --- | --- |
| `game/` | Reglas y matemática del juego. Python puro: no importa FastAPI. |
| `api/` | La API con FastAPI (`main.py`, `routes.py`). La lógica de cada endpoint está en `service.py`, sin FastAPI, para que el mismo código corra también en el navegador con Pyodide, que no puede ejecutar FastAPI. |
| `web/` | Interfaz en HTML, CSS y JavaScript, sin frameworks. Todos los textos en español viven en `web/js/texts.js`. |
| `tests/` | Pruebas con pytest. |
| `scripts/` | `build_pages.py`: arma el sitio estático de GitHub Pages en `_site/`. |

---

## Flujo de trabajo del equipo

### Las ramas
- **`main`**: protegida. Solo recibe `dev` el día de la entrega, y eso publica el sitio.
- **`dev`**: la rama de integración, donde se juntan los cambios de todos.
- **Una rama personal por persona**: `nicolas`, `santi` y `marlon`. Cada uno trabaja solo en la suya.

### La primera vez en un computador
```bash
git config --global user.name "Tu Nombre"
git config --global user.email "tu_correo@unal.edu.co"
```

### Cada tarea
1. **Actualizar tu rama desde `dev`** antes de empezar:
   ```bash
   git switch tu-rama
   git pull
   git fetch origin
   git merge origin/dev
   ```
2. **Trabajar y probar.** Antes de cada commit: `python -m pytest`.
3. **Commit y push**, con un mensaje corto **en inglés**:
   ```bash
   git add archivo1 archivo2
   git commit -m "Add the trade with the bank"
   git push
   ```
4. **Pull request de tu rama hacia `dev`**, **nunca hacia `main`**: en GitHub, **Compare & pull request**, y revisen que diga **base: `dev`** ← **compare: `tu-rama`**.
5. **Revisión cruzada:** otro integrante lee el PR, lo prueba en su computador y, si está bien, lo aprueba y hace el merge.
6. **El día de la entrega:** un PR de `dev` hacia `main`.

### Si aparece un conflicto
Git marca el archivo con `<<<<<<<`, `=======` y `>>>>>>>`. Dejen la versión correcta, borren esas marcas y luego:
```bash
git add archivo-con-conflicto
git commit
```
Si no saben cuál versión dejar, pregúntenle a quien escribió la otra parte.

---

## Problemas comunes
| Situación | Solución |
| --- | --- |
| `uvicorn: command not found` o `uvicorn no se reconoce` | Usen `python -m uvicorn api.main:app --reload` con el entorno activo. |
| PowerShell: *la ejecución de scripts está deshabilitada* | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` y vuelvan a activar el entorno. |
| `No module named ...` | El entorno no está activo, o falta `python -m pip install -r requirements.txt`. |
| El puerto 8000 u 8080 está ocupado | Cierren el otro servidor, o usen otro puerto: `--port 8001` en uvicorn, `python -m http.server 8081`. |
| En `_site`, *Nueva partida* dice *Algo salió mal* | Falta `?backend=pyodide` al final de la dirección. |
| La página en línea no carga y dice que revisen la conexión | Pyodide se descarga de internet: revisen la conexión y pulsen **Reintentar**. |
| `rejected ... fetch first` al hacer push | Su rama está atrasada: `git pull` y vuelvan a hacer push. |
