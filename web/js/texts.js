/*
  Every player-facing text, in Spanish (B2). No other file writes Spanish text.
  The keys under `resources` and `errors` are the codes that game/ and the API send.
*/
const TEXTS = {
  title: "Catan Discreto",
  newGame: "Nueva partida",
  loading: "Cargando…",
  boardLabel: "Tablero",
  sampleNotice: "Este es un tablero de ejemplo. Pulsa «Nueva partida» para empezar.",
  turn: (playerName) => `Turno: ${playerName}`,

  // Player ids of the JSON contract.
  players: {
    0: "Jugador 1",
    1: "Jugador 2",
  },

  resources: {
    brick: "Ladrillo",
    lumber: "Madera",
    wool: "Lana",
    grain: "Trigo",
    ore: "Mineral",
    desert: "Desierto",
  },

  errors: {
    VERTEX_OCCUPIED: "Esa intersección ya está ocupada.",
    DISTANCE_RULE: "Regla de distancia: no puede haber otro poblado en una intersección vecina.",
    GAME_NOT_FOUND: "No se encontró la partida. Crea una nueva.",
    NETWORK_ERROR: "No hay conexión con el servidor. Revisa que esté encendido e inténtalo de nuevo.",
    UNKNOWN_ERROR: "Algo salió mal. Inténtalo de nuevo.",
  },
};
