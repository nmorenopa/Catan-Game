/*
  Every player-facing text, in Spanish (B2, B10). No other file writes Spanish text.
  The keys under `resources`, `phases` and `errors` are the codes that game/ and the API
  send.
*/
const TEXTS = {
  title: "Catan Web",
  newGame: "Nueva partida",
  loading: "Cargando…",
  loaderSkip: "Haz clic para empezar",
  loaderRetry: "Reintentar",

  // The game in Python, run in the browser where there is no server (Pyodide, on GitHub
  // Pages): what the loading screen says while each part loads, and if it cannot.
  engine: {
    python: "Descargando Python…",
    pydantic: "Cargando pydantic…",
    rules: "Cargando las reglas del juego…",
    failed: "No se pudo cargar el juego. Revisa tu conexión a internet y vuelve a intentarlo.",
  },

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

  // The action bar (B8), by the name of each action.
  actionsLabel: "Acciones",
  actions: {
    roll: "Tirar dados",
    settlement: "Poblado",
    road: "Carretera",
    city: "Ciudad",
    trade: "Comerciar",
    endTurn: "Terminar turno",
  },

  // Trade with the bank (B12).
  trade: {
    title: "Comerciar con el banco",
    rule: "Entregas 4 cartas iguales y recibes 1 de otro recurso.",
    give: "Entregas",
    get: "Recibes",
    choose: "Elige qué entregas y qué recibes.",
    preview: (giveName, giveFrom, giveTo, getName, getFrom, getTo) =>
      `${giveName}: de ${giveFrom} a ${giveTo}. ${getName}: de ${getFrom} a ${getTo}.`,
    confirm: "Confirmar",
    cancel: "Cancelar",
    needCards: "Necesitas 4 cartas del mismo recurso.",
  },

  // The winner screen (B12).
  victory: {
    points: (points) => (points === 1 ? "1 punto" : `${points} puntos`),
    close: "Ver el tablero",
  },

  // The analysis tools (B11): questions about the board, which change nothing.
  analysis: {
    toolsLabel: "Herramientas de análisis",
    path: "Camino más corto",
    network: "Red mínima aproximada (Kruskal y Prim)",
    networkHelp:
      "Árbol recubridor mínimo de la clausura métrica: a lo sumo el doble de la red más corta. No tiene en cuenta las carreteras de los rivales.",
    byDijkstra: "Calculado con Dijkstra",
    pickStart: "Elige la intersección de origen.",
    pickEnd: "Elige la intersección de destino.",
    roadsMissing: (cost) => {
      if (cost === 0) {
        return "Ya están conectados con tus carreteras.";
      }
      return cost === 1 ? "Te falta 1 carretera (línea discontinua)." : `Te faltan ${cost} carreteras (líneas discontinuas).`;
    },
    picked: (count) => {
      if (count < 2) {
        return count === 0 ? "Elige dos o más intersecciones." : "1 intersección elegida. Elige al menos otra.";
      }
      return `${count} intersecciones elegidas. Pulsa «Calcular».`;
    },
    edges: (count) => (count === 1 ? "Red de 1 arista." : `Red de ${count} aristas.`),
    mine: "Mis construcciones",
    compute: "Calcular",
    clear: "Limpiar",
    noBuildings: "Todavía no tienes construcciones.",
  },

  // Help of the build buttons: what each piece costs (game/costs.py charges it).
  costs: {
    settlement: "Cuesta 1 ladrillo + 1 madera + 1 lana + 1 trigo.",
    road: "Cuesta 1 ladrillo + 1 madera.",
    city: "Cuesta 3 mineral + 2 trigo.",
  },
  freeInSetup: "Gratis en la colocación inicial.",

  // The legal moves (B9). The initial phase, step by step: what the player has to place.
  setupGuide: {
    settlement: (playerName) => `${playerName}: pon tu poblado`,
    road: (playerName) => `${playerName}: pon tu carretera`,
  },
  // Why a build button has nothing to do.
  noLegalMove: "Te faltan cartas o no hay un lugar válido.",
  rollFirst: "Primero tira los dados.",
  // A click on the board outside the legal moves of the selected piece.
  notLegal: {
    settlement: "Ahí no puedes poner un poblado. Elige una intersección resaltada.",
    road: "Ahí no puedes poner una carretera. Elige un borde resaltado.",
    city: "Ahí no puedes poner una ciudad. Elige un poblado resaltado.",
  },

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

  // One message per error code of the contract, plus the three of the client
  // (NETWORK_ERROR, ENGINE_UNAVAILABLE and UNKNOWN_ERROR). UNKNOWN_ERROR is also what
  // api.js shows for any code that is not listed here.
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
    ENGINE_UNAVAILABLE: "El juego no se pudo cargar. Revisa tu conexión a internet y recarga la página.",
    UNKNOWN_ERROR: "Algo salió mal. Inténtalo de nuevo.",
  },
};
