/*
  The loading screen (stage 5).

  Its markup is in index.html before the page itself, and this script runs right after it, so
  it covers the page from the first paint. The island in the middle grows one ring for each
  thing that gets ready: the style sheets applied, the fonts loaded and the first board drawn
  (main.js says so through initialStateReady), so what it shows is real progress. It never
  leaves by itself: only a click takes the player on. A click made before the board is there
  is remembered.
*/

window.appLoader = (() => {
  // Something never arrived (a script, a file): after this, a click gets past anyway.
  const FAILSAFE_MS = 8000;
  // The four faces of styles.css. A face is only downloaded when something uses it, so ask.
  const FONTS = [
    '700 1em "Barlow Condensed"',
    '400 1em "Barlow Semi Condensed"',
    '500 1em "Barlow Semi Condensed"',
    '600 1em "Barlow Semi Condensed"',
  ];

  const screen = document.getElementById("loader");
  let done = 0; // of the three loading steps
  let boardReady = false;
  let clicked = false;
  let left = false;
  let onLeave = null; // what main.js wants done when the screen leaves

  document.getElementById("loader-title").textContent = TEXTS.title;
  document.getElementById("loader-status").textContent = TEXTS.loading;
  document.getElementById("loader-skip").textContent = TEXTS.loaderSkip;
  screen.hidden = false;
  // motion.js holds the board's entrance while this class is there.
  document.body.classList.add("is-booting");

  /** One more thing is ready: the next ring of the island. */
  function step() {
    done += 1;
    screen.classList.add(`step-${done}`);
    if (done === 3) {
      document.getElementById("loader-status").textContent = ""; // nothing is loading now
    }
  }

  /** Resolves when a style sheet is applied, or failed for good. */
  function whenApplied(link) {
    if (link.sheet !== null) {
      return Promise.resolve();
    }
    return new Promise((resolve) => {
      link.addEventListener("load", resolve, { once: true });
      link.addEventListener("error", resolve, { once: true });
    });
  }

  // Step 1, the style sheets. Step 2, the fonts, which need the sheets; a font that fails
  // still lets the page in, because every family has a fallback.
  const styles = Promise.all([...document.querySelectorAll('link[rel="stylesheet"]')].map(whenApplied));
  styles.then(step);
  styles.then(() => Promise.allSettled(FONTS.map((font) => document.fonts.load(font)))).then(step);

  /** Step 3: main.js has drawn the first board. `reveal` runs when the screen leaves. */
  function initialStateReady(reveal) {
    onLeave = reveal;
    boardReady = true;
    step();
    if (clicked) {
      leave();
    }
  }

  /** A click: leave as soon as there is a board to show. */
  function onClick() {
    clicked = true;
    if (boardReady) {
      leave();
    }
  }

  function leave() {
    if (left) {
      return;
    }
    left = true;
    document.body.classList.remove("is-booting");
    document.querySelector(".app").inert = false;
    screen.classList.add("is-leaving");
    screen.addEventListener("animationend", (event) => {
      if (event.target === screen) {
        screen.remove();
      }
    });
    setTimeout(() => screen.remove(), 1000); // in case the animation never ends
    onLeave?.();
  }

  // The hint is a real button, so from the keyboard Tab and Enter click it too.
  screen.addEventListener("click", onClick);
  // While the page is covered, the keyboard and screen readers cannot reach what is under it.
  document.addEventListener("DOMContentLoaded", () => {
    if (!left) {
      document.querySelector(".app").inert = true;
    }
  });
  setTimeout(() => {
    boardReady = true;
    if (clicked) {
      leave();
    }
  }, FAILSAFE_MS);

  return { initialStateReady };
})();
