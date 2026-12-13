/*
  The winner screen (B12): a layer over the board when the game is finished, with the winner,
  the final points of every player and a short fall of confetti. It can be closed to look at
  the final board. It decides nothing: the winner is the `winner` field of the state.

  render() (main.js) calls renderVictory() with every state.
*/

const CONFETTI_PIECES = 160;
const CONFETTI_MS = 3600;
const CONFETTI_DELAY_MS = 500; // the delay of the fade-in in styles.css: the last piece lands first
// Tokens of styles.css. Not the colours of the players: the confetti is only decoration.
const CONFETTI_COLORS = [
  "--color-amber", "--color-brick", "--color-wool", "--color-grain", "--color-foam", "--color-shallow-light",
];

let confettiFrame = null;

/** The texts of the two buttons, which do not change. */
function writeVictoryTexts() {
  document.getElementById("victory-close").textContent = TEXTS.victory.close;
  document.getElementById("victory-new").textContent = TEXTS.newGame;
}

/** Shows the screen if `game` is finished, and hides it if it is not. */
function renderVictory(game) {
  const layer = document.getElementById("victory");
  stopConfetti();
  layer.hidden = game.phase !== "finished";
  if (layer.hidden) {
    return;
  }

  const winner = game.winner;
  const head = document.getElementById("victory-head");
  head.className = winner === null ? "victory-head" : `victory-head player-${winner}`;
  document.getElementById("victory-mark").hidden = winner === null;
  document.getElementById("victory-title").textContent =
    winner === null ? TEXTS.phases.finished : TEXTS.winner(TEXTS.players[winner]);
  document
    .getElementById("victory-scores")
    .replaceChildren(...game.players.map((player) => drawScore(player, player.id === winner)));

  document.getElementById("victory-new").focus({ preventScroll: true });
  startConfetti();
}

/** One line of the final result: the plate of the player and the points. */
function drawScore(player, isWinner) {
  const item = htmlElement("li", `victory-score player-${player.id}`);
  item.classList.toggle("is-winner", isWinner);
  const name = htmlElement("span", "player-name");
  name.append(drawGlyph("icon-settlement", "plate-glyph"), TEXTS.players[player.id]);
  item.append(name, htmlElement("span", "victory-points", TEXTS.victory.points(player.victory_points)));
  return item;
}

function isVictoryOpen() {
  return !document.getElementById("victory").hidden;
}

/** Puts the screen away to look at the final board. `event` is the click, or none for Escape. */
function closeVictory(event) {
  stopConfetti();
  document.getElementById("victory").hidden = true;
  if (!(event?.detail > 0)) {
    document.getElementById("new-game-btn").focus(); // from the keyboard: not to lose the place
  }
}

/**
 * Confetti on the canvas of the screen, once. Each piece is placed by its time of fall, so
 * there is nothing to update between frames. With reduced motion there is none: the screen
 * only fades in (styles.css).
 */
function startConfetti() {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return;
  }
  const canvas = document.getElementById("confetti");
  const { width, height } = canvas.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const context = canvas.getContext("2d");
  context.setTransform(ratio, 0, 0, ratio, 0, 0);

  const style = getComputedStyle(document.documentElement);
  const colors = CONFETTI_COLORS.map((name) => style.getPropertyValue(name).trim());
  const pieces = Array.from({ length: CONFETTI_PIECES }, (_, index) => ({
    x: Math.random() * width,
    y: -10 - Math.random() * height * 0.7, // above the screen
    drift: (Math.random() - 0.5) * 60, // px per second, sideways
    fall: height * (0.35 + Math.random() * 0.35), // px per second
    size: 6 + Math.random() * 6,
    angle: Math.random() * Math.PI,
    spin: (Math.random() - 0.5) * 9,
    color: colors[index % colors.length],
  }));

  let start = null;
  const frame = (now) => {
    start ??= now + CONFETTI_DELAY_MS;
    const seconds = (now - start) / 1000;
    context.clearRect(0, 0, width, height);
    if (seconds * 1000 > CONFETTI_MS) {
      confettiFrame = null;
      return;
    }
    if (seconds > 0) {
      context.globalAlpha = Math.min(1, CONFETTI_MS / 1000 - seconds); // the last second fades
      for (const piece of pieces) {
        context.save();
        context.translate(
          piece.x + piece.drift * seconds + Math.sin(seconds * 3 + piece.angle) * 12,
          piece.y + piece.fall * seconds,
        );
        context.rotate(piece.angle + piece.spin * seconds);
        context.fillStyle = piece.color;
        context.fillRect(-piece.size / 2, -piece.size / 4, piece.size, piece.size / 2);
        context.restore();
      }
    }
    confettiFrame = requestAnimationFrame(frame);
  };
  confettiFrame = requestAnimationFrame(frame);
}

function stopConfetti() {
  if (confettiFrame !== null) {
    cancelAnimationFrame(confettiFrame);
    confettiFrame = null;
  }
  const canvas = document.getElementById("confetti");
  canvas.getContext("2d").clearRect(0, 0, canvas.width, canvas.height);
}
