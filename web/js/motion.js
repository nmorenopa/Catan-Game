/*
  Motion (stage 4): what moves when a game state arrives.

  render() asks diffStates() what changed and hands the answer to animateChanges(), which puts
  a class on the elements that changed and on nothing else. CSS does the moving (the "Motion"
  section of styles.css); this file only decides who moves and when. Nothing here waits for an
  animation: the new state is already on the page, complete and clickable, and the animation
  plays on top of it.

  The page is drawn from scratch with every state, so a redraw in the middle of an animation
  would cut it short and make the element jump to its end. To avoid that, the animations still
  playing are started again on the new elements, already `elapsed` milliseconds in (the custom
  property --elapsed, which styles.css subtracts from every animation-delay), so they
  continue where they were instead of restarting or jumping.
*/

// No single animation lasts longer than 600 ms (styles.css): after this time none is still
// playing. A roll of the dice is the exception: its light on the tiles comes after the dice.
const MOTION_WINDOW_MS = 650;
const ROLL_WINDOW_MS = 1250;

// The classes styles.css animates. Each one lasts exactly as long as its animation.
const MOTION_CLASSES = [
  "is-new", "is-changed", "is-rising", "is-settling", "is-placed", "is-up", "is-down",
  "is-rolling", "is-lit", "is-drawing",
];

// The motions still playing, so a redraw in their middle can continue them: { run, startedAt }.
// A `run` that plays longer than MOTION_WINDOW_MS says so in its `window`.
let playing = [];

// The timer that takes `is-entering` off each container that holds it.
const entranceTimers = new Map();

/**
 * Starts the motion of what `changes` (the answer of diffStates) names, and continues the
 * ones that were already playing when the page was redrawn.
 */
function animateChanges(changes) {
  const now = performance.now();
  // A new game replaces everything on the page, so nothing from before can continue.
  playing = changes.isNewGame
    ? []
    : playing.filter((motion) => now - motion.startedAt < (motion.run.window ?? MOTION_WINDOW_MS));
  // A new roll: the motions of the one before are over. Left in the list they would take the
  // new dice first, and light the tiles of the old sum.
  if (changes.dice?.to) {
    playing = playing.filter((motion) => !motion.run.isRoll);
  }
  for (const run of motionsFor(changes)) {
    playing.push({ run, startedAt: now });
  }
  for (const motion of playing) {
    motion.run(now - motion.startedAt);
  }
}

/** The entrance of the board on its own, for the moment the loading screen leaves. */
function enterBoard() {
  const run = enterMotion("#board-layer");
  playing = [{ run, startedAt: performance.now() }];
  run(0);
}

/**
 * One function per thing that changed. Each finds its elements in the page when it runs, so
 * it can run again on a redrawn page, and takes the milliseconds that have already passed.
 */
function motionsFor(changes) {
  if (changes.isNewGame) {
    // The whole board is new: one entrance for all of it, not one motion per piece. While
    // the loading screen covers the page it waits: the screen plays it when it leaves.
    return document.body.classList.contains("is-booting") ? [] : [enterMotion("#board-layer")];
  }

  const motions = [];
  for (const building of changes.buildings) {
    motions.push(classMotion(`${byAttribute("data-vertex-id", building.id)} .piece`, "is-new"));
  }
  for (const road of changes.roads) {
    motions.push(classMotion(byAttribute("data-edge-id", road.id), "is-new"));
  }

  if (changes.turn !== null) {
    motions.push(classMotion("#turn-mark", "is-changed"));
    // The card that gets the turn rises, the one that loses it settles into the sheet.
    if (changes.turn.to !== null) {
      motions.push(classMotion(playerCard(changes.turn.to), "is-rising"));
    }
    if (changes.turn.from !== null) {
      motions.push(classMotion(playerCard(changes.turn.from), "is-settling"));
    }
  }
  if (changes.phase !== null) {
    motions.push(classMotion("#phase", "is-changed"));
  }
  if (changes.dice !== null && changes.dice.to !== null) {
    motions.push(...rollMotions(changes.dice.to));
  }
  if (changes.winner !== null && changes.winner.to !== null) {
    motions.push(classMotion("#winner", "is-new"));
  }

  for (const player of changes.players) {
    motions.push(...playerMotions(player));
  }
  return motions;
}

