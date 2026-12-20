/* ==========================================================================
   hero.js: the moving opening screen on the home page ("from powder to part").

   Powder grains swirl in on a curl-noise flow and settle, layer by layer, into
   the deposited part drawn at the bottom of the opening screen. The mouse
   pushes grains away; they come back. The part, the faint background lines and
   the letters of the name move a little with the mouse (parallax).

   Loaded only by the small script in the page head: large screens with a
   mouse, and only when "reduce motion" is off. Without this file the page
   shows the same drawing, standing still. It never changes text or layout.
   After about four seconds everything is still; it moves again only when the
   mouse moves over the opening screen.
   ========================================================================== */

const hero = document.querySelector('.hero');
const svg = hero ? hero.querySelector('.hero-build svg') : null;
const root = document.documentElement;

// ---------- Settings (change the look here) ----------
const GAP = 4;          // distance between grains in the finished part (screen pixels)
const GRAIN = 1.5;      // size of one grain (pixels)
const GHOST = 0.6;      // opacity of the solid layers under the settled grains
const FLOW = 150;       // speed of the curl-noise swirl (pixels per second)
const SCALE = 0.0045;   // size of the swirls: smaller number = bigger swirls
const SPRING = 40;      // how hard a grain is pulled to its place
const DAMP = 12.6;      // how fast its wobble dies down (2 x square root of SPRING: no overshoot)
const START = 0.3;      // seconds before the bottom layer starts to settle
const STAGGER = 0.32;   // each layer starts this much later than the one below
const RAMP = 1.2;       // seconds for a layer's pull to grow from nothing to full
const PUSH = 2600;      // how hard the mouse pushes grains away
const REACH = 70;       // how far the push reaches (pixels)
const LETTERS = 3;      // the most a letter of the name moves (pixels)
const GSAP = '/assets/vendor/gsap/gsap.min.js';
const SPLIT = '/assets/vendor/gsap/SplitText.min.js';

// ---------- A smooth random field ("value noise") ----------
// Every corner of a square grid gets a fixed random number from 0 to 1;
// between the corners the numbers blend smoothly. The result looks like a
// soft hilly map: the "height" changes gently from place to place.
function hash(ix, iy) {
  let h = Math.imul(ix, 374761393) + Math.imul(iy, 668265263);   // mix the two whole numbers
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;                   // a number from 0 to 1
}
function ease(t) { return t * t * t * (t * (t * 6 - 15) + 10); }   // smooth blend: no kinks
function noise(x, y) {
  const ix = Math.floor(x), iy = Math.floor(y);                   // grid square we are in
  const u = ease(x - ix), v = ease(y - iy);                       // position inside it
  const a = hash(ix, iy), b = hash(ix + 1, iy), c = hash(ix, iy + 1), d = hash(ix + 1, iy + 1);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v; // blend the four corners
}

// ---------- Curl noise ----------
// Rolling DOWNHILL on the hilly map would collect all grains in the valleys.
// Curl noise moves each grain ALONG the contour lines instead (sideways to the
// slope): velocity = ( slope in y , minus slope in x ). Such a flow has no
// sources and no sinks, so grains swirl like smoke without bunching up or
// leaving holes. The slopes are measured by looking a small step E each way.
const E = 0.01;
function curl(x, y, t, out) {
  const sx = x * SCALE + t * 0.05, sy = y * SCALE - t * 0.08;     // the map drifts slowly with time
  const slopeY = (noise(sx, sy + E) - noise(sx, sy - E)) / (2 * E);
  const slopeX = (noise(sx + E, sy) - noise(sx - E, sy)) / (2 * E);
  out[0] = slopeY * FLOW;
  out[1] = -slopeX * FLOW;
}
function smooth(t) { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); }   // 0 -> 1, gently

