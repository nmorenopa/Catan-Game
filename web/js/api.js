/*
  The only door to the game (B2): no other file knows where the game runs.

  The rules are in Python (game/), and two backends answer with the same functions and the
  same JSON, because both run api/service.py:
  - HTTP: the FastAPI server that serves this page (local, with uvicorn).
  - Pyodide: the same Python, run in the browser where there is no server (GitHub Pages);
    see pyodide.js.
  chooseBackend() picks one when the page loads. Every function resolves with the JSON of the
  answer and rejects with an ApiError, read in the same way for both (answerBody).
*/

class ApiError extends Error {
  /**
   * @param {number} status HTTP status, or 0 if nothing answered.
   * @param {string[]} codes English error codes, never empty. texts.js translates them.
   */
  constructor(status, codes) {
    super(`API error ${status}: ${codes.join(", ")}`);
    this.name = "ApiError";
    this.status = status;
    this.codes = codes;
  }
}

/**
 * "pyodide" on GitHub Pages (*.github.io) and "http" anywhere else. ?backend=pyodide or
 * ?backend=http in the address forces one.
 */
function chooseBackend() {
  const forced = new URLSearchParams(location.search).get("backend");
  if (forced === "http" || forced === "pyodide") {
    return forced;
  }
  return location.hostname.endsWith(".github.io") ? "pyodide" : "http";
}

/** The HTTP backend: the API of api/routes.py, on the server that serves this page. */
const HTTP_BACKEND = {
  /** Creates a game and resolves with its state. */
  async createGame() {
    return request("/api/games", { method: "POST" });
  },

  /**
   * Resolves with what `player` can build right now: {settlements, roads, cities}, three
   * lists of ids (all empty when it is not the player's turn).
   */
  async getLegalMoves(gameId, player) {
    return request(`/api/games/${encodeURIComponent(gameId)}/legal-moves?player=${encodeURIComponent(player)}`);
  },

  /*
    The moves. Each one resolves with the whole updated state of the game, or rejects with
    the codes of the rules it breaks.
  */

  /** Asks to roll the dice for `player`. */
  async rollDice(gameId, player) {
    return postMove(gameId, "roll", { player });
  },

  /** Asks to place a settlement of `player` on the vertex with id `vertex`. */
  async placeSettlement(gameId, player, vertex) {
    return postMove(gameId, "settlements", { player, vertex });
  },

  /** Asks to place a road of `player` on the edge with id `edgeId` ("a|b"). */
  async placeRoad(gameId, player, edgeId) {
    return postMove(gameId, "roads", { player, edge: edgeId });
  },

  /** Asks to turn the settlement of `player` on the vertex with id `vertexId` into a city. */
  async upgradeToCity(gameId, player, vertexId) {
    return postMove(gameId, "cities", { player, vertex: vertexId });
  },

  /** Asks to trade 4 cards of `give` of `player` for 1 card of `get` with the bank. */
  async tradeWithBank(gameId, player, give, get) {
    return postMove(gameId, "trade", { player, give, get });
  },

  /** Asks to end the turn of `player`. */
  async endTurn(gameId, player) {
    return postMove(gameId, "end-turn", { player });
  },

  /*
    The questions about the board (B11). They change nothing, and what they resolve with is
    not a game state.
  */

  /**
   * Asks for a cheapest way for `player` to join the vertices `fromId` and `toId` with roads:
   * {vertices, cost}, the ids in order and the roads still to build.
   */
  async findPath(gameId, player, fromId, toId) {
    return postMove(gameId, "path", { player, from: fromId, to: toId });
  },

  /** Asks for a light tree that joins the vertices `vertexIds`: {edges, cost}. */
  async minimumNetwork(gameId, vertexIds) {
    return postMove(gameId, "network", { vertices: vertexIds });
  },
};

// The functions the rest of the page calls: those of the backend in use. The Pyodide backend
// (pyodide.js) has exactly these, with the same arguments.
const {
  createGame,
  getLegalMoves,
  rollDice,
  placeSettlement,
  placeRoad,
  upgradeToCity,
  tradeWithBank,
  endTurn,
  findPath,
  minimumNetwork,
} = chooseBackend() === "pyodide" ? pyodideBackend() : HTTP_BACKEND;

/** POSTs a move or a question as JSON to /api/games/{id}/{route}. */
async function postMove(gameId, route, move) {
  return request(`/api/games/${encodeURIComponent(gameId)}/${route}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(move),
  });
}

/** Spanish messages for a list of error codes. Unknown codes share the generic one. */
function errorMessages(codes) {
  const messages = codes.map((code) =>
    Object.hasOwn(TEXTS.errors, code) ? TEXTS.errors[code] : TEXTS.errors.UNKNOWN_ERROR,
  );
  return [...new Set(messages)];
}

async function request(path, options) {
  let response;
  let text;
  try {
    response = await fetch(path, options);
    text = await response.text();
  } catch {
    throw new ApiError(0, ["NETWORK_ERROR"]);
  }

  let body = null;
  try {
    if (text !== "") {
      body = JSON.parse(text);
    }
  } catch {
    throw new ApiError(response.status, ["UNKNOWN_ERROR"]);
  }
  return answerBody(response.status, body);
}

/**
 * What a backend resolves with for an answer with this status and JSON body: the body if
 * the status is 2xx, and otherwise an ApiError with the codes of the body.
 */
function answerBody(status, body) {
  if (status >= 200 && status < 300) {
    return body;
  }
  throw new ApiError(status, errorCodes(body));
}

/**
 * The codes in an error body: `detail` is one code (text) or a list of codes. Anything
 * else, like the list of objects FastAPI sends for a malformed request, is unknown.
 */
function errorCodes(body) {
  const detail = body?.detail;
  const codes = typeof detail === "string" ? [detail] : detail;
  const isCodeList =
    Array.isArray(codes) && codes.length > 0 && codes.every((code) => typeof code === "string");
  return isCodeList ? codes : ["UNKNOWN_ERROR"];
}
