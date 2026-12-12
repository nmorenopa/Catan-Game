/*
  Side panel (B7): the winner, the turn, the phase, the dice and one card per player.

  renderPanel(game) writes them from a game state (the JSON contract). A field that the
  state does not have, like the ones of the old API shape (no phase, dice or resources),
  is simply not shown. Every text comes from texts.js.
*/

// The order of the resources in a card: the one of the JSON contract.
const RESOURCE_ORDER = ["brick", "lumber", "wool", "grain", "ore"];

/** Redraws the whole panel from `game`. */
function renderPanel(game) {
  renderWinner(game);
  renderTurn(game.current_player);
  renderGameInfo(game);
  renderPlayers(game);
}

/** The winner message, or "Partida terminada" if the game is over and nobody is named. */
function renderWinner(game) {
  const banner = document.getElementById("winner");
  const winner = game.winner ?? null;
  const isOver = winner !== null || game.phase === "finished";
  banner.hidden = !isOver;
  banner.className = winner === null ? "winner" : `winner player-${winner}`;
  if (!isOver) {
    banner.textContent = "";
  } else {
    banner.textContent = winner === null ? TEXTS.phases.finished : TEXTS.winner(TEXTS.players[winner]);
  }
}

/** @param {number|null|undefined} playerId null when nobody has the turn: the strip stays empty. */
function renderTurn(playerId) {
  const turn = document.getElementById("current-player");
  const hasTurn = playerId !== null && playerId !== undefined;
  turn.className = hasTurn ? `player-${playerId}` : ""; // colours the dot, see styles.css
  turn.textContent = hasTurn ? TEXTS.turn(TEXTS.players[playerId]) : "";
}

/** The current phase and the result of the dice; each one only if the state has it. */
function renderGameInfo(game) {
  const phase = document.getElementById("phase");
  const dice = document.getElementById("dice");

  const hasPhase = Object.hasOwn(TEXTS.phases, game.phase);
  phase.hidden = !hasPhase;
  phase.textContent = hasPhase ? TEXTS.phases[game.phase] : "";

  const hasDice = Array.isArray(game.dice) && game.dice.length === 2;
  dice.hidden = !hasDice;
  dice.replaceChildren(
    ...(hasDice
      ? [
          htmlElement("span", "dice-label", TEXTS.dice),
          htmlElement("span", "dice-result", TEXTS.diceRoll(...game.dice)),
        ]
      : []),
  );

  document.getElementById("game-info").hidden = !hasPhase && !hasDice;
}

function renderPlayers(game) {
  const cards = (game.players ?? []).map((player) => drawPlayerCard(player, game.current_player));
  document.getElementById("players").replaceChildren(...cards);
}

/** One player: name, points, longest road and resources. The player with the turn stands out. */
function drawPlayerCard(player, currentPlayer) {
  const card = htmlElement("section", `player-card player-${player.id}`); // colours the card
  if (player.id === currentPlayer) {
    card.classList.add("current");
    card.setAttribute("aria-current", "true");
  }

  const head = htmlElement("header", "player-head");
  head.append(htmlElement("h2", "player-name", TEXTS.players[player.id]));
  if (Number.isInteger(player.victory_points)) {
    head.append(stat("player-points", TEXTS.victoryPoints, String(player.victory_points)));
  }
  card.append(head);

  // longest_road is a boolean (true = holds it) or a number (the length of the road).
  if (player.longest_road === true) {
    card.append(stat("player-road", TEXTS.longestRoad, "✓"));
  } else if (Number.isFinite(player.longest_road)) {
    card.append(stat("player-road", TEXTS.longestRoad, String(player.longest_road)));
  }

  if (player.resources) {
    card.append(drawResources(player.resources));
  }
  return card;
}

function drawResources(resources) {
  const list = htmlElement("ul", "resource-list");
  list.setAttribute("aria-label", TEXTS.resourcesTitle);
  for (const resource of RESOURCE_ORDER) {
    if (!Number.isInteger(resources[resource])) {
      continue;
    }
    const item = htmlElement("li", "resource");
    item.style.setProperty("--resource-color", `var(--color-${resource})`);
    item.append(
      htmlElement("span", "resource-name", TEXTS.resources[resource]),
      htmlElement("span", "resource-count", String(resources[resource])),
    );
    list.append(item);
  }
  return list;
}

/** A label with its value, like "Puntos de victoria 6". */
function stat(className, label, value) {
  const element = htmlElement("p", className);
  element.append(htmlElement("span", "stat-label", label), htmlElement("span", "stat-value", value));
  return element;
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
