/*
  Entry point (B2): puts the texts on the page, draws the sample board and handles the
  "new game" button. Clicks on vertices are B4.
*/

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

function showTurn(playerId) {
  const turn = document.getElementById("current-player");
  turn.className = `player-${playerId}`; // colours the dot, see styles.css
  turn.textContent = TEXTS.turn(TEXTS.players[playerId]);
}

async function startNewGame() {
  const button = document.getElementById("new-game-btn");
  button.disabled = true; // one request at a time
  showMessages([TEXTS.loading]);
  try {
    const game = await createGame();
    renderBoard(game);
    showTurn(game.current_player);
    showMessages([]);
  } catch (error) {
    // The board and the turn stay as they were.
    if (!(error instanceof ApiError)) {
      console.error(error);
    }
    showMessages(errorMessages(error.codes ?? ["UNKNOWN_ERROR"]), "message-error");
  } finally {
    button.disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  applyTexts();
  document.getElementById("new-game-btn").addEventListener("click", startNewGame);
  renderBoard(SAMPLE_GAME);
  showMessages([TEXTS.sampleNotice]);
});
