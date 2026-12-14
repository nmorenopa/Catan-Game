/*
  Entry point: puts the texts on the page, draws the sample game, and plays a game against
  the API (B2, B4, B8). Every move takes the same path: ask api.js, replace the state with the
  answer and render() it; if the server says no, show why and leave the state as it was.
  After each new state it asks what the player with the turn can build (B9).
  It also opens the trade with the bank and starts new games (B12), and keeps the analysis
  tools (B11, analysis.js) apart from the build modes.
  Then it tells the loading screen (loader.js) that the first board is there.
*/

// The one piece of game state: the game on screen, exactly as the API sent it. Until the
// player creates one, it is the sample game, which takes no moves.
let state = SAMPLE_GAME;

// What is not part of the game: the build action picked in the bar, and the action whose
// request is running (only one move is sent at a time).
let buildMode = null;
let pendingAction = null;

// The answer of GET /legal-moves for the state on screen. It is null when there is nothing to
// go by (the sample board, a finished game, a request that is still on its way or one that
// failed); without it the server judges every click, as before.
let legalMoves = null;
let legalPending = false;
let legalRequest = 0; // the number of the last request: only its answer counts

// The list of GET /legal-moves of each build action.
const LEGAL_LIST = { settlement: "settlements", road: "roads", city: "cities" };

