/*
  Trade with the bank (B12): the dialog where the player with the turn gives TRADE_RATE cards
  of one resource for 1 of another. It only collects the choice; main.js sends it and the
  server judges it. The dialog is a <dialog>, so Escape closes it and the focus stays inside.
  The cards look like the ones of the panel (panel.js).
*/

// The same number as TRADE_RATE in game/costs.py.
const TRADE_RATE = 4;

// What the open dialog was asked for: { resources, opener, onConfirm }.
let tradeRequest = null;

/** The resources of which there are enough cards to give. */
function tradeableResources(resources) {
  return RESOURCE_ORDER.filter((resource) => (resources[resource] ?? 0) >= TRADE_RATE);
}

/** Writes the texts of the dialog and listens to it. Once, when the page loads. */
function initTrade() {
  const dialog = document.getElementById("trade");
  document.getElementById("trade-title").textContent = TEXTS.trade.title;
  document.getElementById("trade-rule").textContent = TEXTS.trade.rule;
  document.getElementById("trade-give-label").textContent = TEXTS.trade.give;
  document.getElementById("trade-get-label").textContent = TEXTS.trade.get;
  document.getElementById("trade-confirm").textContent = TEXTS.trade.confirm;
  document.getElementById("trade-cancel").textContent = TEXTS.trade.cancel;

  dialog.addEventListener("change", updateTrade);
  document.getElementById("trade-cancel").addEventListener("click", () => dialog.close("cancel"));
  // Every way out ends here: confirm, cancel and Escape.
  dialog.addEventListener("close", () => {
    const { opener, onConfirm } = tradeRequest;
    const give = chosenResource("give");
    const get = chosenResource("get");
    if (dialog.returnValue === "confirm" && give !== null && get !== null) {
      onConfirm(give, get);
    }
    opener.focus(); // the button that opened it
  });
}

/**
 * Opens the dialog for the cards in `resources`.
 *
 * @param {Object<string, number>} resources the cards of the player with the turn
 * @param {HTMLElement} opener gets the focus back when the dialog closes
 * @param {(give: string, get: string) => void} onConfirm sends the trade
 */
function openTrade(resources, opener, onConfirm) {
  tradeRequest = { resources, opener, onConfirm };
  const givable = tradeableResources(resources);
  const options = (name, isEnabled) =>
    RESOURCE_ORDER.map((resource) => drawTradeOption(name, resource, resources[resource] ?? 0, isEnabled(resource)));
  document.getElementById("trade-give").replaceChildren(...options("give", (resource) => givable.includes(resource)));
  document.getElementById("trade-get").replaceChildren(...options("get", () => true));
  if (givable.length === 1) {
    document.querySelector(`#trade input[name="give"][value="${givable[0]}"]`).checked = true;
  }
  updateTrade();

  const dialog = document.getElementById("trade");
  dialog.returnValue = ""; // Escape leaves it as it was
  dialog.showModal();
}

/** One card to choose: a radio button drawn as the resource card with its name under it. */
function drawTradeOption(name, resource, amount, isEnabled) {
  const option = htmlElement("label", "trade-option");
  const input = htmlElement("input", "trade-input visually-hidden");
  input.type = "radio";
  input.name = name;
  input.value = resource;
  input.disabled = !isEnabled;

  const card = htmlElement("span", amount === 0 ? "resource is-empty" : "resource");
  card.dataset.resource = resource;
  card.style.setProperty("--face", `var(--color-${resource})`);
  const face = htmlElement("span", "resource-face");
  face.setAttribute("aria-hidden", "true");
  face.append(drawGlyph(`icon-${resource}`, "resource-icon"));
  card.append(face, htmlElement("span", "resource-count", String(amount)));

  option.append(input, card, htmlElement("span", "trade-name", TEXTS.resources[resource]));
  return option;
}

/** After a choice: the resource given cannot be received, and the preview says the result. */
function updateTrade() {
  const give = chosenResource("give");
  for (const input of document.querySelectorAll('#trade input[name="get"]')) {
    input.disabled = input.value === give;
    if (input.disabled) {
      input.checked = false;
    }
  }
  const get = chosenResource("get");
  const isComplete = give !== null && get !== null;
  document.getElementById("trade-confirm").disabled = !isComplete;

  const { resources } = tradeRequest;
  document.getElementById("trade-preview").textContent = isComplete
    ? TEXTS.trade.preview(
        TEXTS.resources[give], resources[give], resources[give] - TRADE_RATE,
        TEXTS.resources[get], resources[get], resources[get] + 1,
      )
    : TEXTS.trade.choose;
}

/** The resource checked in one of the two groups, or null. */
function chosenResource(name) {
  return document.querySelector(`#trade input[name="${name}"]:checked`)?.value ?? null;
}
