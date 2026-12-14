/*
  Board drawing (B3, B6, visual redesign).

  renderBoard(game) draws a game state (the JSON contract of GET /api/games/{id})
  inside <g id="board-layer">. It computes no board geometry: hex centres and vertex
  positions come from game/, and the web only scales and draws them. What it adds around
  them (shore, relief, icons, pieces) is decoration placed relative to those points.
  The reusable art (textures, icons, pieces) lives in the hidden sprite of index.html.
*/

const SVG_NS = "http://www.w3.org/2000/svg";

// Sizes in hex units: 1 is the distance from a hex centre to its corners, whatever
// scale game/ uses. styles.css uses the same unit for strokes and text.
const BOARD_MARGIN = 0.75; // room for the shallows around the island
const VERTEX_RADIUS = 0.13;
const TOKEN_RADIUS = 0.34;
const TOKEN_OFFSET_Y = 0.15; // tokens sit a little below the centre, the icon above them
const PIP_RADIUS = 0.024;
const PIP_SPACING = 0.075;
const TILE_INSET = 0.94; // the bevel runs just inside the edge of the tile
const TILE_DEPTH = 0.06; // thickness of the cardboard, seen at the lower edges
const TILE_SHADOW = { x: 0.06, y: 0.12 };
const ICON_SIZE = 0.56;
const ICON_OFFSET_Y = -0.46;
const DESERT_ICON_SIZE = 0.8; // the desert has no token: its icon is bigger and centred
const ROAD_LENGTH = 0.6;
const ROAD_WIDTH = 0.17;
const ROAD_DEPTH = 0.05;
const ROAD_CORNER = 0.04;
const ROAD_SHADOW = { x: 0.04, y: 0.08 };
const PIECE_HIT_RADIUS = 0.32; // click area of a building, and of a legal free vertex
const SPOT_RADIUS = 0.15; // the dot on a legal free vertex
const CITY_MARK_RADIUS = 0.38; // the ring around a settlement that can become a city
const EDGE_HIT_WIDTH = 0.4; // click area of an edge, twice the width of the line that shows
const EDGE_HIT_TRIM = 0.15; // left out at each end, so it does not reach into the next edges

// The resources that have a texture and an icon in the sprite.
const TILE_ART = new Set(["brick", "lumber", "wool", "grain", "ore", "desert"]);

// The piece of the sprite for each `building` of a vertex. The city is bigger and has a tower.
const BUILDING_PIECES = { settlement: "piece-settlement", city: "piece-city" };

// Where the vertices of the board on screen are, in view units: id -> {x, y}.
let boardPoints = new Map();

// Highlighted like in the real game: after 7, the most likely rolls.
const FREQUENT_NUMBERS = [6, 8];

/*
  Dots under a token number: how many of the 36 outcomes of two dice add up to it.
  They are the sizes of the equivalence classes of the sum (M8): game/dice.py builds them
  as SUM_CLASSES and ways(total). This table only prints them; the web never computes odds.
*/
const NUMBER_PIPS = { 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 8: 5, 9: 4, 10: 3, 11: 2, 12: 1 };

