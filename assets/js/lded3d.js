/* ==========================================================================
   lded3d.js: the 3D exploded view of a laser DED set-up (P1 project page).

   A generic laser DED head built from simple Three.js shapes (boxes, cones,
   cylinders, dots): laser with a soft glow, nozzle, powder stream, melt track,
   substrate, heater. As the visitor scrolls down, the parts move apart and the
   whole set-up turns a little; labels point at each part. Schematic only: not
   the IISc machine, no sizes, no settings, no data.

   Loaded only by the small script in the page head: large screens with a
   mouse, and only when "reduce motion" is off. Without this file the page
   shows the same parts as a still drawing (lded-head.svg).
   It draws only while something moves (scrolling); otherwise it sleeps. It
   also sleeps when the view is off screen or the tab is hidden.
   ========================================================================== */

import * as THREE from '/assets/vendor/three/three.module.js';

const root = document.documentElement;
const track = document.querySelector('.x3d');                // the tall scroll track
const view = track ? track.querySelector('.x3d-view') : null; // the sticky figure inside it
const stage = view ? view.querySelector('.x3d-stage') : null; // the box the 3D picture fills

// ---------- Settings (change the look here) ----------
const SPREAD = {            // how far each part moves when fully pulled apart (scene units, + = up)
  laser: 1.7, nozzle: 1.0, track: 0, substrate: -0.6, heater: -1.25,
};
const TURN_FROM = -0.6;     // turn of the set-up at the start of the scroll (radians, about -34 degrees)
const TURN_TO = 0.35;       // ... and at the end (about +20 degrees)
const TILT = 0.12;          // the set-up leans back a little, so the tops of the parts show
const SMOOTH = 7;           // how quickly the picture follows the scroll (higher = faster)
const GRAINS = 900;         // dots in the powder stream
const LABEL_GAP = 28;       // the closest two labels may sit (pixels)
const COLOURS = {           // temper palette (the same in dark and light)
  metal: '#5d626b', metal2: '#7b818b', dark: '#3d4148',
  straw: '#e2c25a', bronze: '#e0a060', glow: '#ffd36b',
  powderLight: '#a8592c',   // darker bronze for the grains on the white light-mode stage
};
const CAMERA_Z = [15.5, 18.5];  // camera distance: parts together, parts apart (it steps back to keep all in view)

// ---------- Small helpers ----------
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
function smooth(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }        // 0 -> 1, gently
function std(colour, extra = {}) {                                             // a plain metal-like surface
  return new THREE.MeshStandardMaterial({ color: colour, roughness: 0.5, metalness: 0.35, ...extra });
}
function anchor(parent, x, y, z) {                                              // an invisible point a label points at
  const a = new THREE.Object3D();
  a.position.set(x, y, z);
  parent.add(a);
  return a;
}
function edges(mesh, list) {                                                    // thin outline, like a drawing
  const line = new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry, 30),
    new THREE.LineBasicMaterial({ transparent: true, opacity: 0.35 }));
  mesh.add(line);
  list.push(line.material);
}
function dotTexture() {                                                         // a soft round dot for the grains
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, 'rgba(255,255,255,1)');
  r.addColorStop(0.55, 'rgba(255,255,255,0.9)');
  r.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = r;
  g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

// ---------- The glow around the laser beam ----------
// A see-through cylinder around the beam. Each point of its surface is bright where we look
// straight at it (the middle of the beam) and fades towards the edges: a cheap soft glow,
// no extra render passes. "f" = how directly that point faces us (1 = straight on).
function glowMaterial(colour, strength) {
  return new THREE.ShaderMaterial({
    uniforms: { colour: { value: new THREE.Color(colour) }, strength: { value: strength } },
    vertexShader: `
      varying vec3 vNormal;
      varying vec3 vView;
      void main() {
        vec4 p = modelViewMatrix * vec4(position, 1.0);
        vNormal = normalize(normalMatrix * normal);
        vView = normalize(-p.xyz);
        gl_Position = projectionMatrix * p;
      }`,
    fragmentShader: `
      uniform vec3 colour;
      uniform float strength;
      varying vec3 vNormal;
      varying vec3 vView;
      void main() {
        float f = abs(dot(normalize(vNormal), normalize(vView)));
        gl_FragColor = vec4(colour, pow(f, 3.0) * strength);
        #include <colorspace_fragment>
      }`,
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
  });
}

