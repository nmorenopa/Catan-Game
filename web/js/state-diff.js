/*
  What changed between two game states (the JSON contract), found by id (stage 4).

  render() asks diffStates(previous, next) before every redraw, and motion.js animates only
  what it names: a new piece, another turn, a number that went up. The board is drawn from
  scratch for each state, so without this comparison everything would look new every time.

  The function is pure: it reads the two states and returns a new object; it touches neither
  the page nor its arguments. A field that a state does not have (the old API shape) is
  "nothing to compare", never a change.
*/

/**
 * Compares two game states and says what changed. It applies set difference: what `next`
 * has and `previous` does not, with the ids of vertices, edges and players as the keys.
 *
 * `isNewGame` is true when there is no previous state or it is another game (another `id`).
 * Then everything is new, so the lists stay empty on purpose: the caller plays one "new game"
 * motion for the whole board instead of one per piece.
 *
 * @param {object|null} previous the state on screen, or null the first time
 * @param {object} next the state that arrives
 * @returns {{
 *   isNewGame: boolean,
 *   buildings: {id: string, owner: number, kind: "settlement"|"city", change: "built"|"upgraded"}[],
 *   roads: {id: string, owner: number}[],
 *   turn: {from: number|null, to: number|null}|null,
 *   phase: {from: string|null, to: string|null}|null,
 *   dice: {from: number[]|null, to: number[]|null}|null,
 *   winner: {from: number|null, to: number|null}|null,
 *   players: {
 *     id: number,
 *     points: {from: number, to: number}|null,
 *     longestRoad: {from: boolean|number, to: boolean|number}|null,
 *     resources: Object<string, {from: number, to: number}>,
 *   }[],
 * }} what changed; every field is empty or null when nothing did
 */
function diffStates(previous, next) {
  const isNewGame = previous === null || previous === undefined || previous.id !== next.id;
  const changes = {
    isNewGame,
    buildings: [],
    roads: [],
    turn: null,
    phase: null,
    dice: null,
    winner: null,
    players: [],
  };
  if (isNewGame) {
    return changes;
  }

  const verticesBefore = keyedById(previous.vertices);
  for (const vertex of next.vertices ?? []) {
    const before = verticesBefore.get(vertex.id);
    if (becameOwned(before, vertex)) {
      changes.buildings.push({ id: vertex.id, owner: vertex.owner, kind: buildingKind(vertex), change: "built" });
    } else if (hasOwner(vertex) && buildingKind(before) !== buildingKind(vertex)) {
      changes.buildings.push({ id: vertex.id, owner: vertex.owner, kind: buildingKind(vertex), change: "upgraded" });
    }
  }

  const edgesBefore = keyedById(previous.edges);
  for (const edge of next.edges ?? []) {
    if (becameOwned(edgesBefore.get(edge.id), edge)) {
      changes.roads.push({ id: edge.id, owner: edge.owner });
    }
  }

  changes.turn = valueChange(previous.current_player, next.current_player);
  changes.phase = valueChange(previous.phase, next.phase);
  changes.dice = valueChange(previous.dice, next.dice);
  changes.winner = valueChange(previous.winner, next.winner);

  const playersBefore = keyedById(previous.players);
  for (const player of next.players ?? []) {
    const before = playersBefore.get(player.id);
    if (before === undefined) {
      continue;
    }
    const entry = {
      id: player.id,
      points: numberChange(before.victory_points, player.victory_points),
      longestRoad: valueChange(before.longest_road, player.longest_road),
      resources: {},
    };
    for (const [resource, amount] of Object.entries(player.resources ?? {})) {
      const change = numberChange(before.resources?.[resource], amount);
      if (change !== null) {
        entry.resources[resource] = change;
      }
    }
    if (entry.points !== null || entry.longestRoad !== null || Object.keys(entry.resources).length > 0) {
      changes.players.push(entry);
    }
  }
  return changes;
}

/** The items of a list by their `id`; a missing list is an empty one. */
function keyedById(items) {
  return new Map((items ?? []).map((item) => [item.id, item]));
}

/** True for a vertex or an edge that has an owner. */
function hasOwner(item) {
  return item !== undefined && item.owner !== null && item.owner !== undefined;
}

/** True when `after` has an owner and `before` (possibly missing) did not have that same owner. */
function becameOwned(before, after) {
  return hasOwner(after) && (!hasOwner(before) || before.owner !== after.owner);
}

/** A vertex with an owner and no `building` (the old API shape) is a settlement. */
function buildingKind(vertex) {
  return vertex !== undefined && vertex.building === "city" ? "city" : "settlement";
}

/** {from, to} if a value changed; null if it did not, or if either state does not have it. */
function valueChange(from, to) {
  if (from === undefined || to === undefined || sameValue(from, to)) {
    return null;
  }
  return { from, to };
}

/** {from, to} if a number changed; null if it did not, or if either state does not have it. */
function numberChange(from, to) {
  return Number.isFinite(from) && Number.isFinite(to) && from !== to ? { from, to } : null;
}

/** Equal primitives, or two lists with the same items in the same order (the dice). */
function sameValue(a, b) {
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((item, index) => item === b[index]);
  }
  return a === b;
}
