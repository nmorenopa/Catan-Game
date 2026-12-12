/*
  Board drawing (B3, B6).

  renderBoard(game) draws a game state (the JSON contract of GET /api/games/{id})
  inside <g id="board-layer">. It computes no board geometry: hex centres and vertex
  positions come from game/, and the web only scales and draws them.
*/

const SVG_NS = "http://www.w3.org/2000/svg";

// Sizes in hex units: 1 is the distance from a hex centre to its corners, whatever
// scale game/ uses. styles.css uses the same unit for strokes and text.
const BOARD_MARGIN = 0.6;
const VERTEX_RADIUS = 0.14;
const TOKEN_RADIUS = 0.36;

// Outlines of the buildings, as [x, y] offsets from the vertex, in hex units: a house for
// the settlement and a bigger one with a tower for the city, so they differ by shape
// and size, not only by colour.
const BUILDING_SHAPES = {
  settlement: [[-0.2, 0.2], [-0.2, -0.03], [0, -0.23], [0.2, -0.03], [0.2, 0.2]],
  city: [[-0.32, 0.26], [-0.32, -0.06], [-0.16, -0.3], [0, -0.06], [0.32, -0.06], [0.32, 0.26]],
};

// Highlighted like in the real game: after 7, the most likely rolls.
const FREQUENT_NUMBERS = [6, 8];

/**
 * Draws the hexes, their number tokens, the edges (roads) and the vertices (buildings)
 * of `game` inside #board-layer, and fits the SVG viewBox to the received coordinates.
 * Only #board-layer is emptied; the rest of the SVG is left alone.
 * A game in the old shape (no `building`, no edge owners) is drawn too: a vertex with
 * an owner and no `building` is a settlement.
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

  // Four groups so the drawing order is fixed: land, tokens, edges, then vertices on top.
  const hexGroup = svgElement("g", { class: "hexes" });
  const tokenGroup = svgElement("g", { class: "tokens" });
  const edgeGroup = svgElement("g", { class: "edges" });
  const vertexGroup = svgElement("g", { class: "vertices" });

  for (const hex of game.hexes) {
    hexGroup.append(drawHex(hex, cornersByHex.get(hex.id).map(toView)));
    if (hex.number !== null) {
      tokenGroup.append(drawToken(hex.number, toView(hex)));
    }
  }
  // An edge has no coordinates of its own: it joins the two vertices it names.
  const vertexPoints = new Map(game.vertices.map((vertex) => [vertex.id, toView(vertex)]));
  for (const edge of game.edges ?? []) {
    const from = vertexPoints.get(edge.a);
    const to = vertexPoints.get(edge.b);
    if (from !== undefined && to !== undefined) {
      edgeGroup.append(drawEdge(edge, from, to));
    }
  }
  for (const vertex of game.vertices) {
    vertexGroup.append(drawVertex(vertex, vertexPoints.get(vertex.id)));
  }

  layer.append(hexGroup, tokenGroup, edgeGroup, vertexGroup);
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

/** A road if the edge has an owner, otherwise a thin line (B9 will make it clickable). */
function drawEdge(edge, from, to) {
  const isOwned = edge.owner !== null;
  const line = svgElement("line", {
    class: isOwned ? "edge owned" : "edge",
    x1: round(from.x),
    y1: round(from.y),
    x2: round(to.x),
    y2: round(to.y),
    "data-edge-id": edge.id,
  });
  if (isOwned) {
    line.style.setProperty("--player-color", `var(--color-player-${edge.owner})`);
  }
  return line;
}

/**
 * An empty vertex is a small circle. A building is a house (settlement) or a bigger
 * house with a tower (city), in the colour of its owner. Both keep `vertex` and
 * `data-vertex-id`, so clicks on them are handled the same way.
 */
function drawVertex(vertex, center) {
  if (vertex.owner === null) {
    return svgElement("circle", {
      class: "vertex",
      cx: round(center.x),
      cy: round(center.y),
      r: VERTEX_RADIUS,
      "data-vertex-id": vertex.id,
    });
  }
  const kind = Object.hasOwn(BUILDING_SHAPES, vertex.building) ? vertex.building : "settlement";
  const outline = BUILDING_SHAPES[kind]
    .map(([dx, dy]) => `${round(center.x + dx)},${round(center.y + dy)}`)
    .join(" ");
  const building = svgElement("polygon", {
    class: `vertex owned ${kind}`,
    points: outline,
    "data-vertex-id": vertex.id,
  });
  building.style.setProperty("--player-color", `var(--color-player-${vertex.owner})`);
  return building;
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