// ---------- State ----------
let canvas, ctx, layerEls = [], colours = [];
let W = 0, H = 0, dpr = 1;
let x, y, vx, vy, hx, hy;            // position, velocity and home of every grain (typed arrays)
let from = [], to = [];              // grains of layer L are numbers from[L] .. to[L]-1
let t = 0, intro = true, ghosted = [];
let raf = 0, last = 0, visible = true;
let pointer = null;                  // mouse position over the opening screen, or null
let tx = 0, ty = 0, ox = 0, oy = 0;  // parallax: target and current (-1 to 1)
let split = null, movers = [];       // letters of the name (GSAP SplitText)
const stop = new AbortController();  // removes every listener at once in destroy()
const flow = [0, 0];

// ---------- Where the grains belong ----------
// The layer outlines come from the drawing itself: each <path class="hb-layer">
// becomes a Path2D. A grid of points (a little shaken, so it looks natural) is
// laid over the drawing; every point that falls inside a layer is a grain's home.
function sample() {
  const box = hero.getBoundingClientRect();
  const view = svg.getBoundingClientRect();          // the visible part of the drawing
  const toScreen = svg.getScreenCTM();               // drawing units -> screen pixels
  if (!toScreen || view.width < 10) return [];
  const toDrawing = toScreen.inverse();
  const probe = document.createElement('canvas').getContext('2d');
  const homes = [];
  layerEls.forEach((el) => {
    const path = new Path2D(el.getAttribute('d'));
    const b = el.getBBox();                            // the layer's box, in drawing units
    const p1 = new DOMPoint(b.x, b.y).matrixTransform(toScreen);
    const p2 = new DOMPoint(b.x + b.width, b.y + b.height).matrixTransform(toScreen);
    const left = Math.max(p1.x, view.left), right = Math.min(p2.x, view.right);
    const list = [];
    for (let sy = p1.y; sy < p2.y; sy += GAP) {
      for (let sx = left; sx < right; sx += GAP) {
        const jx = sx + (Math.random() - 0.5) * GAP * 0.7;  // shake the grid a little
        const jy = sy + (Math.random() - 0.5) * GAP * 0.7;
        const d = new DOMPoint(jx, jy).matrixTransform(toDrawing);
        if (probe.isPointInPath(path, d.x, d.y)) list.push(jx - box.left, jy - box.top);
      }
    }
    homes.push(list);
  });
  return homes;
}

// Size the canvas to the opening screen and give every grain its home.
// fresh = true: grains start scattered over the screen (the build-up).
function measure(fresh) {
  const box = hero.getBoundingClientRect();
  W = box.width; H = box.height;
  dpr = Math.min(window.devicePixelRatio || 1, 2);     // sharp on high-density screens, but capped
  canvas.width = Math.round(W * dpr);
  canvas.height = Math.round(H * dpr);
  const keep = [ox, oy];
  hero.style.setProperty('--hx', 0);                    // measure the drawing where it rests
  hero.style.setProperty('--hy', 0);
  const homes = sample();
  hero.style.setProperty('--hx', keep[0]);
  hero.style.setProperty('--hy', keep[1]);
  const n = homes.reduce((sum, list) => sum + list.length / 2, 0);
  x = new Float32Array(n); y = new Float32Array(n); vx = new Float32Array(n); vy = new Float32Array(n);
  hx = new Float32Array(n); hy = new Float32Array(n);
  let i = 0;
  homes.forEach((list, L) => {
    from[L] = i;
    for (let k = 0; k < list.length; k += 2, i++) {
      hx[i] = list[k]; hy[i] = list[k + 1];
      x[i] = fresh ? Math.random() * W : hx[i];         // the build-up starts from a cloud of powder
      y[i] = fresh ? Math.random() * H * 0.8 : hy[i];   // spread over the upper part of the screen
    }
    to[L] = i;
  });
  return n;
}

function readColours() {   // the layer colours as the page shows them (light or dark)
  colours = layerEls.map((el) => getComputedStyle(el).fill);
}

