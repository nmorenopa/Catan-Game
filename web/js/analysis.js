/*
  The analysis tools (B11): the cheapest way to join two intersections with roads, and a light
  network that joins several. They are questions, not moves: their answers are not game states,
  so the state is never touched. The answer is drawn in a layer of the board (drawAnalysis in
  board.js) and written in a box of the panel. main.js decides when a tool has to close: a new
  state or a build mode.
*/

// The tool in use ("path", "network" or null), the chosen vertex ids and the last answer.
let analysisTool = null;
let pickedVertices = [];
let analysisAnswer = null;
let analysisRequest = 0; // the number of the last question: only its answer counts

/** True while a tool is open: then a click on the board chooses intersections. */
function isAnalyzing() {
  return analysisTool !== null;
}

/** Writes the texts of the tools and listens to their buttons. Once, when the page loads. */
function initAnalysis() {
  const tools = document.getElementById("tools");
  tools.setAttribute("aria-label", TEXTS.analysis.toolsLabel);
  for (const button of toolButtons()) {
    button.textContent = TEXTS.analysis[button.dataset.tool];
  }
  tools.querySelector('[data-tool="network"]').title = TEXTS.analysis.networkHelp;
  document.getElementById("analysis-help").textContent = TEXTS.analysis.networkHelp;
  document.getElementById("analysis-mine").textContent = TEXTS.analysis.mine;
  document.getElementById("analysis-compute").textContent = TEXTS.analysis.compute;
  document.getElementById("analysis-clear").textContent = TEXTS.analysis.clear;

  tools.addEventListener("click", (event) => {
    const button = event.target.closest("[data-tool]");
    if (button === null) {
      return;
    }
    if (button.dataset.tool === analysisTool) {
      leaveAnalysis();
    } else {
      openAnalysis(button.dataset.tool);
    }
  });
  document.getElementById("analysis-mine").addEventListener("click", pickOwnBuildings);
  document.getElementById("analysis-compute").addEventListener("click", askNetwork);
  document.getElementById("analysis-clear").addEventListener("click", () => {
    showMessages([]);
    clearAnalysis();
  });
}

function toolButtons() {
  return document.querySelectorAll("#tools [data-tool]");
}

/** Opens a tool with nothing chosen. A build mode and a tool never go together. */
function openAnalysis(tool) {
  setBuildMode(null);
  showMessages([]);
  analysisTool = tool;
  clearAnalysis();
}

/** Closes the tool and takes its drawing off the board. */
function closeAnalysis() {
  if (analysisTool !== null) {
    analysisTool = null;
    clearAnalysis();
  }
}

/** Closed by hand (its button or Escape): in the initial phase the guided build mode returns. */
function leaveAnalysis() {
  const tool = analysisTool;
  const hadFocus = document.getElementById("analysis").contains(document.activeElement);
  closeAnalysis();
  buildMode = setupStep(); // null outside the initial phase
  refreshActions();
  if (hadFocus) {
    document.querySelector(`[data-tool="${tool}"]`).focus(); // the box that had it is gone
  }
}

/** Forgets the choice and the answer; the tool stays open. */
function clearAnalysis() {
  pickedVertices = [];
  forgetAnswer();
  renderAnalysis();
}

/** The drawing no longer answers what is chosen, and neither will a question on its way. */
function forgetAnswer() {
  analysisAnswer = null;
  analysisRequest += 1;
}

/** A click on the board while a tool is open; `id` is undefined off the intersections. */
function pickVertex(id) {
  if (id === undefined) {
    return;
  }
  showMessages([]);
  if (analysisTool === "path" && pickedVertices.length === 2) {
    pickedVertices = []; // a new question
  }
  pickedVertices = pickedVertices.includes(id)
    ? pickedVertices.filter((picked) => picked !== id)
    : [...pickedVertices, id];
  forgetAnswer();
  renderAnalysis();
  if (analysisTool === "path" && pickedVertices.length === 2) {
    askPath();
  }
}

/** The shortcut: the buildings of the player with the turn. */
function pickOwnBuildings() {
  pickedVertices = state.vertices.filter((vertex) => vertex.owner === state.current_player).map((vertex) => vertex.id);
  showMessages(pickedVertices.length === 0 ? [TEXTS.analysis.noBuildings] : []);
  forgetAnswer();
  renderAnalysis();
}