// ---------- Build the scene ----------
function build() {
  const scene = new THREE.Scene();
  const model = new THREE.Group();          // everything that turns
  model.position.x = -1.5;                  // left of centre: the labels go on the right
  model.rotation.x = TILT;
  scene.add(model);
  const lines = [];                         // outline materials (their colour follows dark/light)
  const parts = {};                         // key -> { group, base y, anchor }

  function part(key, y) {
    const group = new THREE.Group();
    group.position.y = y;
    model.add(group);
    parts[key] = { group, y };
    return group;
  }

  // Heater: a block with a glowing zig-zag wire on its front face
  const heater = part('heater', -1.5);
  const block = new THREE.Mesh(new THREE.BoxGeometry(5, 0.5, 2.8), std(COLOURS.dark));
  heater.add(block);
  edges(block, lines);
  const zig = new THREE.CurvePath();
  for (let i = 0; i < 14; i++) {
    const x0 = -2.1 + i * 0.3, x1 = x0 + 0.3;
    const y0 = i % 2 ? 0.12 : -0.12, y1 = -y0;
    zig.add(new THREE.LineCurve3(new THREE.Vector3(x0, y0, 1.42), new THREE.Vector3(x1, y1, 1.42)));
  }
  heater.add(new THREE.Mesh(new THREE.TubeGeometry(zig, 140, 0.035, 6),
    std(COLOURS.bronze, { emissive: COLOURS.bronze, emissiveIntensity: 0.45 })));
  parts.heater.anchor = anchor(heater, 2.5, 0, 0);

  // Substrate: a plate
  const substrate = part('substrate', -0.95);
  const plate = new THREE.Mesh(new THREE.BoxGeometry(5, 0.55, 2.8), std(COLOURS.metal));
  substrate.add(plate);
  edges(plate, lines);
  parts.substrate.anchor = anchor(substrate, 2.5, 0, 0);

  // Melt track: a rounded bead lying on the plate, ending in the glowing melt pool under the beam
  const trackG = part('track', -0.62);
  const bead = new THREE.Mesh(new THREE.CapsuleGeometry(0.13, 2.0, 6, 16),
    std(COLOURS.bronze, { roughness: 0.4 }));
  bead.rotation.z = Math.PI / 2;            // lie along x
  bead.position.x = -1.15;
  trackG.add(bead);
  const pool = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 12),
    new THREE.MeshStandardMaterial({ color: COLOURS.straw, emissive: COLOURS.straw, emissiveIntensity: 0.9 }));
  pool.scale.set(0.3, 0.11, 0.24);
  pool.position.y = 0.02;
  trackG.add(pool);
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({
    map: dotTexture(), color: COLOURS.glow, transparent: true, opacity: 0.55, depthWrite: false,
  }));
  halo.scale.set(1.3, 0.8, 1);
  trackG.add(halo);
  const warm = new THREE.PointLight(COLOURS.glow, 1.6, 4, 2);   // the pool lights its surroundings a little
  warm.position.y = 0.25;
  trackG.add(warm);
  parts.track.anchor = anchor(trackG, 0.32, 0.02, 0);

  // Nozzle: a cone narrowing towards the melt pool, with a collar on top (coaxial: the beam
  // runs down its middle, the powder leaves around the tip)
  const nozzle = part('nozzle', 0.95);
  const cone = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.3, 1.2, 40), std(COLOURS.metal2));
  nozzle.add(cone);
  edges(cone, lines);
  const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.25, 40), std(COLOURS.metal));
  collar.position.y = 0.725;
  nozzle.add(collar);
  edges(collar, lines);
  parts.nozzle.anchor = anchor(nozzle, 0.66, 0, 0);
  const tipLocal = -0.6;                    // the nozzle tip, relative to the nozzle's centre

  // Laser: a housing with a lens underneath
  const laser = part('laser', 2.5);
  const box = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.9, 1.0), std(COLOURS.metal2));
  laser.add(box);
  edges(box, lines);
  const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.2, 32), std(COLOURS.dark));
  lens.position.y = -0.55;
  laser.add(lens);
  parts.laser.anchor = anchor(laser, 0.65, 0, 0);
  const lensLocal = -0.65;                  // the bottom of the lens, relative to the laser's centre

  // Laser beam: a thin bright core and a soft glow, stretched every frame from lens to pool.
  // Both are made 1 unit tall, top at 0, so scale.y = length.
  const beam = new THREE.Group();
  model.add(beam);
  const coreGeo = new THREE.CylinderGeometry(0.03, 0.018, 1, 12, 1, true).translate(0, -0.5, 0);
  beam.add(new THREE.Mesh(coreGeo, new THREE.MeshBasicMaterial({ color: COLOURS.glow })));
  const glowGeo = new THREE.CylinderGeometry(0.3, 0.12, 1, 32, 1, true).translate(0, -0.5, 0);
  beam.add(new THREE.Mesh(glowGeo, glowMaterial(COLOURS.glow, 0.55)));

  // Powder stream: grains on a hollow cone, from a ring around the nozzle tip down to the
  // pool. Made 1 unit tall (top at 0), stretched every frame like the beam.
  const powder = new THREE.Group();
  model.add(powder);
  const pos = new Float32Array(GRAINS * 3);
  let seed = 7;
  const rand = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);     // repeatable random numbers
  for (let i = 0; i < GRAINS; i++) {
    const t = rand();                                   // 0 at the tip, 1 at the pool
    const a = rand() * Math.PI * 2;                     // angle around the beam
    const r = 0.36 * (1 - t) + 0.05 + (rand() - 0.5) * 0.06;
    pos.set([Math.cos(a) * r, -t, Math.sin(a) * r], i * 3);
  }
  const grainGeo = new THREE.BufferGeometry();
  grainGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const grainMat = new THREE.PointsMaterial({
    color: COLOURS.bronze, size: 0.055, map: dotTexture(), transparent: true, alphaTest: 0.2, depthWrite: false,
  });
  powder.add(new THREE.Points(grainGeo, grainMat));
  parts.powder = { group: powder, anchor: anchor(powder, 0.24, -0.5, 0) };

  // Light: soft light from the sky and the floor, one main lamp, one from behind for the outlines
  scene.add(new THREE.HemisphereLight(0xffffff, 0x30343a, 1.6));
  const key = new THREE.DirectionalLight(0xffffff, 2.2);
  key.position.set(4, 6, 6);
  scene.add(key);
  const rim = new THREE.DirectionalLight(0xbfd2ff, 1.2);
  rim.position.set(-5, 3, -6);
  scene.add(rim);

  const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 60);

  // Put every part where it belongs for a scroll position p (0 = together, 1 = fully apart)
  function pose(p) {
    const e = smooth((p - 0.06) / 0.62);              // parts move in the first two thirds
    for (const k of ['laser', 'nozzle', 'track', 'substrate', 'heater']) {
      parts[k].group.position.y = parts[k].y + SPREAD[k] * e;
    }
    model.rotation.y = TURN_FROM + (TURN_TO - TURN_FROM) * smooth(p);
    camera.position.set(0, 2.2, CAMERA_Z[0] + (CAMERA_Z[1] - CAMERA_Z[0]) * e);
    camera.lookAt(0, 0.8 - 0.25 * e, 0);
    // beam: from the bottom of the lens down to the pool
    const top = parts.laser.group.position.y + lensLocal;
    const bottom = parts.track.group.position.y + 0.02;
    beam.position.y = top;
    beam.scale.y = Math.max(0.01, top - bottom);
    // powder: from the nozzle tip down to the pool; the cone opens a little as it lifts
    const tip = parts.nozzle.group.position.y + tipLocal;
    powder.position.y = tip;
    powder.scale.set(1 + 0.25 * e, Math.max(0.01, tip - bottom), 1 + 0.25 * e);
    return e;
  }
  return { scene, camera, parts, pose, lines, grainMat };
}