// ---------- One step of the movement ----------
// Every frame: each grain follows the swirl (while it is still free), is pulled
// towards its home (a spring with damping), and is pushed away by the mouse.
// Returns true while anything still moves.
function step(dt) {
  t += dt;
  const e = 1 - Math.exp(-dt * 6);                     // parallax: glide towards the target
  ox += (tx - ox) * e; oy += (ty - oy) * e;
  hero.style.setProperty('--hx', ox.toFixed(3));
  hero.style.setProperty('--hy', oy.toFixed(3));
  let busy = Math.abs(tx - ox) + Math.abs(ty - oy) > 0.002;
  if (intro) {
    busy = true;
    layerEls.forEach((el, L) => {                      // a layer turns solid (faintly) as it lands
      if (!ghosted[L] && t > START + STAGGER * L + RAMP * 0.8) { el.style.opacity = GHOST; ghosted[L] = true; }
    });
    if (t > START + STAGGER * (layerEls.length - 1) + RAMP + 1) intro = false;
  }
  const r2 = REACH * REACH;
  for (let L = 0; L < layerEls.length; L++) {
    const pull = intro ? smooth((t - START - STAGGER * L) / RAMP) : 1;  // 0 = free, 1 = held at home
    const free = 1 - pull;
    for (let i = from[L]; i < to[L]; i++) {
      let ax = 0, ay = 0;
      if (free > 0) {                                  // drift with the swirl
        curl(x[i], y[i], t, flow);
        ax += (flow[0] * free - vx[i]) * 3 * free;
        ay += (flow[1] * free - vy[i]) * 3 * free;
      }
      ax += ((hx[i] - x[i]) * SPRING - vx[i] * DAMP) * pull;   // spring to home
      ay += ((hy[i] - y[i]) * SPRING - vy[i] * DAMP) * pull;
      if (pointer) {                                   // the mouse pushes grains away
        const dx = x[i] - pointer.x, dy = y[i] - pointer.y, d2 = dx * dx + dy * dy;
        if (d2 < r2) {
          const d = Math.sqrt(d2) || 1, f = PUSH * (1 - d / REACH) ** 2;
          ax += (dx / d) * f; ay += (dy / d) * f;
        }
      }
      vx[i] += ax * dt; vy[i] += ay * dt;              // speed changes by force x time,
      x[i] += vx[i] * dt; y[i] += vy[i] * dt;          // position by speed x time
      if (!busy && (vx[i] * vx[i] + vy[i] * vy[i] > 4 ||
          (!pointer && Math.abs(hx[i] - x[i]) + Math.abs(hy[i] - y[i]) > 0.25))) busy = true;
    }
  }
  return busy;
}

function draw() {
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);              // draw in screen pixels
  ctx.clearRect(0, 0, W, H);
  ctx.globalAlpha = 0.85 * (intro ? Math.min(1, t / 0.6) : 1);  // the powder fades in at the start
  const bx = ox * 8, by = oy * 3.2, s = GRAIN, h = s / 2;   // same shift as the drawing (site.css)
  for (let L = 0; L < layerEls.length; L++) {
    ctx.fillStyle = colours[L];
    for (let i = from[L]; i < to[L]; i++) ctx.fillRect(x[i] + bx - h, y[i] + by - h, s, s);
  }
}

// ---------- The animation loop: runs only while something moves ----------
function frame(now) {
  raf = 0;
  const dt = Math.min((now - last) / 1000, 1 / 30);    // seconds since the last frame (capped)
  last = now;
  const busy = step(dt);
  draw();
  if (busy && visible) raf = requestAnimationFrame(frame);   // still moving: next frame; else sleep
}
function wake() {
  if (!raf && visible && !document.hidden) { last = performance.now(); raf = requestAnimationFrame(frame); }
}
function sleep() { if (raf) { cancelAnimationFrame(raf); raf = 0; } }

// ---------- Mouse ----------
function onMove(ev) {
  if (ev.pointerType === 'touch') return;              // touch screens: no push
  const box = hero.getBoundingClientRect();
  pointer = { x: ev.clientX - box.left, y: ev.clientY - box.top };
  tx = -((pointer.x / W) * 2 - 1);                     // mouse right -> the part shifts left
  ty = -((pointer.y / H) * 2 - 1);
  moveLetters();
  wake();
}
function onLeave() {
  pointer = null; tx = 0; ty = 0;
  moveLetters();
  wake();
}