/**
 * Draws the island of `game` inside #board-layer, and fits the SVG viewBox to the received
 * coordinates. Only #board-layer is emptied; the rest of the SVG is left alone.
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

  // Groups in drawing order, bottom to top: the shore around the island, the shadow and the
  // thickness of the tiles, the tiles, their tokens, the edges and the vertices.
  const shores = ["deep", "shallow", "foam", "sand"].map((name) =>
    svgElement("g", { class: `shore shore-${name}` }),
  );
  const shadowGroup = svgElement("g", { class: "tile-shadows", filter: "url(#soft-shadow)" });
  const sideGroup = svgElement("g", { class: "tile-sides" });
  const hexGroup = svgElement("g", { class: "hexes" });
  const tokenGroup = svgElement("g", { class: "tokens" });
  const edgeGroup = svgElement("g", { class: "edges" });
  // The analysis layer (B11), over the edges and under the pieces; drawAnalysis fills it.
  const analysisGroup = svgElement("g", { class: "analysis-layer" });
  const pickerGroup = svgElement("g", { class: "analysis-pickers" });
  const vertexGroup = svgElement("g", { class: "vertices" });

  const orders = tileOrders(game.hexes);
  for (const [index, hex] of game.hexes.entries()) {
    const center = toView(hex);
    const corners = cornersByHex.get(hex.id).map(toView);
    // The shore is the same hex outline drawn fatter, once per ring of water.
    for (const shore of shores) {
      shore.append(svgElement("polygon", { points: pointList(corners) }));
    }
    const tile = drawHex(hex, corners, center);
    if (Number.isInteger(hex.number)) {
      tile.face.dataset.number = String(hex.number); // motion.js lights the tiles of a roll
    }
    const parts = [tile.shadow, tile.side, tile.face];
    if (Number.isInteger(hex.number)) {
      const token = drawToken(hex.number, center);
      tokenGroup.append(token);
      parts.push(token);
    }
    // Every part of this hex carries its order, which styles.css uses to time the entrance.
    for (const part of parts) {
      part.style.setProperty("--tile-order", String(orders[index]));
    }
    shadowGroup.append(tile.shadow);
    sideGroup.append(tile.side);
    hexGroup.append(tile.face);
  }
  // An edge has no coordinates of its own: it joins the two vertices it names.
  boardPoints = new Map(game.vertices.map((vertex) => [vertex.id, toView(vertex)]));
  for (const edge of game.edges) {
    const from = boardPoints.get(edge.a);
    const to = boardPoints.get(edge.b);
    if (from !== undefined && to !== undefined) {
      edgeGroup.append(drawEdge(edge, from, to));
    }
  }
  for (const vertex of game.vertices) {
    vertexGroup.append(drawVertex(vertex, boardPoints.get(vertex.id)));
  }

  layer.append(
    ...shores, shadowGroup, sideGroup, hexGroup, tokenGroup, edgeGroup, analysisGroup, vertexGroup, pickerGroup,
  );
}

/**
 * The corners of a hex, taken from the JSON: the 6 vertices closest to its centre,
 * sorted by angle around it. Nothing is computed from the hex itself; the angle only
 * gives the order in which the polygon visits vertices that game/ already placed.
 * On screen (y down) the order is: upper left, top, upper right, lower right, bottom,
 * lower left.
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

/**
 * How far each hex is from the middle of the island, from 0 (the middle) to 1 (the farthest).
 * It is no geometry of the game, only a way to time the entrance: styles.css delays each tile
 * by this fraction, so the island grows from the middle outward. Rings of equal distance
 * appear together.
 */