function askPath() {
  const [from, to] = pickedVertices;
  const { id, current_player: player } = state;
  ask(
    () => findPath(id, player, from, to),
    () => {
      pickedVertices = [from]; // another destination can be tried from the same origin
    },
  );
}

function askNetwork() {
  const { id } = state;
  const vertices = [...pickedVertices];
  showMessages([]);
  ask(() => minimumNetwork(id, vertices));
}

/** Sends a question and draws its answer, unless something else was asked or chosen meanwhile. */
async function ask(send, onError) {
  analysisRequest += 1;
  const request = analysisRequest;
  try {
    const answer = await send();
    if (request === analysisRequest) {
      analysisAnswer = answer;
      renderAnalysis();
      classMotion(".analysis-stroke", "is-drawing")(0); // motion.js: one edge after another
    }
  } catch (error) {
    if (request === analysisRequest) {
      showError(error);
      onError?.();
      renderAnalysis();
    }
  }
}

/**
 * The steps of the path, from origin to destination. The id of an edge is "u|v" in the order
 * the model fixed, so both orders are looked up; the web does not work it out. A step on a
 * road of the player is already built; the others are the roads still missing.
 */
function pathSegments(vertexIds) {
  const edges = new Map(state.edges.map((edge) => [edge.id, edge]));
  return vertexIds.slice(1).map((to, index) => {
    const from = vertexIds[index];
    const edge = edges.get(`${from}|${to}`) ?? edges.get(`${to}|${from}`);
    return { from, to, kind: edge.owner === state.current_player ? "own" : "missing" };
  });
}

/** Exactly the edges of the answer. */
function treeSegments(edgeIds) {
  const edges = new Map(state.edges.map((edge) => [edge.id, edge]));
  return edgeIds.map((id) => ({ from: edges.get(id).a, to: edges.get(id).b, kind: "tree" }));
}

/** What the board has to show for the tool in use, or null without one. */
function analysisDrawing() {
  if (analysisTool === null) {
    return null;
  }
  const drawing = { picked: pickedVertices, segments: [] };
  if (analysisAnswer !== null && analysisTool === "path") {
    drawing.segments = pathSegments(analysisAnswer.vertices);
  } else if (analysisAnswer !== null) {
    drawing.segments = treeSegments(analysisAnswer.edges);
    drawing.growFrom = pickedVertices[0]; // a tree has no order: it grows from the first choice
  }
  return drawing;
}

/** The sentence of the box: what to choose next, or the answer. */
function analysisText() {
  if (analysisTool === "path") {
    if (analysisAnswer !== null) {
      return TEXTS.analysis.roadsMissing(analysisAnswer.cost);
    }
    return pickedVertices.length === 0 ? TEXTS.analysis.pickStart : TEXTS.analysis.pickEnd;
  }
  return analysisAnswer !== null
    ? TEXTS.analysis.edges(analysisAnswer.cost)
    : TEXTS.analysis.picked(pickedVertices.length);
}

/** The tools only make sense in a real game with somebody to move. */
function renderToolButtons() {
  const canAsk = state !== SAMPLE_GAME && state.current_player !== null;
  for (const button of toolButtons()) {
    button.disabled = !canAsk;
    button.setAttribute("aria-pressed", String(button.dataset.tool === analysisTool));
  }
}

/** The buttons, the box of the panel and the layer of the board, from what is chosen. */
function renderAnalysis() {
  renderToolButtons();
  drawAnalysis(analysisDrawing());
  const box = document.getElementById("analysis");
  box.hidden = analysisTool === null;
  if (box.hidden) {
    return;
  }

  const isNetwork = analysisTool === "network";
  const algorithm = isNetwork ? TEXTS.analysis.network : TEXTS.analysis.byDijkstra;
  document.getElementById("analysis-text").textContent = analysisText();
  document.getElementById("analysis-algorithm").textContent = analysisAnswer === null ? "" : algorithm;
  document.getElementById("analysis-help").hidden = !isNetwork;
  document.getElementById("analysis-mine").hidden = !isNetwork;
  const compute = document.getElementById("analysis-compute");
  compute.hidden = !isNetwork;
  compute.disabled = pickedVertices.length < 2;
}