// ---------- Run ----------
let renderer, world, canvas, svg, labelEls = [], leaders = [];
let target = 0, current = 0, raf = 0, last = 0, visible = true, W = 0, H = 0;
const stop = new AbortController();     // removes every listener at once in destroy()
const v = new THREE.Vector3();

// Where the scroll is: 0 when the sticky view first stops at the top, 1 when it lets go
function measure() {
  const box = track.getBoundingClientRect();
  const top = parseFloat(getComputedStyle(view).top) || 0;
  const travel = box.height - view.offsetHeight;
  target = travel > 0 ? clamp((top - box.top) / travel, 0, 1) : 0;
}

function wake() {
  if (!raf && visible && !document.hidden) { last = performance.now(); raf = requestAnimationFrame(frame); }
}

function frame(now) {
  raf = 0;
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  current += (target - current) * (1 - Math.exp(-dt * SMOOTH));   // follow the scroll, softly
  if (Math.abs(target - current) < 0.0005) current = target;
  draw();
  if (current !== target) raf = requestAnimationFrame(frame);       // still moving: next frame
}

function draw() {
  const e = world.pose(current);
  renderer.render(world.scene, world.camera);
  placeLabels(e);
}

// Labels: one column on the right; each at the height of its part, never closer than
// LABEL_GAP to the one above; a thin line runs from the part to its label.
function placeLabels(e) {
  const col = Math.round(W * 0.66);
  const spots = labelEls.map((el) => {
    world.parts[el.dataset.part].anchor.getWorldPosition(v).project(world.camera);
    return { el, x: (v.x + 1) / 2 * W, y: (1 - v.y) / 2 * H };
  });
  let lowest = -Infinity;
  spots.forEach((s) => {                                            // top to bottom, as listed
    s.ly = Math.max(s.y, lowest + LABEL_GAP);
    lowest = s.ly;
  });
  const fade = smooth((e - 0.25) / 0.45);                           // labels appear as parts separate
  spots.forEach((s, i) => {
    s.el.style.transform = `translate3d(${col + 10}px, ${(s.ly - 10).toFixed(1)}px, 0)`;
    s.el.style.opacity = fade.toFixed(3);
    const l = leaders[i];
    l.setAttribute('x1', (s.x + 6).toFixed(1));
    l.setAttribute('y1', s.y.toFixed(1));
    l.setAttribute('x2', col.toFixed(1));
    l.setAttribute('y2', s.ly.toFixed(1));
    l.style.opacity = fade.toFixed(3);
  });
  const hint = stage.querySelector('.x3d-hint');
  if (hint) hint.style.opacity = (1 - smooth(current / 0.12)).toFixed(3);   // "scroll down" fades out
}

