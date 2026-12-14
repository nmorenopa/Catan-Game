/*
  The game in the browser, with no server (GitHub Pages): the Pyodide backend of api.js.

  Pyodide is CPython compiled to WebAssembly. This file loads it from jsDelivr at one fixed
  version, then the package pydantic (the models of api/schemas.py use it) and the Python
  files of the game that py/manifest.json lists, and imports api/service.py. From then on it
  answers the functions of api.js with call() of that module: the same code that answers the
  HTTP API, so the rules and the error codes exist once, in Python.

  py/manifest.json is written by scripts/build_pages.py with the files next to it:
  {"files": ["api/__init__.py", "game/board.py", ...]}, paths relative to py/.

  Only text crosses between JavaScript and Python: the arguments go as JSON, call() answers
  with json.dumps and the answer is read here with JSON.parse. So JavaScript keeps no Python
  object but call() itself, and none can leak.
*/

/**
 * The functions of api.js, answered by the game in Python. api.js calls this once, when the
 * page loads: Python starts loading at once, on the loading screen, and every function waits
 * for it.
 */
function pyodideBackend() {
  // Pyodide 314.0.8 (Python 3.14), fixed. The hash is the one of that pyodide.js: the browser
  // runs no other file (Subresource Integrity).
  const PYODIDE_SCRIPT = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.js";
  const PYODIDE_INTEGRITY = "sha384-0Tw0jFeRF+UzB1HbzjzDi5ZNMyMclQPHmYkEquv9V+lAj/rZBHxu1c35Uq28kDPo";
  // Where the files of the game go in the file system of Pyodide. It is put on sys.path.
  const PYTHON_ROOT = "/home/pyodide/catan";

  const engine = loadEngine();
  engine.catch(() => {}); // a failure is told on the loading screen, not as an unhandled one

  /**
   * Loads Python, pydantic and the game, one step of the loading screen each. Resolves with
   * call() of api/service.py.
   */
  async function loadEngine() {
    const progress = window.appLoader?.waitFor([
      TEXTS.engine.python,
      TEXTS.engine.pydantic,
      TEXTS.engine.rules,
    ]) ?? { done() {}, fail() {} };
    try {
      // The files of the game come down while Python does; if either fails, it stops at once.
      const [pyodide, files] = await Promise.all([startPython(progress), fetchSources()]);
      await nextPaint(); // the import holds the page while it runs: show its step first
      const call = loadGame(pyodide, files);
      progress.done();
      return call;
    } catch (error) {
      console.error(error);
      progress.fail(TEXTS.engine.failed);
      throw error;
    }
  }

  /** Loads Python and then pydantic, one step of the loading screen each. */
  async function startPython(progress) {
    await addScript(PYODIDE_SCRIPT, PYODIDE_INTEGRITY);
    const pyodide = await loadPyodide();
    progress.done();
    await pyodide.loadPackage("pydantic");
    if (!Object.hasOwn(pyodide.loadedPackages, "pydantic")) {
      throw new Error("pydantic did not load"); // loadPackage only reports it in the console
    }
    progress.done();
    return pyodide;
  }

  /** Adds a <script> for `src`, which must have this hash, and resolves once it has run. */
  function addScript(src, integrity) {
    return new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = src;
      script.integrity = integrity;
      script.crossOrigin = "anonymous"; // the hash of a file from another site needs CORS
      script.addEventListener("load", resolve, { once: true });
      script.addEventListener("error", () => reject(new Error(`${src} did not load`)), { once: true });
      document.head.append(script);
    });
  }

  /**
   * Resolves once the browser has painted what changed on the page, or after a moment if it
   * paints nothing (a hidden tab has no frames).
   */
  function nextPaint() {
    return new Promise((resolve) => {
      requestAnimationFrame(() => setTimeout(resolve));
      setTimeout(resolve, 100);
    });
  }

  /** Downloads the files that py/manifest.json lists: a list of [path, text]. */
  async function fetchSources() {
    const manifest = JSON.parse(await fetchText("py/manifest.json"));
    return Promise.all(manifest.files.map(async (path) => [path, await fetchText(`py/${path}`)]));
  }

  /** The text at `url`. The server is asked every time, so that a new version is used at once. */
  async function fetchText(url) {
    const response = await fetch(url, { cache: "no-cache" });
    if (!response.ok) {
      throw new Error(`${url} answered ${response.status}`);
    }
    return response.text();
  }

  /**
   * Writes the files of the game in the file system of Pyodide, puts them on sys.path and
   * imports api/service.py. Returns its call(), the one Python object kept here.
   */
  function loadGame(pyodide, sources) {
    for (const [path, text] of sources) {
      const file = `${PYTHON_ROOT}/${path}`;
      makeFolders(pyodide.FS, file);
      pyodide.FS.writeFile(file, text);
    }
    return pyodide.runPython(
      `import sys\nsys.path.insert(0, "${PYTHON_ROOT}")\nfrom api.service import call\ncall`,
    );
  }

  /** Makes the folders above `file` that are not there yet. */
  function makeFolders(FS, file) {
    let folder = "";
    for (const name of file.split("/").slice(1, -1)) {
      folder += `/${name}`;
      if (!FS.analyzePath(folder).exists) {
        FS.mkdir(folder);
      }
    }
  }

  /**
   * Runs `operation` of api/service.py with `args`, its arguments by name, and settles like
   * request() of api.js: with the body of the answer, or with an ApiError of its codes.
   */
  async function run(operation, args) {
    let call;
    try {
      call = await engine;
    } catch {
      throw new ApiError(0, ["ENGINE_UNAVAILABLE"]); // nothing can answer: Python did not load
    }
    let answer;
    try {
      answer = JSON.parse(call(operation, JSON.stringify(args)));
    } catch (error) {
      console.error(error); // call() turns every error into an answer: this one is a bug
      throw new ApiError(500, ["UNKNOWN_ERROR"]);
    }
    return answerBody(answer.status, answer.body);
  }

  // The same functions as HTTP_BACKEND in api.js, with the same arguments; each one runs the
  // function of api/service.py that serves its route.
  return {
    async createGame() {
      return run("create_game", {});
    },

    async getLegalMoves(gameId, player) {
      return run("get_legal_moves", { game_id: gameId, player });
    },

    async rollDice(gameId, player) {
      return run("roll", { game_id: gameId, body: { player } });
    },

    async placeSettlement(gameId, player, vertex) {
      return run("put_settlement", { game_id: gameId, body: { player, vertex } });
    },

    async placeRoad(gameId, player, edgeId) {
      return run("put_road", { game_id: gameId, body: { player, edge: edgeId } });
    },

    async upgradeToCity(gameId, player, vertexId) {
      return run("put_city", { game_id: gameId, body: { player, vertex: vertexId } });
    },

    async tradeWithBank(gameId, player, give, get) {
      return run("trade", { game_id: gameId, body: { player, give, get } });
    },

    async endTurn(gameId, player) {
      return run("end_turn", { game_id: gameId, body: { player } });
    },

    async findPath(gameId, player, fromId, toId) {
      return run("find_path", { game_id: gameId, body: { player, from: fromId, to: toId } });
    },

    async minimumNetwork(gameId, vertexIds) {
      return run("find_network", { game_id: gameId, body: { vertices: vertexIds } });
    },
  };
}
