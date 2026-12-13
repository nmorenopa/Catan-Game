"""The site for GitHub Pages (scripts/build_pages.py): the web plus the Python it runs.

The page runs the game in the browser with Pyodide (web/js/pyodide.js), which writes the
files listed in py/manifest.json and imports api.service. So the site must carry exactly
the files that import needs, and none of the ones that need FastAPI."""

import ast
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# scripts/ is not a package: load the script as a module.
_spec = importlib.util.spec_from_file_location("build_pages", ROOT / "scripts" / "build_pages.py")
build_pages = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_pages)


@pytest.fixture
def site(tmp_path: Path) -> Path:
    """A site built from this repository in a temporary folder."""
    out = tmp_path / "_site"
    build_pages.build(ROOT, out)
    return out


def files_under(folder: Path) -> set[str]:
    return {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}


def test_the_site_has_every_file_of_the_web(site: Path):
    web = ROOT / "web"
    for name in files_under(web):
        assert (site / name).read_bytes() == (web / name).read_bytes(), name


def test_py_has_the_game_and_the_service_and_the_manifest_lists_them():
    """Every file of game/ and the three files of api/ that need no FastAPI, nothing else."""
    expected = sorted(
        [f"game/{path.name}" for path in (ROOT / "game").glob("*.py")]
        + ["api/__init__.py", "api/schemas.py", "api/service.py"]
    )
    assert build_pages.python_files(ROOT) == expected


def test_the_files_of_py_are_copies_and_match_the_manifest(site: Path):
    manifest = json.loads((site / "py" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest == {"files": build_pages.python_files(ROOT)}
    assert files_under(site / "py") == set(manifest["files"]) | {"manifest.json"}
    for name in manifest["files"]:
        assert (site / "py" / name).read_bytes() == (ROOT / name).read_bytes(), name


def test_the_manifest_paths_are_relative_and_use_slashes(site: Path):
    """pyodide.js joins them to py/ for the URL and to its folder for the file system."""
    manifest = json.loads((site / "py" / "manifest.json").read_text(encoding="utf-8"))
    for name in manifest["files"]:
        assert name.split("/")[0] in {"api", "game"} and name.endswith(".py"), name
        assert "\\" not in name and ".." not in name.split("/"), name


def test_the_routes_and_the_app_of_fastapi_are_left_out(site: Path):
    assert not (site / "py" / "api" / "routes.py").exists()
    assert not (site / "py" / "api" / "main.py").exists()
    for path in (site / "py").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [node.module]
            else:
                continue
            for module in modules:
                assert module.split(".")[0] not in {"fastapi", "starlette"}, f"{path.name} imports {module}"


def test_the_python_of_the_site_plays_on_its_own(site: Path):
    """In a clean process that only sees py/, as Pyodide does: the service imports from
    there alone, answers through call() and loads no FastAPI."""
    code = (
        "import json, sys; sys.path.insert(0, '.'); "
        "import api.service as service; "
        "answer = json.loads(service.call('create_game', '{}')); "
        "print(json.dumps({'status': answer['status'], 'phase': answer['body']['phase'], "
        "'file': service.__file__, "
        "'fastapi': sorted({m.split('.')[0] for m in sys.modules} & {'fastapi', 'starlette'})}))"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", code],
        cwd=site / "py",
        capture_output=True,
        text=True,
        check=True,
    )
    answer = json.loads(result.stdout)
    assert answer["status"] == 201
    assert answer["phase"] == "setup"
    assert Path(answer["file"]).resolve().is_relative_to((site / "py").resolve())
    assert answer["fastapi"] == []


def test_building_again_replaces_the_old_site_but_keeps_its_folder(tmp_path: Path):
    out = tmp_path / "_site"
    out.mkdir()
    (out / "old.txt").write_text("from a build before", encoding="utf-8")
    (out / "py" / "game").mkdir(parents=True)
    (out / "py" / "game" / "removed.py").write_text("", encoding="utf-8")
    build_pages.build(ROOT, out)
    assert not (out / "old.txt").exists()
    assert not (out / "py" / "game" / "removed.py").exists()
    assert (out / "index.html").exists()


def test_the_page_reads_the_manifest_that_the_build_writes():
    """The two ends of py/manifest.json: the path and the key that pyodide.js uses."""
    script = (ROOT / "web" / "js" / "pyodide.js").read_text(encoding="utf-8")
    assert 'fetchText("py/manifest.json")' in script
    assert "manifest.files" in script
    assert "fetchText(`py/${path}`)" in script
