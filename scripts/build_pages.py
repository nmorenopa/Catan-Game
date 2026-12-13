"""Builds the static site for GitHub Pages in _site/: the web, plus the Python it runs.

On GitHub Pages there is no server, so the page runs the game in the browser with Pyodide
(web/js/pyodide.js). This script puts together what that page needs:

    _site/                    everything in web/
    _site/py/                 game/*.py and the part of api/ that does not need FastAPI:
                              __init__.py, schemas.py and service.py. Never routes.py or
                              main.py, which import FastAPI.
    _site/py/manifest.json    {"files": [...]}: those files, as paths relative to py/.
                              pyodide.js reads it to write them in the file system of Pyodide.

Usage, from the root of the repository:
    python scripts/build_pages.py
Then, to try it: cd _site && python -m http.server 8080, and open
http://127.0.0.1:8080/?backend=pyodide
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
# The part of api/ that runs without FastAPI: api/service.py imports only these and game/.
API_FILES = ("api/__init__.py", "api/schemas.py", "api/service.py")


def python_files(root: Path = ROOT) -> list[str]:
    """The Python files the browser needs, as paths relative to `root`, with "/" and sorted."""
    game = [f"game/{path.name}" for path in (root / "game").glob("*.py")]
    return sorted(game + list(API_FILES))


def build(root: Path = ROOT, out: Path = SITE) -> list[str]:
    """Builds the site in `out` from the repository at `root`. Returns the files of py/.

    Whatever was in `out` goes away, but the folder itself stays, so that a server started
    inside it keeps working."""
    out.mkdir(parents=True, exist_ok=True)
    for old in out.iterdir():
        if old.is_dir():
            shutil.rmtree(old)
        else:
            old.unlink()
    shutil.copytree(root / "web", out, dirs_exist_ok=True)
    files = python_files(root)
    for name in files:
        target = out / "py" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, target)
    manifest = json.dumps({"files": files}, indent=2) + "\n"
    (out / "py" / "manifest.json").write_text(manifest, encoding="utf-8", newline="\n")
    return files


if __name__ == "__main__":
    built = build()
    print(f"Built {SITE.name}/: web/ and {len(built)} Python files in py/ (see py/manifest.json).")
