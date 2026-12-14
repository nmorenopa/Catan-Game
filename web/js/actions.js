/*
  The action bar (B8): which of its buttons can be used and how they look.

  It decides nothing about the game. Enabling the buttons by phase and by the legal moves is
  only a help for the eyes: the server judges every move. main.js keeps the state and sends
  the moves; this file writes the buttons of #actions from what it is told.
*/

// The buttons that can be used in each `phase` of the state.
const ACTIONS_BY_PHASE = {
  setup: ["settlement", "road"],
  roll: ["roll"],
  build: ["settlement", "road", "city", "trade", "endTurn"],
  finished: [],
};

// These actions pick what a click on the board builds; the others are sent at once.
const BUILD_ACTIONS = ["settlement", "road", "city"];

/** The actions of a `phase`; none for a phase this page does not know. */
function availableActions(phase) {
  return Object.hasOwn(ACTIONS_BY_PHASE, phase) ? ACTIONS_BY_PHASE[phase] : [];
}

/** The texts of the buttons, which do not change during the game. */
function writeActionTexts() {
  document.getElementById("actions").setAttribute("aria-label", TEXTS.actionsLabel);
  for (const button of actionButtons()) {
    button.textContent = TEXTS.actions[button.dataset.action];
  }
}

/**
 * Draws the state of the bar.
 *
 * @param {object} bar
 * @param {string[]} bar.available the actions that can be used now
 * @param {string|null} bar.mode the build action that is selected
 * @param {string|null} bar.pending the action whose request is running
 * @param {string} bar.phase the phase, which changes the help of the build buttons
 * @param {Object<string, string>} bar.blocked why a build action has nothing to do now, by
 *   action. Its button looks off but stays focusable, so the reason can be read, and main.js
 *   shows it when the button is pressed.
 */
function renderActions({ available, mode, pending, phase, blocked }) {
  for (const button of actionButtons()) {
    const action = button.dataset.action;
    const isPending = action === pending;
    const reason = isPending ? undefined : blocked[action];
    // A pending button is not disabled: it keeps the keyboard focus, and main.js ignores it.
    button.disabled = !available.includes(action) && !isPending && reason === undefined;
    button.classList.toggle("is-loading", isPending);
    button.setAttribute("aria-busy", String(isPending));
    if (reason === undefined) {
      button.removeAttribute("aria-disabled");
    } else {
      button.setAttribute("aria-disabled", "true");
    }
    if (BUILD_ACTIONS.includes(action)) {
      button.setAttribute("aria-pressed", String(action === mode));
      // In the initial phase pieces cost nothing, so there the reason is enough.
      const cost = phase === "setup" ? TEXTS.freeInSetup : TEXTS.costs[action];
      button.title = reason === undefined ? cost : phase === "setup" ? reason : `${reason} ${cost}`;
    } else if (action === "trade") {
      button.title = reason ?? TEXTS.trade.rule;
    }
  }
  // styles.css adapts the board to the mode (in road mode the edges take the clicks).
  document.getElementById("board").dataset.mode = mode ?? "";
}

/** The buttons of the bar. */
function actionButtons() {
  return document.querySelectorAll("#actions [data-action]");
}
