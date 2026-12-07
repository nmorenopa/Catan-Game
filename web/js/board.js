/*
  Board drawing (B3).

  renderBoard(game) draws a game state (the JSON contract of GET /api/games/{id})
  inside <g id="board-layer">. It computes no board geometry: hex centres and vertex
  positions come from game/, and the web only scales and draws them.
*/

const SVG_NS = "http://www.w3.org/2000/svg";

// Sizes in hex units: 1 is the distance from a hex centre to its corners, whatever
// scale game/ uses. styles.css uses the same unit for strokes and text.
const BOARD_MARGIN = 0.6;
const VERTEX_RADIUS = 0.14;
const SETTLEMENT_RADIUS = 0.2;
const TOKEN_RADIUS = 0.36;

// Highlighted like in the real game: after 7, the most likely rolls.
const FREQUENT_NUMBERS = [6, 8];

/**
 * Draws the hexes, their number tokens and the vertices of `game` inside
 * #board-layer, and fits the SVG viewBox to the received coordinates.
 * Only #board-layer is emptied; the rest of the SVG is left alone.
 */
function renderBoard(game) {
  const svg = document.getElementById("board");
  const layer = document.getElementById("board-layer");
  layer.replaceChildren();
  if (game.hexes.length === 0) {
    return;
  }

  const cornersByHex = new Map(game.hexes.map((hex) => [hex.id, hexCorners(hex, game.vertices)]));
  const scale = 1 / hexSize(game.hexes, cornersByHex);
  const toView = (point) => ({ x: point.x * scale, y: point.y * scale });

  fitViewBox(svg, [...game.hexes, ...game.vertices].map(toView));

  // Three groups so the drawing order is fixed: land, then tokens, then vertices on top.
  const hexGroup = svgElement("g", { class: "hexes" });
  const tokenGroup = svgElement("g", { class: "tokens" });
  const vertexGroup = svgElement("g", { class: "vertices" });

  for (const hex of game.hexes) {
    hexGroup.append(drawHex(hex, cornersByHex.get(hex.id).map(toView)));
    if (hex.number !== null) {
      tokenGroup.append(drawToken(hex.number, toView(hex)));
    }
  }
  for (const vertex of game.vertices) {
    vertexGroup.append(drawVertex(vertex, toView(vertex)));
  }

  layer.append(hexGroup, tokenGroup, vertexGroup);
}

/**
 * The corners of a hex, taken from the JSON: the 6 vertices closest to its centre,
 * sorted by angle around it. Nothing is computed from the hex itself; the angle only
 * gives the order in which the polygon visits vertices that game/ already placed.
 */
function hexCorners(hex, vertices) {
  const angle = (vertex) => Math.atan2(vertex.y - hex.y, vertex.x - hex.x);
  return vertices
    .map((vertex) => ({ vertex, distance: Math.hypot(vertex.x - hex.x, vertex.y - hex.y) }))
    .sort((a, b) => a.distance - b.distance)
    .slice(0, 6)
    .map(({ vertex }) => vertex)
    .sort((a, b) => angle(a) - angle(b));
}

/** Average distance from each hex centre to its corners: the scale game/ uses. */
function hexSize(hexes, cornersByHex) {
  let total = 0;
  let count = 0;
  for (const hex of hexes) {
    for (const corner of cornersByHex.get(hex.id)) {
      total += Math.hypot(corner.x - hex.x, corner.y - hex.y);
      count += 1;
    }
  }
  return total > 0 ? total / count : 1;
}

/** Sets the viewBox to the bounding box of `points` plus BOARD_MARGIN on every side. */
function fitViewBox(svg, points) {
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const minX = Math.min(...xs) - BOARD_MARGIN;
  const minY = Math.min(...ys) - BOARD_MARGIN;
  const width = Math.max(...xs) + BOARD_MARGIN - minX;
  const height = Math.max(...ys) + BOARD_MARGIN - minY;
  svg.setAttribute("viewBox", [minX, minY, width, height].map(round).join(" "));
}

function drawHex(hex, corners) {
  const polygon = svgElement("polygon", {
    class: "hex",
    points: corners.map((corner) => `${round(corner.x)},${round(corner.y)}`).join(" "),
    "data-hex-id": hex.id,
  });
  polygon.style.fill = `var(--color-${hex.resource})`;
  return polygon;
}

function drawToken(number, center) {
  const isFrequent = FREQUENT_NUMBERS.includes(number);
  const token = svgElement("g", { class: isFrequent ? "token frequent" : "token" });
  token.append(
    svgElement("circle", {
      class: "token-disc",
      cx: round(center.x),
      cy: round(center.y),
      r: TOKEN_RADIUS,
    }),
    svgElement("text", { class: "token-number", x: round(center.x), y: round(center.y) }, String(number)),
  );
  return token;
}

function drawVertex(vertex, center) {
  const isOwned = vertex.owner !== null;
  const circle = svgElement("circle", {
    class: isOwned ? "vertex owned" : "vertex",
    cx: round(center.x),
    cy: round(center.y),
    r: isOwned ? SETTLEMENT_RADIUS : VERTEX_RADIUS,
    "data-vertex-id": vertex.id,
  });
  if (isOwned) {
    circle.style.setProperty("--player-color", `var(--color-player-${vertex.owner})`);
  }
  return circle;
}

/** Creates an SVG element with the given attributes and optional text. */
function svgElement(tag, attributes, text) {
  const element = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) {
    element.setAttribute(name, value);
  }
  if (text !== undefined) {
    element.textContent = text;
  }
  return element;
}

/** Keeps the SVG attributes short: 4 decimals are far below one screen pixel. */
function round(value) {
  return Math.round(value * 10000) / 10000;
}

// Temporary (B3): draw the sample board on load. B2 replaces this with the API response.
document.addEventListener("DOMContentLoaded", () => renderBoard(SAMPLE_GAME));
