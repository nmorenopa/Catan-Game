/*
  The loading screen (stage 5).

  Its markup is in index.html before the page itself, and this script runs right after it, so
  it covers the page from the first paint. The island in the middle grows as things get ready:
  the style sheets applied, the fonts loaded, the first board drawn (main.js says so through
  initialStateReady) and the steps of any other work the page must wait for (waitFor): the
  game in Python, when it runs in the browser (pyodide.js). So what it shows is real progress.
  It never leaves by itself: only a click takes the player on, once all of that is ready. A
  click made before is remembered. If the work fails, the screen says why and offers to retry.
*/

window.appLoader = (() => {
  // Something never arrived (a script, a file): after this, a click gets past anyway. The work
  // of waitFor is not skipped: it says itself when it fails.
  const FAILSAFE_MS = 8000;
  // The four faces of styles.css. A face is only downloaded when something uses it, so ask.
  const FONTS = [
    '700 1em "Barlow Condensed"',
    '400 1em "Barlow Semi Condensed"',
    '500 1em "Barlow Semi Condensed"',
    '600 1em "Barlow Semi Condensed"',
  ];

  const screen = document.getElementById("loader");
  const island = screen.querySelector(".loader-island");
  const status = document.getElementById("loader-status");
  const skip = document.getElementById("loader-skip");
  // The tiles of the island, ring by ring: the one in the middle and the two around it.
  const rings = [0, 1, 2].map((ring) => [...island.querySelectorAll(`.ring-${ring}`)]);

  let total = 3; // things to wait for: style sheets, fonts, first board, and every step of waitFor
  let done = 0;
  let laid = 0; // rings on the island
  let nextTileAt = 0; // when (performance.now) the next tile of the spiral may come down
  const works = []; // the steps still to do of each work of waitFor that is running
  let announced = false; // every script has run: no more work can be added
  let boardReady = false;
  let failed = false;
  let clicked = false;
  let left = false;
  let onLeave = null; // what main.js wants done when the screen leaves

  document.getElementById("loader-title").textContent = TEXTS.title;
  status.textContent = TEXTS.loading;
  skip.textContent = TEXTS.loaderSkip;
  document.getElementById("loader-retry").textContent = TEXTS.loaderRetry;
  screen.hidden = false;
  // motion.js holds the board's entrance while this class is there.
  document.body.classList.add("is-booting");

  /** One more thing is ready: the island lays the rings that are now due. */
  function step() {
    done += 1;
    layDueRings();
    say();
  }

  /**
   * Lays the rings that the things ready so far are worth, as a share of all of them. Until
   * every script has run, more work may still come (waitFor), so only the first ring goes down.
   */
  function layDueRings() {
    const due = Math.floor((rings.length * done) / total);
    while (laid < (announced ? due : Math.min(due, 1))) {
      layRing();
    }
  }

  /**
   * Lays the next ring. Its tiles come down one every --tile-pace, right after the last tile
   * of the ring inside, or at once if that one is already down: one spiral, however far apart
   * the things it counts get ready.
   */
  function layRing() {
    const pace = parseFloat(getComputedStyle(island).getPropertyValue("--tile-pace")) || 0;
    const now = performance.now();
    const start = Math.max(now, nextTileAt);
    for (const tile of rings[laid]) {
      tile.style.setProperty("--ring-wait", `${Math.round(start - now)}ms`);
    }
    nextTileAt = start + rings[laid].length * pace;
    laid += 1;
    screen.classList.add(`step-${laid}`);
  }

  /** The status line: the step of the work that runs, or whether the page is still loading. */
  function say() {
    if (failed) {
      status.textContent = "";
    } else if (works.length > 0) {
      status.textContent = works[0][0];
    } else {
      status.textContent = done < total ? TEXTS.loading : ""; // "": nothing is loading now
    }
  }

  /** The hint to click shows only when a click can take the player on. */
  function showHint() {
    skip.hidden = works.length > 0 || failed;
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

  // Style sheets, then fonts, which need the sheets; a font that fails still lets the page
  // in, because every family has a fallback.
  const styles = Promise.all([...document.querySelectorAll('link[rel="stylesheet"]')].map(whenApplied));
  styles.then(step);
  styles.then(() => Promise.allSettled(FONTS.map((font) => document.fonts.load(font)))).then(step);

  /**
   * More work the page must wait for, in steps, with the text to say while each one runs.
   * The island counts the steps too, and the click waits for the last one. Returns what the
   * work calls: done() when a step is over, and fail(text) if it cannot go on.
   */
  function waitFor(texts) {
    const steps = [...texts];
    works.push(steps);
    total += steps.length;
    status.className = "loader-status"; // on screen too, not only for screen readers
    screen.classList.add("is-working");
    say();
    showHint();
    return {
      done() {
        if (failed) {
          return; // a part that was still on its way: the screen already says it failed
        }
        steps.shift();
        if (steps.length === 0) {
          works.splice(works.indexOf(steps), 1);
          screen.classList.toggle("is-working", works.length > 0);
        }
        step();
        showHint();
        tryLeave();
      },
      fail(text) {
        if (failed) {
          return;
        }
        failed = true;
        screen.classList.remove("is-working");
        screen.classList.add("has-failed");
        say();
        showHint();
        const problem = document.getElementById("loader-problem");
        problem.hidden = false; // shown before the text, so that the alert is read out
        document.getElementById("loader-error").textContent = text;
        document.getElementById("loader-retry").focus();
      },
    };
  }

  /** Step 3: main.js has drawn the first board. `reveal` runs when the screen leaves. */
  function initialStateReady(reveal) {
    onLeave = reveal;
    boardReady = true;
    step();
    tryLeave();
  }

  /** A click: leave as soon as everything is ready. */
  function onClick() {
    clicked = true;
    tryLeave();
  }

  function tryLeave() {
    if (clicked && boardReady && works.length === 0 && !failed) {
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
  // Trying again loads the page anew.
  document.getElementById("loader-retry").addEventListener("click", () => location.reload());
  document.addEventListener("DOMContentLoaded", () => {
    // While the page is covered, the keyboard and screen readers cannot reach what is under it.
    if (!left) {
      document.querySelector(".app").inert = true;
    }
    // Every script has run: all the work to wait for is known.
    announced = true;
    layDueRings();
    showHint();
  });
  setTimeout(() => {
    boardReady = true;
    tryLeave();
  }, FAILSAFE_MS);

  return { initialStateReady, waitFor };
})();
