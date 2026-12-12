/*
  Entry point: puts the texts on the page, draws the sample game with render(), handles
  the "new game" button (B2) and places settlements by clicking vertices (B4). Then it tells
  the loading screen (loader.js) that the first board is there.
*/

// The game on screen, as the API sent it. null while the sample board is shown.
let currentGame = null;
// The state render() drew last, to tell what changed in the next one. null before the first.
let shownGame = null;
// True while a settlement request is running, so a double click sends only one.
let isPlacing = false;

function applyTexts() {
  document.title = TEXTS.title;
  document.querySelector(".app-title").textContent = TEXTS.title;
  document.getElementById("new-game-btn").textContent = TEXTS.newGame;
  document.getElementById("board").setAttribute("aria-label", TEXTS.boardLabel);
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
 * The only place that draws a game state: the board and the panel, always together. Both are
 * drawn complete and at once; then only what differs from the previous state gets a motion.
 */
function render(state) {
  renderBoard(state);
  renderPanel(state);
  const previous = shownGame;
  shownGame = state;
  try {
    animateChanges(diffStates(previous, state));
  } catch (error) {
    // Motion is decoration: if it fails, the game goes on.
    console.error(error);
  }
}

/** Keeps `game` as the current one and draws it. */
function showGame(game) {
  currentGame = game;
  render(game);
}

/**
 * Marks the button as busy while a request runs, or ready again. `disabled` keeps it to
 * one request at a time; the class and aria-busy are what styles.css and screen readers use.
 */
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
    showGame(await createGame());
    showMessages([]);
  } catch (error) {
    showError(error);
  } finally {
    setButtonBusy(button, false);
  }
}

/**
 * The only click listener of the board. It is on the <svg>, which renderBoard() never
 * replaces, so it keeps working after every redraw (event delegation).
 */
async function handleBoardClick(event) {
  const vertex = event.target.closest(".vertex");
  if (vertex === null || isPlacing) {
    return;
  }
  if (currentGame === null) {
    showMessages([TEXTS.createGameFirst]);
    return;
  }
  if (currentGame.current_player === null) {
    // Nobody has the turn: the game is over, or (old API shape, no `phase`) the initial phase is.
    showMessages([currentGame.phase === "finished" ? TEXTS.errors.GAME_OVER : TEXTS.noActiveTurn]);
    return;
  }

  const game = currentGame;
  isPlacing = true;
  try {
    const updated = await placeSettlement(game.id, game.current_player, vertex.dataset.vertexId);
    // A new game may have been created while waiting: then this answer is old.
    if (currentGame === game) {
      showGame(updated);
      showMessages([]);
    }
  } catch (error) {
    if (currentGame === game) {
      showError(error);
    }
  } finally {
    isPlacing = false;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  applyTexts();
  document.getElementById("new-game-btn").addEventListener("click", startNewGame);
  document.getElementById("board").addEventListener("click", handleBoardClick);
  render(SAMPLE_GAME);
  showMessages([TEXTS.sampleNotice]);
  // The loading screen waits for this first board; when it leaves, the board makes its entrance.
  window.appLoader?.initialStateReady(enterBoard);
});
