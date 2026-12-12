/*
  Side panel (B7): the winner, the turn and phase, the dice and one card per player.

  renderPanel(game) writes them from a game state (the JSON contract). A field that the
  state does not have, like the ones of the old API shape (no phase, dice or resources),
  is simply not shown. Every text comes from texts.js; the art (emblem, road, dice and
  resource icons) comes from the sprite in index.html, through svgElement() and
  useElement() of board.js.
*/

// The order of the resources in a card: the one of the JSON contract.
const RESOURCE_ORDER = ["brick", "lumber", "wool", "grain", "ore"];

// The points that win the game, which is the length of the row of pegs. It is the same
// number as WINNING_POINTS in game/scoring.py. The API does not send it, so the web only
// prints it: who won is always the `winner` field of the state, never a comparison here.
const WINNING_POINTS = 10;

/** Redraws the whole panel from `game`. */
function renderPanel(game) {
  renderWinner(game);
  renderTurn(game);
  renderDice(game.dice);
  renderPlayers(game);
}

/** The winner message, or the text of the finished phase if the game is over and nobody is named. */
function renderWinner(game) {
  const banner = document.getElementById("winner");
  const winner = game.winner ?? null;
  const isOver = winner !== null || game.phase === "finished";
  banner.hidden = !isOver;
  banner.className = winner === null ? "winner" : `winner player-${winner}`; // colours the emblem
  document.getElementById("winner-mark").hidden = winner === null;
  document.getElementById("winner-text").textContent = !isOver
    ? ""
    : winner === null
      ? TEXTS.phases.finished
      : TEXTS.winner(TEXTS.players[winner]);
}

/**
 * The turn strip: the player who moves, with the emblem of their colour, and the phase.
 * Each part only shows if the state has it; with nothing to say the strip is hidden.
 */
function renderTurn(game) {
  const playerId = game.current_player;
  const hasTurn = playerId !== null && playerId !== undefined;
  // A finished game is already said by the banner, with or without a winner.
  const hasPhase = Object.hasOwn(TEXTS.phases, game.phase) && game.phase !== "finished";

  const turn = document.getElementById("turn");
  turn.hidden = !hasTurn && !hasPhase;
  turn.classList.toggle("has-turn", hasTurn);

  const mark = document.getElementById("turn-mark");
  mark.hidden = !hasTurn;
  mark.className = hasTurn ? `plate-mark player-${playerId}` : "plate-mark"; // colours the plate

  const player = document.getElementById("current-player");
  player.hidden = !hasTurn;
  player.textContent = hasTurn ? TEXTS.turn(TEXTS.players[playerId]) : "";

  const phase = document.getElementById("phase");
  phase.hidden = !hasPhase;
  phase.textContent = hasPhase ? TEXTS.phases[game.phase] : "";
}

/** The two dice as faces with their pips, and the total. Only if the state has the dice. */
function renderDice(dice) {
  const element = document.getElementById("dice");
  const hasDice = Array.isArray(dice) && dice.length === 2;
  element.hidden = !hasDice;
  if (!hasDice) {
    element.replaceChildren();
    return;
  }

  const [first, second] = dice;
  const roll = TEXTS.diceRoll(first, second);
  const label = htmlElement("span", "dice-label", TEXTS.dice);
  if (!dice.every(isDieFace)) {
    // A value the faces cannot draw: say it with the text alone.
    element.replaceChildren(label, htmlElement("span", "dice-result", roll));
    return;
  }

  // The faces and the total are for the eyes; screen readers get the roll as one sentence.
  const faces = htmlElement("span", "dice-faces");
  faces.setAttribute("aria-hidden", "true");
  faces.append(drawGlyph(`die-${first}`, "die"), drawGlyph(`die-${second}`, "die"));
  const total = htmlElement("span", "dice-total", TEXTS.diceTotal(first + second));
  total.setAttribute("aria-hidden", "true");
  element.replaceChildren(label, faces, total, htmlElement("span", "visually-hidden", roll));
}

/** True for the values that a six-sided die can show. */
function isDieFace(value) {
  return Number.isInteger(value) && value >= 1 && value <= 6;
}

function renderPlayers(game) {
  const cards = (game.players ?? []).map((player) => drawPlayerCard(player, game.current_player));
  document.getElementById("players").replaceChildren(...cards);
}

