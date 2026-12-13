/*
  Entry point: puts the texts on the page, draws the sample game, and plays a game against
  the API (B2, B4, B8). Every move takes the same path: ask api.js, replace the state with the
  answer and render() it; if the server says no, show why and leave the state as it was.
  Then it tells the loading screen (loader.js) that the first board is there.
*/

// The one piece of game state: the game on screen, exactly as the API sent it. Until the
// player creates one, it is the sample game, which takes no moves.
let state = SAMPLE_GAME;

// What is not part of the game: the build action picked in the bar, and the action whose
// request is running (only one move is sent at a time).
let buildMode = null;
let pendingAction = null;

function applyTexts() {
  document.title = TEXTS.title;
  document.querySelector(".app-title").textContent = TEXTS.title;
  document.getElementById("new-game-btn").textContent = TEXTS.newGame;
  document.getElementById("board").setAttribute("aria-label", TEXTS.boardLabel);
  writeActionTexts();
}

/** Replaces the content of #messages with one paragraph per text. */
function showMessages(texts, className = "message") {
  const paragraphs = texts.map((text) => {
    const paragraph = document.createElement("p");
    paragraph.className = className;
    paragraph.textContent = text;
    return paragraph;
  });
  document.getElementById("messages").replaceChildren(...paragraphs);
}

/** Shows one Spanish message per error code. The board and the turn stay as they were. */
function showError(error) {
  if (!(error instanceof ApiError)) {
    console.error(error);
  }
  showMessages(errorMessages(error.codes ?? ["UNKNOWN_ERROR"]), "message-error");
}

/**
 * The only place that draws a game state: the board, the panel and the action bar, always
 * together. They are drawn complete and at once; then only what differs from `previous`
 * gets a motion.
 */
function render(game, previous = null) {
  renderBoard(game);
  renderPanel(game);
  refreshActions();
  try {
    animateChanges(diffStates(previous, game));
  } catch (error) {
    // Motion is decoration: if it fails, the game goes on.
    console.error(error);
  }
}

/** Replaces the state with `next`, the answer of the API, and draws it. */
function setState(next) {
  const previous = state;
  state = next;
  render(state, previous);
}

/** Draws the action bar. A build mode that can no longer be used is dropped. */
function refreshActions() {
  const available = state === SAMPLE_GAME ? [] : availableActions(state.phase);
  if (!available.includes(buildMode)) {
    buildMode = null;
  }
  renderActions({ available, mode: buildMode, pending: pendingAction, phase: state.phase });
}

/** Selects a build mode, or none with null. A notice about picking one is now old. */
function setBuildMode(mode) {
  buildMode = mode;
  document.querySelectorAll("#messages .message").forEach((notice) => notice.remove());
  refreshActions();
}

/**
 * The one path of every move. `send` gets the game id and the current player, who is always
 * the one that acts, and resolves with the new state. While a move is on its way, others are
 * ignored; the rest of the page keeps working.
 */
async function runAction(action, send) {
  if (pendingAction !== null) {
    return;
  }
  const game = state;
  pendingAction = action;
  refreshActions();
  try {
    const next = await send(game.id, game.current_player);
    // A new game may have been created while waiting: then this answer is old.
    if (state === game) {
      if (buildMode === action) {
        buildMode = null; // built: the mode ends
      }
      pendingAction = null;
      setState(next);
      showMessages([]);
    }
  } catch (error) {
    if (state === game) {
      showError(error);
    }
  } finally {
    pendingAction = null;
    refreshActions();
  }
}

/** A click on a button of the bar: roll and end turn are sent; the others toggle a mode. */
function handleActionClick(event) {
  const action = event.target.closest("[data-action]")?.dataset.action;
  if (action === undefined) {
    return;
  }
  if (BUILD_ACTIONS.includes(action)) {
    setBuildMode(buildMode === action ? null : action);
  } else if (action === "roll") {
    setBuildMode(null);
    runAction(action, rollDice);
  } else {
    setBuildMode(null);
    runAction(action, endTurn);
  }
}

/**
 * The only click listener of the board. It is on the <svg>, which renderBoard() never
 * replaces, so it keeps working after every redraw (event delegation). With a mode, a click
 * on a vertex or an edge builds there; a click elsewhere on the board does nothing.
 */
function handleBoardClick(event) {
  if (state === SAMPLE_GAME) {
    showMessages([TEXTS.createGameFirst]);
    return;
  }
  if (state.current_player === null) {
    showMessages([TEXTS.errors.GAME_OVER]); // nobody has the turn: the game is over
    return;
  }
  if (buildMode === null) {
    showMessages([TEXTS.chooseAction]);
    return;
  }

  if (buildMode === "road") {
    const edgeId = event.target.closest("[data-edge-id]")?.dataset.edgeId;
    if (edgeId !== undefined) {
      runAction(buildMode, (gameId, player) => placeRoad(gameId, player, edgeId));
    }
    return;
  }
  const vertexId = event.target.closest("[data-vertex-id]")?.dataset.vertexId;
  if (vertexId !== undefined) {
    const build = buildMode === "city" ? upgradeToCity : placeSettlement;
    runAction(buildMode, (gameId, player) => build(gameId, player, vertexId));
  }
}

/** Marks a button as busy while its request runs, or ready again. */
function setButtonBusy(button, busy) {
  button.disabled = busy;
  button.classList.toggle("is-loading", busy);
  button.setAttribute("aria-busy", String(busy));
}

async function startNewGame() {
  const button = document.getElementById("new-game-btn");
  setButtonBusy(button, true);
  showMessages([TEXTS.loading]);
  try {
    const game = await createGame();
    buildMode = null;
    setState(game);
    showMessages([]);
  } catch (error) {
    showError(error);
  } finally {
    setButtonBusy(button, false);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  applyTexts();
  document.getElementById("new-game-btn").addEventListener("click", startNewGame);
  document.getElementById("actions").addEventListener("click", handleActionClick);
  document.getElementById("board").addEventListener("click", handleBoardClick);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && buildMode !== null) {
      setBuildMode(null);
    }
  });
  render(state);
  showMessages([TEXTS.sampleNotice]);
  // The loading screen waits for this first board; when it leaves, the board makes its entrance.
  window.appLoader?.initialStateReady(enterBoard);
});
