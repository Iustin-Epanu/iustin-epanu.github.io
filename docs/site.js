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

  const root = document.documentElement;
  if (!calm.matches) root.classList.add("moving");

  // The bar slides away while reading down and comes back on the way up.
  const bar = document.querySelector(".site-header");
  let lastY = scrollY;
  addEventListener("scroll", () => {
    if (Math.abs(scrollY - lastY) < 6) return;
    bar.classList.toggle("away", scrollY > lastY && scrollY > 160 && !menu.open);
    lastY = scrollY;
  }, { passive: true });

  // Blocks below the fold rise in once.
  if (!calm.matches) {
    const seen = new IntersectionObserver(list => list.forEach(e => {
      if (e.isIntersecting) { e.target.classList.add("in"); seen.unobserve(e.target); }
    }), { rootMargin: "0px 0px -8% 0px" });
    document.querySelectorAll(".letters header, .after > h2, .rest li, .who, .cards li, .listing .entry").forEach(el => {
      if (el.getBoundingClientRect().top > innerHeight) { el.classList.add("later"); seen.observe(el); }
    });
  }

  const menu = document.querySelector(".menu");
  addEventListener("click", e => { if (menu.open && !menu.contains(e.target)) menu.open = false; });
  addEventListener("keydown", e => {
    if (e.key === "Escape" && menu.open) { menu.open = false; menu.firstElementChild.focus(); }
  });

  const dial = document.querySelector(".dial");
  if (dial) {
    const name = document.querySelector(".hero-text");
    const blobs = [...document.querySelectorAll(".letters > .aura i")];
    const ring = dial.querySelector(".ring");
    const disc = dial.querySelector(".disc");
    const now = dial.querySelector(".now");
    const links = [...ring.querySelectorAll("a")];
    const items = [...document.querySelectorAll(".letters li")];
    const wide = matchMedia("(min-width: 900px)");
    const figures = items.map(el => el.querySelector(".fig strong"));
    let stops = [], tops = [], active = -1, queued = false;

    // Scroll position at which each entry sits in the middle of the free space.
    // Count a figure up the first time its entry opens. The final text is always the original.
    const count = el => {
      if (calm.matches || el.dataset.done || scrollY < innerHeight * 0.4) return;
      el.dataset.done = "1";
      const full = el.textContent, dec = document.documentElement.lang === "ro" ? "," : ".";
      const m = (full.match(/\d[\d.,]*/g) || []).find(s => s.length > 1);
      if (!m) return;
      const places = m.includes(dec) ? m.split(dec)[1].length : 0;
      const end = Number(m.replace(/[.,]/g, "")), t0 = performance.now();
      const show = v => (v / 10 ** places).toLocaleString(document.documentElement.lang === "ro" ? "de" : "en",
        { minimumFractionDigits: places, maximumFractionDigits: places });
      const tick = t => {
        const p = Math.min(1, Math.max(0, (t - t0) / 900));
        el.textContent = p < 1 ? full.replace(m, show(Math.round(end * (1 - (1 - p) ** 4)))) : full;
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    };

    const measure = () => {
      const free = innerHeight - (wide.matches ? 0 : dial.offsetHeight);
      const base = items[0].offsetParent.getBoundingClientRect().top + scrollY;
      tops = items.map(el => base + el.offsetTop); // offsets ignore the entry's own scaling
      stops = items.map((el, i) => tops[i] - Math.max(16, (free - el.offsetHeight) / 2));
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
      const turn = angle(f);
      links.forEach((a, n) => {
        const off = Math.abs((slot(n) * STEP + turn + 540) % 360 - 180) / STEP;
        a.style.setProperty("--k", Math.max(0, 1 - off / 2.2).toFixed(3));
      });
      if (!calm.matches) {
        const h = innerHeight, y = scrollY;
        if (y < h) {
          name.style.transform = `translateY(${y * 0.32}px) scale(${1 - y / h * 0.18})`;
          name.style.opacity = Math.max(0, 1 - y / h * 1.35);
        }
        items.forEach((el, n) => {
          const d = Math.min(1, Math.abs(y - stops[n]) / (h * 0.85));
          if (tops[n] - y > h * 1.3 || y - tops[n] > h * 1.3) return;
          el.style.transform = `scale(${(1 - d * 0.07).toFixed(4)})`;
          el.style.opacity = (1 - d * d * 0.45).toFixed(3);
        });
      }
      if (i !== active) {
        active = i;
        links.forEach((a, n) => n === i ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current"));
        items.forEach((el, n) => el.classList.toggle("on", n === i));
        now.textContent = `${i + 1} / ${items.length}`;
        blobs.forEach((b, n) => { // the colours change places with every letter
          b.style.setProperty("--x", `${Math.round(Math.sin(i * 1.3 + n * 1.7) * 26)}%`);
          b.style.setProperty("--y", `${Math.round(Math.cos(i * 1.1 + n * 2.1) * 22)}%`);
        });
        count(figures[i]);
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