function tileOrders(hexes) {
  const middleX = hexes.reduce((sum, hex) => sum + hex.x, 0) / hexes.length;
  const middleY = hexes.reduce((sum, hex) => sum + hex.y, 0) / hexes.length;
  const distances = hexes.map((hex) => Math.hypot(hex.x - middleX, hex.y - middleY));
  const farthest = Math.max(...distances);
  return distances.map((distance) => (farthest > 0 ? round(distance / farthest) : 0));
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

/**
 * One tile, as three layers the caller puts in different groups: a `shadow` and a `side`
 * (the thickness of the cardboard) that go under every tile, and the `face`. The face keeps
 * the <polygon class="hex" data-hex-id>, coloured by resource, and lays a texture, the
 * light and a bevel over it, plus the icon of the resource.
 */
function drawHex(hex, corners, center) {
  const outline = pointList(corners);
  const shadow = svgElement("polygon", {
    points: outline,
    transform: `translate(${TILE_SHADOW.x} ${TILE_SHADOW.y})`,
  });
  const side = svgElement("polygon", { points: outline, transform: `translate(0 ${TILE_DEPTH})` });

  const hasArt = TILE_ART.has(hex.resource);
  const face = svgElement("g", { class: hasArt ? `tile resource-${hex.resource}` : "tile" });
  const base = svgElement("polygon", { class: "hex", points: outline, "data-hex-id": hex.id });
  base.style.fill = `var(--color-${hex.resource})`;
  face.append(base);
  if (hasArt) {
    face.append(
      svgElement("polygon", { class: "tile-texture", points: outline, fill: `url(#pat-${hex.resource})` }),
    );
  }
  face.append(
    svgElement("polygon", { class: "tile-light", points: outline, fill: "url(#grad-tile)" }),
    drawBevel(corners, center),
  );
  if (hasArt) {
    face.append(drawTileIcon(hex.resource, center, Number.isInteger(hex.number)));
  }
  // Invisible until the dice add up to the number of this hex.
  face.append(svgElement("polygon", { class: "tile-glow", points: pointList(insetCorners(corners, center)) }));
  return { shadow, side, face };
}

/** Two lines just inside the edge of the tile: light where the light hits it, dark opposite. */
function drawBevel(corners, center) {
  const [upperLeft, top, upperRight, lowerRight, bottom, lowerLeft] = insetCorners(corners, center);
  const bevel = svgElement("g", { class: "tile-bevel" });
  bevel.append(
    svgElement("polyline", { class: "bevel-light", points: pointList([lowerLeft, upperLeft, top, upperRight]) }),
    svgElement("polyline", { class: "bevel-dark", points: pointList([upperRight, lowerRight, bottom, lowerLeft]) }),
  );
  return bevel;
}

/** The corners pulled a little towards the centre, so what is drawn on them stays inside the tile. */
function insetCorners(corners, center) {
  return corners.map((corner) => ({
    x: center.x + (corner.x - center.x) * TILE_INSET,
    y: center.y + (corner.y - center.y) * TILE_INSET,
  }));
}

/** The icon of the resource: above the token, or big and centred where there is no token. */
function drawTileIcon(resource, center, hasToken) {
  const size = hasToken ? ICON_SIZE : DESERT_ICON_SIZE;
  const centerY = hasToken ? center.y + ICON_OFFSET_Y : center.y;
  return useElement(`icon-${resource}`, {
    class: "tile-icon",
    x: round(center.x - size / 2),
    y: round(centerY - size / 2),
    width: size,
    height: size,
  });
}

/** A cardboard token: the number, and under it as many dots as ways to roll it. */
function drawToken(number, center) {
  const isFrequent = FREQUENT_NUMBERS.includes(number);
  const x = round(center.x);
  const y = round(center.y + TOKEN_OFFSET_Y);
  const token = svgElement("g", { class: isFrequent ? "token frequent" : "token" });
  token.append(
    svgElement("circle", { class: "token-shadow", cx: round(x + 0.035), cy: round(y + 0.06), r: TOKEN_RADIUS }),
    svgElement("circle", { class: "token-disc", cx: x, cy: y, r: TOKEN_RADIUS, fill: "url(#grad-token)" }),
    svgElement("circle", { class: "token-ring", cx: x, cy: y, r: round(TOKEN_RADIUS * 0.84) }),
    svgElement("text", { class: "token-number", x, y: round(y - 0.05) }, String(number)),
    drawPips(NUMBER_PIPS[number] ?? 0, x, round(y + 0.2)),
  );
  return token;
}

/** `count` small dots in a centred row. */
function drawPips(count, x, y) {
  const pips = svgElement("g", { class: "token-pips" });
  for (let index = 0; index < count; index += 1) {
    pips.append(
      svgElement("circle", {
        cx: round(x + (index - (count - 1) / 2) * PIP_SPACING),
        cy: y,
        r: PIP_RADIUS,
      }),
    );
  }
  return pips;
}

/**
 * A group with a wide invisible line, which takes the clicks and the pointer, and over it
 * what the player sees. Without an owner that is a line shown only under the pointer; with
 * one, a road: a wooden stick in the colour of the player, with a shadow and a side.
 * The group carries `edge` and `data-edge-id`.
 */
function drawEdge(edge, from, to) {
  const middle = { x: (from.x + to.x) / 2, y: (from.y + to.y) / 2 };
  const isFree = edge.owner === null;
  const group = svgElement("g", {
    class: isFree ? "edge" : `edge owned player-${edge.owner}`,
    transform: `translate(${round(middle.x)} ${round(middle.y)})`,
    "data-edge-id": edge.id,
  });
  // A line along the edge, in the coordinates of the group, without `trim` at each end.
  const line = (className, trim) => {
    const length = Math.hypot(to.x - from.x, to.y - from.y);
    const half = length > 0 ? 0.5 - trim / length : 0;
    return svgElement("line", {
      class: className,
      x1: round((from.x - to.x) * half),
      y1: round((from.y - to.y) * half),
      x2: round((to.x - from.x) * half),
      y2: round((to.y - from.y) * half),
    });
  };
  const hit = line("edge-hit", EDGE_HIT_TRIM);
  hit.setAttribute("stroke-width", EDGE_HIT_WIDTH);
  group.append(hit);
  if (isFree) {
    group.append(line("edge-line", 0));
    return group;
  }

  const angle = round((Math.atan2(to.y - from.y, to.x - from.x) * 180) / Math.PI);
  group.style.setProperty("--player-color", `var(--color-player-${edge.owner})`);
  // The three layers are the same stick, moved on screen (down, not along the road).
  const stick = (className, dx, dy) =>
    svgElement("rect", {
      class: className,
      x: -ROAD_LENGTH / 2,
      y: -ROAD_WIDTH / 2,
      width: ROAD_LENGTH,
      height: ROAD_WIDTH,
      rx: ROAD_CORNER,
      transform: `translate(${dx} ${dy}) rotate(${angle})`,
    });
  group.append(
    stick("road-shadow", ROAD_SHADOW.x, ROAD_SHADOW.y),
    stick("road-side", 0, ROAD_DEPTH),
    stick("road-top", 0, 0),
  );
  return group;
}

/**
 * An empty vertex is a small circle. A building is a group with a house (settlement) or a
 * bigger hall with a tower (city), in the colours of its owner, and a round click area.
 * Both keep `vertex` and `data-vertex-id`, so clicks on them are handled the same way.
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
  const building = svgElement("g", {
    class: `vertex owned ${vertex.building} player-${vertex.owner}`,
    transform: `translate(${round(center.x)} ${round(center.y)})`,
    "data-vertex-id": vertex.id,
  });
  building.style.setProperty("--player-color", `var(--color-player-${vertex.owner})`);
  building.append(
    svgElement("circle", { class: "vertex-hit", r: PIECE_HIT_RADIUS }),
    useElement(BUILDING_PIECES[vertex.building], { class: "piece" }),
  );
  return building;
}

/**
 * Highlights the vertices or edges with an id in `ids`, where the piece of `mode` can go, and
 * takes away any highlight drawn before; with ids null it only takes them away. It only marks:
 * which moves are legal is what GET /legal-moves said. styles.css turns the rest of the spots
 * off while #board has data-legal.
 */
function markLegalMoves(mode, ids) {
  const svg = document.getElementById("board");
  svg.querySelectorAll(".legal-mark").forEach((mark) => mark.remove());
  svg.querySelectorAll(".legal").forEach((element) => element.classList.remove("legal"));
  svg.toggleAttribute("data-legal", ids !== null);
  const attribute = mode === "road" ? "data-edge-id" : "data-vertex-id";
  for (const id of ids ?? []) {
    const element = svg.querySelector(`[${attribute}="${CSS.escape(id)}"]`);
    if (element === null) {
      continue;
    }
    element.classList.add("legal");
    if (mode === "road") {
      element.append(drawRoadMark(element));
    } else if (mode === "city") {
      element.prepend(drawCityMark()); // under the piece of the settlement
    } else {
      element.after(drawSpotMark(element));
    }
  }
}

/**
 * The mark of a free vertex: an amber dot. It keeps the id of the vertex and has a click
 * area bigger than the dot, so a click anywhere on it builds there.
 */
function drawSpotMark(vertex) {
  const mark = svgElement("g", {
    class: "legal-mark spot",
    transform: `translate(${vertex.getAttribute("cx")} ${vertex.getAttribute("cy")})`,
    "data-vertex-id": vertex.dataset.vertexId,
  });
  const pulse = svgElement("g", { class: "mark-pulse" });
  pulse.append(svgElement("circle", { class: "spot-dot", r: SPOT_RADIUS }));
  mark.append(svgElement("circle", { class: "vertex-hit", r: PIECE_HIT_RADIUS }), pulse);
  return mark;
}

/** The mark of a settlement that can become a city: a ring around it. */
function drawCityMark() {
  const mark = svgElement("g", { class: "legal-mark" });
  const pulse = svgElement("g", { class: "mark-pulse" });
  pulse.append(
    svgElement("circle", { class: "mark-rim", r: CITY_MARK_RADIUS }),
    svgElement("circle", { class: "mark-core", r: CITY_MARK_RADIUS }),
  );
  mark.append(pulse);
  return mark;
}

/** The mark of a free edge: an amber stretch with an ink rim, along its click line. */
function drawRoadMark(edge) {
  const hit = edge.querySelector(".edge-hit");
  const ends = Object.fromEntries(["x1", "y1", "x2", "y2"].map((name) => [name, hit.getAttribute(name)]));
  const mark = svgElement("g", { class: "legal-mark" });
  const pulse = svgElement("g", { class: "mark-glow" });
  pulse.append(
    svgElement("line", { class: "mark-rim", ...ends }),
    svgElement("line", { class: "mark-core", ...ends }),
  );
  mark.append(pulse);
  return mark;
}

/**
 * The analysis layer (B11). With null it is emptied. Otherwise it draws the edges of an answer
 * and a ring on each chosen vertex, and lays a click area wider than the dot on every free
 * vertex. The drawing itself takes no clicks.
 *
 * @param {object|null} drawing
 * @param {string[]} drawing.picked ids of the chosen vertices
 * @param {{from: string, to: string, kind: "own"|"missing"|"tree"}[]} drawing.segments edges
 *   by their two vertex ids, in the order they are drawn
 * @param {string} [drawing.growFrom] a vertex id: the edges are drawn outward from it instead
 */
function drawAnalysis(drawing) {
  const svg = document.getElementById("board");
  svg.toggleAttribute("data-tool", drawing !== null);
  const layer = svg.querySelector(".analysis-layer");
  const pickers = svg.querySelector(".analysis-pickers");
  layer.replaceChildren();
  pickers.replaceChildren();
  if (drawing === null) {
    return;
  }

  const segments =
    drawing.growFrom === undefined ? drawing.segments : outward(drawing.segments, drawing.growFrom);
  // However long the answer, it takes under a second to draw.
  layer.style.setProperty("--draw-step", `${Math.round(Math.min(110, 750 / Math.max(segments.length, 1)))}ms`);
  layer.append(...segments.map(drawSegment), ...drawing.picked.map(drawPickedRing));
  for (const vertex of svg.querySelectorAll("circle.vertex")) {
    pickers.append(
      svgElement("circle", {
        cx: vertex.getAttribute("cx"),
        cy: vertex.getAttribute("cy"),
        r: PIECE_HIT_RADIUS,
        "data-vertex-id": vertex.dataset.vertexId,
      }),
    );
  }
}

/**
 * The edges of a tree ordered to be drawn growing outward from the vertex `originId`, each one
 * from its nearer end. It only decides what appears first, by distance on screen.
 */
function outward(segments, originId) {
  const origin = boardPoints.get(originId);
  const distance = (id) => Math.hypot(boardPoints.get(id).x - origin.x, boardPoints.get(id).y - origin.y);
  return segments
    .map((segment) =>
      distance(segment.from) <= distance(segment.to) ? segment : { ...segment, from: segment.to, to: segment.from },
    )
    .sort((a, b) => distance(a.from) - distance(b.from));
}

/** One edge of an answer: a dark line and an amber one over it, from `from` to `to`. */
function drawSegment({ from, to, kind }) {
  const start = boardPoints.get(from);
  const end = boardPoints.get(to);
  const angle = round((Math.atan2(end.y - start.y, end.x - start.x) * 180) / Math.PI);
  const length = round(Math.hypot(end.x - start.x, end.y - start.y));
  const segment = svgElement("g", {
    class: `analysis-segment segment-${kind}`,
    transform: `translate(${round(start.x)} ${round(start.y)}) rotate(${angle})`,
  });
  const stroke = svgElement("g", { class: "analysis-stroke" }); // what grows when it is drawn
  stroke.append(
    svgElement("line", { class: "analysis-casing", x1: 0, y1: 0, x2: length, y2: 0 }),
    svgElement("line", { class: "analysis-core", x1: 0, y1: 0, x2: length, y2: 0 }),
  );
  segment.append(stroke);
  return segment;
}

/** The mark of a chosen vertex: a ring, wide enough to show around a piece. */
function drawPickedRing(id) {
  const { x, y } = boardPoints.get(id);
  const ring = svgElement("g", { class: "analysis-picked", transform: `translate(${round(x)} ${round(y)})` });
  ring.append(
    svgElement("circle", { class: "mark-rim", r: CITY_MARK_RADIUS }),
    svgElement("circle", { class: "mark-core", r: CITY_MARK_RADIUS }),
  );
  return ring;
}

/** "x,y x,y ..." for the points attribute of a polygon or polyline. */
function pointList(points) {
  return points.map((point) => `${round(point.x)},${round(point.y)}`).join(" ");
}

/** An instance of something in the sprite (a symbol or a group of index.html). */
function useElement(id, attributes) {
  const use = svgElement("use", attributes);
  use.setAttribute("href", `#${id}`);
  return use;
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