/**
 * A new roll: the two dice and their total, and the light on the hexes whose number is the
 * sum (none for a 7, which no hex has).
 */
function rollMotions([first, second]) {
  const lit = `#board-layer .tile${byAttribute("data-number", first + second)} .tile-glow`;
  return [
    classMotion("#dice .die", "is-rolling"),
    classMotion("#dice .dice-total", "is-rolling"),
    classMotion(lit, "is-lit"),
  ].map((run) => Object.assign(run, { isRoll: true, window: ROLL_WINDOW_MS }));
}

/** The motions of one player's card: points, resources and the longest-road badge. */
function playerMotions(player) {
  const card = playerCard(player.id);
  const motions = [];
  if (player.points !== null) {
    motions.push(classMotion(`${card} .player-points .stat-value`, "is-changed"));
    const { from, to } = player.points;
    // Only the pegs that are new: points from + 1 up to the new total, one after the other.
    if (Number.isInteger(from) && Number.isInteger(to) && to > from && from >= 0) {
      motions.push(classMotion(`${card} .slot:nth-child(n+${from + 1}):nth-child(-n+${to})`, "is-placed"));
    }
  }
  for (const [resource, { from, to }] of Object.entries(player.resources)) {
    const item = `${card} .resource${byAttribute("data-resource", resource)}`;
    motions.push(classMotion(`${item} .resource-count`, to > from ? "is-up" : "is-down"));
  }
  if (player.longestRoad !== null && player.longestRoad.to) {
    motions.push(classMotion(`${card} .badge`, "is-new"));
  }
  return motions;
}

/** The card of a player: the one with that `data-player-id`. */
function playerCard(playerId) {
  return `.player-card${byAttribute("data-player-id", playerId)}`;
}

/** A selector for `[attribute="value"]`, with the value escaped so any id is safe in it. */
function byAttribute(attribute, value) {
  return `[${attribute}="${CSS.escape(String(value))}"]`;
}

/**
 * Gives `className` to the elements `selector` finds, each one `elapsed` ms into its animation.
 * `--i` is the position among them, which styles.css uses to put the pegs one after another.
 */
function classMotion(selector, className) {
  return (elapsed) => {
    document.querySelectorAll(selector).forEach((element, index) => {
      // Not what is hidden (the emblem of a finished game has no turn): it could not play, so
      // it would keep the class until it is shown again. And an element the page did not
      // redraw (the turn emblem, the phase) still has the class while its animation plays:
      // it continues by itself.
      if (element.closest("[hidden]") === null && !element.classList.contains(className)) {
        element.style.setProperty("--elapsed", `${Math.round(elapsed)}ms`);
        element.style.setProperty("--i", String(index));
        element.classList.add(className);
      }
    });
  };
}

/**
 * The entrance of a container whose children are drawn again with each state (the board).
 * The class stays for the whole window, and --elapsed is renewed every time, so the new
 * children continue the entrance instead of starting it over.
 */
function enterMotion(selector) {
  return (elapsed) => {
    const container = document.querySelector(selector);
    if (container === null) {
      return;
    }
    container.style.setProperty("--elapsed", `${Math.round(elapsed)}ms`);
    container.classList.add("is-entering");
    clearTimeout(entranceTimers.get(container));
    entranceTimers.set(
      container,
      setTimeout(() => {
        container.classList.remove("is-entering");
        container.style.removeProperty("--elapsed");
      }, Math.max(MOTION_WINDOW_MS - elapsed, 0)),
    );
  };
}

// When an animation ends, its class goes with it and the element is exactly as it was drawn.
document.addEventListener("animationend", (event) => {
  const element = event.target;
  if (element instanceof Element && MOTION_CLASSES.some((className) => element.classList.contains(className))) {
    element.classList.remove(...MOTION_CLASSES);
    element.style.removeProperty("--elapsed");
    element.style.removeProperty("--i");
  }
});