function applyTexts() {
  document.title = TEXTS.title;
  document.querySelector(".app-title").textContent = TEXTS.title;
  document.getElementById("new-game-btn").textContent = TEXTS.newGame;
  document.getElementById("board").setAttribute("aria-label", TEXTS.boardLabel);
  writeActionTexts();
  writeVictoryTexts();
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
 * The only place that draws a game state: the board, the panel, the winner screen and the
 * action bar, always together. They are drawn complete and at once; then only what differs
 * from `previous` gets a motion.
 */
function render(game, previous = null) {
  renderBoard(game);
  renderPanel(game);
  renderVictory(game);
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
  closeAnalysis(); // its answer was about the board before
  const previous = state;
  state = next;
  legalMoves = null; // the lists of the state before say nothing about this one
  render(state, previous);
  loadLegalMoves();
}

/**
 * Asks what the player with the turn can build in the state on screen. Answers can come back
 * out of order: only the one to the last request is used.
 */
async function loadLegalMoves() {
  const request = ++legalRequest;
  legalPending = false;
  if (state === SAMPLE_GAME || state.phase === "finished" || state.current_player === null) {
    return;
  }
  legalPending = true;
  try {
    const moves = await getLegalMoves(state.id, state.current_player);
    if (request === legalRequest) {
      useLegalMoves(moves);
    }
  } catch (error) {
    if (request === legalRequest) {
      legalPending = false;
      showError(error);
    }
  }
}

/** Takes the lists that arrived. In the initial phase they also pick the piece to place. */
function useLegalMoves(moves) {
  legalMoves = moves;
  legalPending = false;
  const step = setupStep();
  if (step !== null) {
    if (!isAnalyzing()) {
      buildMode = step;
    }
    renderSetupGuide(setupGuide(step));
  }
  refreshActions();
}

/**
 * What the initial phase asks for now, "settlement" or "road": the one that has legal moves
 * (the game offers the free vertices first, and then the edges at the new settlement).
 */
function setupStep() {
  if (state.phase !== "setup" || legalMoves === null) {
    return null;
  }
  return ["settlement", "road"].find((action) => legalMoves[LEGAL_LIST[action]].length > 0) ?? null;
}

/** "Jugador 1: pon tu poblado", for the step of the initial phase. */
function setupGuide(step) {
  return TEXTS.setupGuide[step](TEXTS.players[state.current_player]);
}

/** The cards of the player with the turn. */
function currentResources() {
  return state.players.find((player) => player.id === state.current_player)?.resources ?? {};
}

/** Why each action of the turn has nothing to do right now; the ones that do are left out. */
function blockedActions() {
  const blocked = {};
  if (state === SAMPLE_GAME || state.current_player === null) {
    return blocked;
  }
  const step = setupStep();
  for (const action of BUILD_ACTIONS) {
    if (state.phase === "roll") {
      blocked[action] = TEXTS.rollFirst;
    } else if (legalMoves !== null && legalMoves[LEGAL_LIST[action]].length === 0) {
      blocked[action] = step === null ? TEXTS.noLegalMove : setupGuide(step);
    }
  }
  if (state.phase === "roll") {
    blocked.trade = TEXTS.rollFirst;
  } else if (state.phase === "build" && tradeableResources(currentResources()).length === 0) {
    blocked.trade = TEXTS.trade.needCards;
  }
  return blocked;
}

/**
 * Draws the action bar and, on the board, where the selected piece can go. A build mode that
 * can no longer be used is dropped.
 */
function refreshActions() {
  const available = state === SAMPLE_GAME ? [] : availableActions(state.phase);
  const blocked = blockedActions();
  if (!available.includes(buildMode) || Object.hasOwn(blocked, buildMode)) {
    buildMode = null;
  }
  renderActions({ available, mode: buildMode, pending: pendingAction, phase: state.phase, blocked });
  renderToolButtons();
  const isMarking = buildMode !== null && legalMoves !== null;
  markLegalMoves(buildMode, isMarking ? legalMoves[LEGAL_LIST[buildMode]] : null);
}

/** Selects a build mode, or none with null. A notice about picking one is now old. */
function setBuildMode(mode) {
  if (mode !== null) {
    closeAnalysis();
  }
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

/** A click on a button of the bar: roll and end turn are sent, trade asks first, the rest toggle a mode. */
function handleActionClick(event) {
  const button = event.target.closest("[data-action]");
  if (button === null) {
    return;
  }
  const action = button.dataset.action;
  if (button.getAttribute("aria-disabled") === "true") {
    showMessages([button.title]); // why it has nothing to do
    return;
  }
  if (BUILD_ACTIONS.includes(action)) {
    setBuildMode(buildMode === action ? null : action);
    return;
  }
  setBuildMode(null);
  if (action === "trade") {
    openTrade(currentResources(), button, sendTrade);
  } else {
    runAction(action, action === "roll" ? rollDice : endTurn);
  }
}

/** Sends the trade picked in the dialog. */
function sendTrade(give, get) {
  runAction("trade", (gameId, player) => tradeWithBank(gameId, player, give, get));
}

/**
 * The only click listener of the board. It is on the <svg>, which renderBoard() never
 * replaces, so it keeps working after every redraw (event delegation). With a mode, a click
 * on a legal vertex or edge builds there; a click anywhere else only shows a short notice.
 */
function handleBoardClick(event) {
  if (isAnalyzing()) {
    pickVertex(event.target.closest("[data-vertex-id]")?.dataset.vertexId);
    return;
  }
  if (state === SAMPLE_GAME) {
    showMessages([TEXTS.createGameFirst]);
    return;
  }
  if (state.current_player === null) {
    showMessages([TEXTS.errors.GAME_OVER]); // nobody has the turn: the game is over
    return;
  }
  if (legalPending) {
    return; // a few milliseconds after a move: the lists of this state are not here yet
  }
  if (buildMode === null) {
    showMessages([state.phase === "roll" ? TEXTS.rollFirst : TEXTS.chooseAction]);
    return;
  }

  const id =
    buildMode === "road"
      ? event.target.closest("[data-edge-id]")?.dataset.edgeId
      : event.target.closest("[data-vertex-id]")?.dataset.vertexId;
  if (legalMoves !== null && !legalMoves[LEGAL_LIST[buildMode]].includes(id)) {
    showMessages([TEXTS.notLegal[buildMode]]);
    return;
  }
  if (id === undefined) {
    return;
  }
  const build = { settlement: placeSettlement, road: placeRoad, city: upgradeToCity }[buildMode];
  runAction(buildMode, (gameId, player) => build(gameId, player, id));
}

/** Marks a button as busy while its request runs, or ready again. */
function setButtonBusy(button, busy) {
  button.disabled = busy;
  button.classList.toggle("is-loading", busy);
  button.setAttribute("aria-busy", String(busy));
}

/** A new game, from the button of the panel or from the one of the winner screen. */
async function startNewGame(event) {
  // Pressed from the keyboard on the winner screen (a mouse click has a detail of 1 or more).
  const needsFocus = event.currentTarget.id === "victory-new" && event.detail === 0;
  const panelButton = document.getElementById("new-game-btn");
  const buttons = [panelButton, document.getElementById("victory-new")];
  buttons.forEach((button) => setButtonBusy(button, true));
  showMessages([TEXTS.loading]);
  try {
    const game = await createGame();
    buildMode = null;
    setState(game);
    showMessages([]);
  } catch (error) {
    showError(error);
  } finally {
    buttons.forEach((button) => setButtonBusy(button, false));
    if (needsFocus) {
      panelButton.focus(); // the button that was pressed left with the winner screen
    }
  }
}

document.addEventListener("DOMContentLoaded", () => {
  applyTexts();
  initTrade();
  initAnalysis();
  document.getElementById("new-game-btn").addEventListener("click", startNewGame);
  document.getElementById("victory-new").addEventListener("click", startNewGame);
  document.getElementById("victory-close").addEventListener("click", closeVictory);
  document.getElementById("actions").addEventListener("click", handleActionClick);
  document.getElementById("board").addEventListener("click", handleBoardClick);
  document.addEventListener("keydown", (event) => {
    // The trade dialog closes itself with Escape.
    if (event.key !== "Escape" || document.getElementById("trade").open) {
      return;
    }
    if (isVictoryOpen()) {
      closeVictory();
    } else if (isAnalyzing()) {
      leaveAnalysis();
    } else if (buildMode !== null) {
      setBuildMode(null);
    }
  });
  render(state);
  showMessages([TEXTS.sampleNotice]);
  // The loading screen waits for this first board; when it leaves, the board makes its entrance.
  window.appLoader?.initialStateReady(enterBoard);
});