/**
 * One player: a plate in their colour, points and a row of pegs, the longest-road badge
 * and the resources as cards. The player with the turn stands out (styles.css).
 */
function drawPlayerCard(player, currentPlayer) {
  const card = htmlElement("section", `player-card player-${player.id}`); // colours plate and pegs
  card.dataset.playerId = String(player.id);
  if (player.id === currentPlayer) {
    card.classList.add("current");
    card.setAttribute("aria-current", "true");
  }

  const head = htmlElement("header", "player-head");
  const name = htmlElement("h2", "player-name");
  name.append(drawGlyph("icon-settlement", "plate-glyph"), TEXTS.players[player.id] ?? "");
  head.append(name);
  const hasPoints = Number.isInteger(player.victory_points);
  if (hasPoints) {
    head.append(stat("player-points", TEXTS.victoryPoints, String(player.victory_points)));
  }
  card.append(head);

  if (hasPoints) {
    card.append(drawVictoryTrack(player.victory_points));
  }
  const road = drawLongestRoad(player.longest_road);
  if (road !== null) {
    card.append(road);
  }
  if (player.resources) {
    card.append(drawResources(player.resources));
  }
  return card;
}

/** One peg per point, up to the goal. The row has no track behind it: empty slots are rings. */
function drawVictoryTrack(points) {
  const track = htmlElement("div", "victory-track");
  track.setAttribute("role", "img");
  track.setAttribute("aria-label", TEXTS.victoryProgress(points, WINNING_POINTS));
  const filled = Math.min(Math.max(points, 0), WINNING_POINTS);
  for (let slot = 1; slot <= WINNING_POINTS; slot++) {
    track.append(htmlElement("span", slot <= filled ? "slot is-filled" : "slot"));
  }
  return track;
}

/**
 * The longest-road badge. longest_road is a boolean (true = holds it, so the badge) or a
 * number (the length of the road, so an outlined tag with it); anything else shows nothing.
 */
function drawLongestRoad(longestRoad) {
  const holdsIt = longestRoad === true;
  if (!holdsIt && !Number.isFinite(longestRoad)) {
    return null;
  }
  const badge = htmlElement("p", holdsIt ? "badge" : "badge is-length");
  badge.append(drawGlyph("icon-road", "badge-icon"), htmlElement("span", "badge-label", TEXTS.longestRoad));
  if (!holdsIt) {
    badge.append(" ", htmlElement("span", "badge-value", String(longestRoad))); // the space is for screen readers
  }
  return badge;
}

/** The resources of a player as small cards: the icon of the resource and the amount. */
function drawResources(resources) {
  const list = htmlElement("ul", "resource-list");
  list.setAttribute("aria-label", TEXTS.resourcesTitle);
  for (const resource of RESOURCE_ORDER) {
    const amount = resources[resource];
    if (!Number.isInteger(amount)) {
      continue;
    }
    const name = TEXTS.resources[resource];
    const item = htmlElement("li", amount === 0 ? "resource is-empty" : "resource");
    item.dataset.resource = resource;
    item.style.setProperty("--face", `var(--color-${resource})`);

    // The name is a tooltip for the eyes (the icon is the label) and plain text for screen readers.
    const face = htmlElement("span", "resource-face");
    face.title = name;
    face.setAttribute("aria-hidden", "true");
    face.append(drawGlyph(`icon-${resource}`, "resource-icon"));
    item.append(face, htmlElement("span", "visually-hidden", name), htmlElement("span", "resource-count", String(amount)));
    list.append(item);
  }
  return list;
}

/** A label with its value, like "Puntos de victoria 6". */
function stat(className, label, value) {
  const element = htmlElement("p", className);
  element.append(htmlElement("span", "stat-label", label), " ", htmlElement("span", "stat-value", value)); // the space is for screen readers
  return element;
}

/** An <svg> that draws one symbol of the sprite in index.html. Decoration: screen readers skip it. */
function drawGlyph(symbolId, className) {
  const glyph = svgElement("svg", { class: className, viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false" });
  glyph.append(useElement(symbolId, {}));
  return glyph;
}

/** Creates an HTML element with a class and optional text (never HTML: textContent only). */
function htmlElement(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  if (text !== undefined) {
    element.textContent = text;
  }
  return element;
}