// Dark or light page: the outline colour follows the page's muted text colour
function readColours() {
  const muted = getComputedStyle(root).getPropertyValue('--muted').trim() || '#8e8a82';
  world.lines.forEach((m) => m.color.set(muted));
  const light = matchMedia('(prefers-color-scheme: light)').matches;
  world.grainMat.color.set(light ? COLOURS.powderLight : COLOURS.bronze);
}

function resize() {
  W = stage.clientWidth;
  H = stage.clientHeight;
  if (!W || !H) return;
  renderer.setSize(W, H, false);                                    // false: CSS sets the canvas size
  world.camera.aspect = W / H;
  // keep the whole set-up in view on wider or narrower stages
  world.camera.fov = W / H < 1.4 ? 30 * Math.min(1.35, 1.4 / (W / H)) : 30;
  world.camera.updateProjectionMatrix();
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  measure();
  current = target;
  draw();
}

function destroy() {   // back to the still drawing (no WebGL, or "reduce motion" switched on)
  if (raf) cancelAnimationFrame(raf);
  raf = 0;
  stop.abort();
  if (renderer) { renderer.dispose(); renderer.forceContextLoss(); }
  if (canvas) canvas.remove();
  if (svg) svg.remove();
  if (track) track.classList.remove('x3d-live');
  stage && stage.querySelectorAll('.x3d-labels, .x3d-hint, .x3d-tag').forEach((el) => { el.hidden = true; });
  labelEls.forEach((el) => el.removeAttribute('style'));
  root.classList.remove('x3d-on');
}

function start() {
  if (!stage) { root.classList.remove('x3d-on'); return; }
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });   // alpha: the page colour shows through
  } catch (err) {
    destroy();                                                      // no WebGL here: keep the still drawing
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0x000000, 0);
  canvas = renderer.domElement;
  canvas.className = 'x3d-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  stage.appendChild(canvas);

  // leader lines: one SVG over the picture, one line per label
  svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'x3d-lines');
  svg.setAttribute('aria-hidden', 'true');
  stage.appendChild(svg);
  const list = stage.querySelector('.x3d-labels');
  labelEls = Array.from(list.querySelectorAll('li'));
  leaders = labelEls.map(() => svg.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'line')));
  stage.querySelectorAll('.x3d-labels, .x3d-hint, .x3d-tag').forEach((el) => { el.hidden = false; });

  world = build();
  readColours();
  track.classList.add('x3d-live');
  resize();

  const signal = stop.signal;
  window.addEventListener('scroll', () => { measure(); wake(); }, { passive: true, signal });
  // Sleep when the view is off screen or the tab is hidden
  const seen = new IntersectionObserver((entries) => {
    visible = entries[0].isIntersecting;
    if (visible) { measure(); wake(); }
  });
  seen.observe(track);
  signal.addEventListener('abort', () => seen.disconnect());
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { measure(); wake(); } }, { signal });
  const resized = new ResizeObserver(() => resize());
  resized.observe(stage);
  signal.addEventListener('abort', () => resized.disconnect());
  matchMedia('(prefers-color-scheme: light)').addEventListener('change', () => { readColours(); draw(); }, { signal });
  matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', (ev) => { if (ev.matches) destroy(); }, { signal });
  // a WebGL context can be lost (graphics driver reset): fall back to the still drawing
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); destroy(); }, { signal });
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
else start();