// ---------- Letters of the name (optional, very small movement) ----------
// GSAP SplitText puts each letter in its own <span>; screen readers still read
// the name as one word (aria: 'auto'). Each letter gets its own depth, so the
// letters drift apart by at most LETTERS pixels and come back.
function load(src) {
  return new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = src; s.onload = resolve; s.onerror = reject;
    document.head.appendChild(s);
  });
}
async function letters() {
  try { await load(GSAP); await load(SPLIT); } catch (err) { return; }   // without them: no letter movement
  const name = hero.querySelector('.hero-name');
  const { gsap, SplitText } = window;
  if (stop.signal.aborted || !name || !gsap || !SplitText) return;
  gsap.registerPlugin(SplitText);
  split = SplitText.create(name, { type: 'words,chars', tag: 'span', aria: 'auto' });
  movers = split.chars.map((ch, i) => ({
    depth: 0.35 + 0.65 * ((i * 0.618) % 1),          // a different depth for each letter
    x: gsap.quickTo(ch, 'x', { duration: 0.9, ease: 'power3' }),
    y: gsap.quickTo(ch, 'y', { duration: 0.9, ease: 'power3' }),
  }));
}
function moveLetters() {
  movers.forEach((m) => { m.x(tx * LETTERS * m.depth); m.y(ty * LETTERS * 0.5 * m.depth); });
}

// ---------- Start and stop ----------
function destroy() {   // back to the still picture (e.g. "reduce motion" switched on)
  sleep();
  stop.abort();
  if (canvas) canvas.remove();
  hero.classList.remove('hero--live');
  root.classList.remove('fx');
  layerEls.forEach((el) => el.style.removeProperty('opacity'));
  hero.style.removeProperty('--hx');
  hero.style.removeProperty('--hy');
  if (split) split.revert();
  movers = [];
}

function start() {
  if (!hero || !svg) { root.classList.remove('fx'); return; }
  const late = performance.now() > 2200;             // arrived late: the still is showing, skip the build-up
  layerEls = Array.from(svg.querySelectorAll('.hb-layer'));
  canvas = document.createElement('canvas');
  canvas.className = 'hero-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  hero.appendChild(canvas);
  ctx = canvas.getContext('2d');
  readColours();
  if (!ctx || !measure(!late)) { destroy(); return; }   // nothing to draw: keep the still
  intro = !late;
  hero.classList.add('hero--live');
  if (late) layerEls.forEach((el, L) => { el.style.opacity = GHOST; ghosted[L] = true; });

  const signal = stop.signal;
  hero.addEventListener('pointermove', onMove, { passive: true, signal });
  hero.addEventListener('pointerleave', onLeave, { passive: true, signal });
  // Pause when the opening screen is scrolled out of view or the tab is hidden.
  const seen = new IntersectionObserver((entries) => {
    visible = entries[0].isIntersecting;
    if (visible) wake(); else sleep();
  });
  seen.observe(hero);
  signal.addEventListener('abort', () => seen.disconnect());
  document.addEventListener('visibilitychange', () => (document.hidden ? sleep() : wake()), { signal });
  // New size (window resized): new homes; the grains jump straight to them.
  let timer = 0, size = [W, H];
  const resized = new ResizeObserver(() => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const box = hero.getBoundingClientRect();
      if (Math.abs(box.width - size[0]) < 1 && Math.abs(box.height - size[1]) < 1) return;
      intro = false;
      layerEls.forEach((el, L) => { el.style.opacity = GHOST; ghosted[L] = true; });
      if (!measure(false)) { destroy(); return; }
      size = [W, H];
      wake();
    }, 150);
  });
  resized.observe(hero);
  signal.addEventListener('abort', () => { resized.disconnect(); clearTimeout(timer); });
  // Light/dark switched: new colours. "Reduce motion" switched on: stop.
  matchMedia('(prefers-color-scheme: light)').addEventListener('change', () => { readColours(); wake(); }, { signal });
  matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', (ev) => { if (ev.matches) destroy(); }, { signal });

  wake();
  letters();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
else start();
