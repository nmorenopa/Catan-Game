/*
  The only door to the server (B2): no other file calls fetch.

  Every function resolves with the JSON of a 2xx response and rejects with an ApiError.
*/

// Empty while FastAPI serves this page (local). In the future: the URL of the server,
// or the Pyodide mode for GitHub Pages.
const API_BASE = "";

class ApiError extends Error {
  /**
   * @param {number} status HTTP status, or 0 if the server did not answer.
   * @param {string[]} codes English error codes, never empty. texts.js translates them.
   */
  constructor(status, codes) {
    super(`API error ${status}: ${codes.join(", ")}`);
    this.name = "ApiError";
    this.status = status;
    this.codes = codes;
  }
}

/** Creates a game and resolves with its state. */
async function createGame() {
  return request("/api/games", { method: "POST" });
}

/**
 * Resolves with what `player` can build right now: {settlements, roads, cities}, three lists
 * of ids (all empty when it is not the player's turn).
 */
async function getLegalMoves(gameId, player) {
  return request(`/api/games/${encodeURIComponent(gameId)}/legal-moves?player=${encodeURIComponent(player)}`);
}

/*
  The moves. Each one resolves with the whole updated state of the game, or rejects with the
  codes of the rules it breaks.
*/

/** Asks to roll the dice for `player`. */
async function rollDice(gameId, player) {
  return postMove(gameId, "roll", { player });
}

/** Asks to place a settlement of `player` on the vertex with id `vertex`. */
async function placeSettlement(gameId, player, vertex) {
  return postMove(gameId, "settlements", { player, vertex });
}

/** Asks to place a road of `player` on the edge with id `edgeId` ("a|b"). */
async function placeRoad(gameId, player, edgeId) {
  return postMove(gameId, "roads", { player, edge: edgeId });
}

/** Asks to turn the settlement of `player` on the vertex with id `vertexId` into a city. */
async function upgradeToCity(gameId, player, vertexId) {
  return postMove(gameId, "cities", { player, vertex: vertexId });
}

/** Asks to trade 4 cards of `give` of `player` for 1 card of `get` with the bank. */
async function tradeWithBank(gameId, player, give, get) {
  return postMove(gameId, "trade", { player, give, get });
}

/** Asks to end the turn of `player`. */
async function endTurn(gameId, player) {
  return postMove(gameId, "end-turn", { player });
}

/*
  The questions about the board (B11). They change nothing, and what they resolve with is not
  a game state.
*/

/**
 * Asks for a cheapest way for `player` to join the vertices `fromId` and `toId` with roads:
 * {vertices, cost}, the ids in order and the roads still to build.
 */
async function findPath(gameId, player, fromId, toId) {
  return postMove(gameId, "path", { player, from: fromId, to: toId });
}

/** Asks for a light tree that joins the vertices `vertexIds`: {edges, cost}. */
async function minimumNetwork(gameId, vertexIds) {
  return postMove(gameId, "network", { vertices: vertexIds });
}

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
    response = await fetch(API_BASE + path, options);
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

  if (response.ok) {
    return body;
  }
  throw new ApiError(response.status, errorCodes(body));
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
