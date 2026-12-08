/*
  Entry point: puts the texts on the page, draws the sample board, handles the
  "new game" button (B2) and places settlements by clicking vertices (B4).
*/

// The game on screen, as the API sent it. null while the sample board is shown.
let currentGame = null;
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

/** @param {number|null} playerId null once the initial phase is over. */
function showTurn(playerId) {
  const turn = document.getElementById("current-player");
  const isOver = playerId === null;
  turn.className = isOver ? "" : `player-${playerId}`; // colours the dot, see styles.css
  turn.textContent = isOver ? TEXTS.initialPhaseOver : TEXTS.turn(TEXTS.players[playerId]);
}

/** Keeps `game` as the current one and draws it. */
function showGame(game) {
  currentGame = game;
  renderBoard(game);
  showTurn(game.current_player);
}

async function startNewGame() {
  const button = document.getElementById("new-game-btn");
  button.disabled = true; // one request at a time
  showMessages([TEXTS.loading]);
  try {
    showGame(await createGame());
    showMessages([]);
  } catch (error) {
    showError(error);
  } finally {
    button.disabled = false;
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
    showMessages([TEXTS.initialPhaseOver]);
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
  renderBoard(SAMPLE_GAME);
  showMessages([TEXTS.sampleNotice]);
});
