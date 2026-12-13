/*
  Every player-facing text, in Spanish (B2, B10). No other file writes Spanish text.
  The keys under `resources`, `phases`, `buildings` and `errors` are the codes that
  game/ and the API send.
*/
const TEXTS = {
  title: "Catan Web",
  newGame: "Nueva partida",
  loading: "Cargando…",
  loaderSkip: "Haz clic para empezar",
  boardLabel: "Tablero",
  sampleNotice: "Este es un tablero de ejemplo. Pulsa «Nueva partida» para empezar.",
  createGameFirst: "Primero crea una partida con «Nueva partida».",
  chooseAction: "Elige primero una acción en la barra.", // a click on the board with no build mode
  turn: (playerName) => `Turno del ${playerName}`,
  winner: (playerName) => `¡Ganó el ${playerName}!`,

  // Player ids of the JSON contract.
  players: {
    0: "Jugador 1",
    1: "Jugador 2",
  },

  // Values of `phase` in the game state.
  phases: {
    setup: "Colocación inicial",
    roll: "Tirar dados",
    build: "Construir",
    finished: "Partida terminada",
  },

  // Values of `building` in a vertex, and the road that lives on an edge.
  buildings: {
    settlement: "Poblado",
    city: "Ciudad",
  },
  road: "Carretera",

  // The action bar (B8), by the name of each action.
  actionsLabel: "Acciones",
  actions: {
    roll: "Tirar dados",
    settlement: "Poblado",
    road: "Carretera",
    city: "Ciudad",
    endTurn: "Terminar turno",
  },
  // Help of the build buttons: what each piece costs (game/costs.py charges it).
  costs: {
    settlement: "Cuesta 1 ladrillo + 1 madera + 1 lana + 1 trigo.",
    road: "Cuesta 1 ladrillo + 1 madera.",
    city: "Cuesta 3 mineral + 2 trigo.",
  },
  freeInSetup: "Gratis en la colocación inicial.",

  // Labels of the player panel.
  resourcesTitle: "Recursos",
  victoryPoints: "Puntos de victoria",
  victoryProgress: (points, goal) => `${points} de ${goal} puntos de victoria`, // name of the row of pegs
  longestRoad: "Carretera más larga",
  dice: "Dados",
  diceRoll: (first, second) => `${first} + ${second} = ${first + second}`,
  diceTotal: (total) => `= ${total}`,

  resources: {
    brick: "Ladrillo",
    lumber: "Madera",
    wool: "Lana",
    grain: "Trigo",
    ore: "Mineral",
    desert: "Desierto",
  },

  // One message per error code of the contract, plus the two of the client
  // (NETWORK_ERROR and UNKNOWN_ERROR). UNKNOWN_ERROR is also what api.js shows for
  // any code that is not listed here.
  errors: {
    VERTEX_OCCUPIED: "Esa intersección ya está ocupada.",
    DISTANCE_RULE: "Regla de distancia: no puede haber otro poblado en una intersección vecina.",
    NOT_YOUR_TURN: "No es tu turno.",
    VERTEX_NOT_FOUND: "Esa intersección no existe en el tablero.",
    GAME_NOT_FOUND: "No se encontró la partida. Crea una nueva.",
    WRONG_PHASE: "Esa acción no corresponde a este momento del turno.",
    NOT_CONNECTED: "Debe tocar una de tus carreteras o uno de tus poblados.",
    NOT_ENOUGH_RESOURCES: "No tienes recursos suficientes para pagarlo.",
    EDGE_OCCUPIED: "Ya hay una carretera en ese borde.",
    NO_SETTLEMENT_TO_UPGRADE: "Esa intersección no tiene un poblado tuyo para mejorar.",
    GAME_OVER: "La partida ya terminó.",
    NO_PATH: "No hay camino entre esas dos intersecciones.",
    EDGE_NOT_FOUND: "Ese borde no existe en el tablero.",
    SAME_RESOURCE: "No puedes cambiar un recurso por el mismo recurso.",
    NETWORK_ERROR: "No hay conexión con el servidor. Revisa que esté encendido e inténtalo de nuevo.",
    UNKNOWN_ERROR: "Algo salió mal. Inténtalo de nuevo.",
  },
};
