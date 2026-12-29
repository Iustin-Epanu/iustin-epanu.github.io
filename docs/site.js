/* The letter dial. Without this file the page still works: the letters are links. */
{
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const STEP = 360 / 13;
  const slot = i => (i < 6 ? i : i + 1);
  const angle = f => {
    const i = Math.min(Math.floor(f), 9), t = f - i;
    const e = t * t * (3 - 2 * t); // rests on each letter, moves between them
    return -STEP * (slot(i) + (slot(i + 1) - slot(i)) * e);
  };

  const menu = document.querySelector(".menu");
  addEventListener("click", e => { if (menu.open && !menu.contains(e.target)) menu.open = false; });
  addEventListener("keydown", e => {
    if (e.key === "Escape" && menu.open) { menu.open = false; menu.firstElementChild.focus(); }
  });

  const dial = document.querySelector(".dial");
  if (dial) {
    const seal = document.querySelector(".seal .ring");
    const ring = dial.querySelector(".ring");
    const disc = dial.querySelector(".disc");
    const now = dial.querySelector(".now");
    const links = [...ring.querySelectorAll("a")];
    const items = [...document.querySelectorAll(".letters li")];
    const wide = matchMedia("(min-width: 900px)");
    let stops = [], active = -1, queued = false;

    // Scroll position at which each entry sits in the middle of the free space.
    const measure = () => {
      const free = innerHeight - (wide.matches ? 0 : dial.offsetHeight);
      stops = items.map(el => {
        const r = el.getBoundingClientRect();
        return r.top + scrollY - Math.max(16, (free - r.height) / 2);
      });
      draw();
    };
    const at = y => {
      if (y <= stops[0]) return 0;
      for (let i = 0; i < stops.length - 1; i++) {
        if (y < stops[i + 1]) return i + (y - stops[i]) / (stops[i + 1] - stops[i]);
      }
      return stops.length - 1;
    };
    const draw = () => {
      queued = false;
      const f = at(scrollY), i = Math.round(f);
      ring.style.transform = `rotate(${angle(f)}deg)`;
      if (!calm.matches) seal.style.transform = `rotate(${-2.5 * STEP - Math.min(scrollY, 1200) * 0.09}deg)`;
      if (i !== active) {
        active = i;
        links.forEach((a, n) => n === i ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current"));
        items.forEach((el, n) => el.classList.toggle("on", n === i));
        now.textContent = `${i + 1} / ${items.length}`;
      }
    };
    const go = (i, smooth = true) =>
      scrollTo({ top: stops[i], behavior: smooth && !calm.matches ? "smooth" : "instant" });

    addEventListener("scroll", () => { if (!queued) { queued = true; requestAnimationFrame(draw); } }, { passive: true });
    new ResizeObserver(measure).observe(document.body);
    addEventListener("resize", measure);
    document.fonts.ready.then(measure);

    // Letters, in the hero ring and on the dial, go to the entry centred on screen.
    let dragged = false;
    document.addEventListener("click", e => {
      const a = e.target.closest('a[href^="#"]');
      if (!a) return;
      const i = items.findIndex(el => "#" + el.id === a.hash);
      if (i < 0) return;
      e.preventDefault();
      if (dragged && dial.contains(a)) return;
      history.replaceState(null, "", a.hash);
      go(i);
      if (e.detail === 0) { items[i].tabIndex = -1; items[i].focus({ preventScroll: true }); }
    });

    // Turn the dial with a sideways drag. Vertical swipes on it still scroll the page.
    let grab = null;
    disc.addEventListener("dragstart", e => e.preventDefault());
    disc.addEventListener("pointerdown", e => { grab = { x: e.clientX, f: at(scrollY) }; dragged = false; });
    addEventListener("pointermove", e => {
      if (!grab) return;
      const dx = e.clientX - grab.x;
      if (!dragged && Math.abs(dx) < 8) return;
      if (!dragged) { dragged = true; try { disc.setPointerCapture(e.pointerId); } catch {} }
      const f = Math.max(0, Math.min(items.length - 1, grab.f - dx / 84));
      const i = Math.min(Math.floor(f), items.length - 2);
      scrollTo({ top: stops[i] + (stops[i + 1] - stops[i]) * (f - i), behavior: "instant" });
    });
    const drop = () => {
      if (grab && dragged) { go(Math.round(at(scrollY))); setTimeout(() => { dragged = false; }, 60); }
      grab = null;
    };
    addEventListener("pointerup", drop);
    addEventListener("pointercancel", drop);
  }
}
