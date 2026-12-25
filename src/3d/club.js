// 3D-модель клуба на сайте. Собирается в site/assets/3d/club.js: см. README.md рядом.
// Страница грузит её только после нажатия «Открыть 3D».
import { gunzipSync } from 'fflate';
import { THREE, unpack, buildScene, toW, VIEWS, makeNav } from './scene.js';
const calm = matchMedia('(prefers-reduced-motion:reduce)');
const EYE = 1.65;
const TEX = ['lamps', 'light-inside', 'light-outside', 'tex-clad', 'tex-oak', 'tex-paving', 'tex-plain', 'tex-slat', 'tex-stone', 'tex-stonetile', 'tex-tile', 'tex-turf', 'tex-wood'];
const BIN = 440e3; // примерный вес club.bin, нужен только для полосы загрузки

// ---------- загрузка ----------
async function bytes(url, on) {
  const r = await fetch(url); if (!r.ok) throw new Error(url + ' ' + r.status);
  if (!r.body) return new Uint8Array(await r.arrayBuffer());
  const rd = r.body.getReader(), ch = []; let n = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; ch.push(value); n += value.length; on(n); }
  const out = new Uint8Array(n); let o = 0; for (const c of ch) { out.set(c, o); o += c.length; }
  return out;
}
// Картинка через fetch и data:, а не прямой ссылкой: так WebGL принимает её и в закрытой рамке просмотра, и при CSP сайта.
async function image(url) {
  const b = await bytes(url, () => {}); let s = ''; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192));
  return new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error(url)); i.src = 'data:image/webp;base64,' + btoa(s); });
}

let data, pics; // остаются в памяти: второй раз модель открывается сразу
async function load(url, bar) {
  const part = [0, 0], show = () => bar(Math.min(1, part[0] * .7 + part[1] * .3));
  if (!data) {
    let b = await bytes(url, (n) => { part[0] = Math.min(1, n / BIN); show(); });
    if (b[0] === 0x1f) b = gunzipSync(b); // страница просмотра хранит модель без сжатия, в JSON
    else if (b[0] === 0x7b) { const s = atob(JSON.parse(new TextDecoder().decode(b)).base64); b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); }
    data = unpack(b.byteOffset || b.byteLength !== b.buffer.byteLength ? b.slice().buffer : b.buffer);
  }
  part[0] = 1; let k = 0;
  pics ??= Object.fromEntries(await Promise.all(TEX.map(async (n) => { const i = await image(new URL(n + '.webp', url).href); part[1] = ++k / TEX.length; show(); return [n, i]; })));
}

const live = new WeakMap();
/** dlg: окно <dialog id="t3">; view: 'plan', 'outside', номер комнаты или имя ракурса */
export async function start(dlg, view) {
  const $ = (i) => dlg.querySelector('#t3-' + i), T = JSON.parse(dlg.dataset.t), box = $('load');
  if (live.has(dlg)) return live.get(dlg).open(view);
  box.hidden = false; $('lt').textContent = T.load; $('lb').hidden = false;
  try {
    await load(new URL(dlg.dataset.src, document.baseURI).href, (p) => $('lb').style.setProperty('--p', Math.round(p * 100) + '%'));
    if (live.has(dlg)) return;
    const cv = $('c'); let R;
    try { R = new THREE.WebGLRenderer({ canvas: cv, antialias: true, powerPreference: 'high-performance' }); } catch (e) { e.nogl = true; throw e; }
    R.toneMapping = THREE.ACESFilmicToneMapping; R.toneMappingExposure = data.exposure;
    const tex = {};
    for (const n of TEX) {
      const t = new THREE.Texture(pics[n]); t.colorSpace = THREE.SRGBColorSpace;
      if (n.startsWith('tex')) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = Math.min(8, R.capabilities.getMaxAnisotropy()); }
      if (n.startsWith('light')) { t.channel = 1; t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; }
      t.needsUpdate = true; tex[n] = t;
    }
    const v = run(data, buildScene(data, tex), R, $, T, dlg);
    live.set(dlg, v); box.hidden = true; v.open(view);
  } catch (e) { console.error(e); $('lt').textContent = e.nogl ? T.nogl : T.fail; $('lb').hidden = true; }
}

// ---------- просмотр ----------
function run(D, M, R, $, T, dlg) {
  const cv = $('c'), stage = $('stage'), name = (id) => T.rooms[id - 1];
  const cam = new THREE.PerspectiveCamera(50, 1, 0.05, 420), G = M.groups, nav = makeNav(D.grid), SX = 'http://www.w3.org/2000/svg';
  let mode = '', dirty = true, W = 1, H = 1, cur = null, walk = null, tour = null, last = 0, on = false, loop = 0;
  const orb = { t: [16, 7, 1], az: 0, el: 0.2, d: 30 }, orbT = { t: [16, 7, 1], az: 0, el: 0.2, d: 30 };
  const me = { x: 16.2, y: 3, yaw: 0, pitch: 0, z: 1 };          // yaw: 0 смотрит вглубь (+Y), растёт вправо
  const portrait = () => W < H * 1.05;

  const z = D.ZC, pins = [];
  for (const r of D.rooms) {
    const e = document.createElement('div'), b = document.createElement('b'), s = document.createElement('span'), c = [(r.b[0] + r.b[2]) / 2, (r.b[1] + r.b[3]) / 2];
    b.textContent = r.id; s.textContent = name(r.id); e.append(b, s); $('pins').append(e);
    pins.push({ e, p: toW(r.id === 9 ? 21.6 : c[0], { 9: 2, 3: 10.6, 1: 7.4, 2: 11.2 }[r.id] ?? c[1], z) });
    const q = document.createElement('button'), n = document.createElement('b'); q.type = 'button'; q.dataset.r = r.id; n.textContent = r.id; q.append(n, name(r.id)); $('rooms').append(q);
  }

  // мини-план
  const el = (n, a, p) => { const e = document.createElementNS(SX, n); for (const k in a) e.setAttribute(k, a[k]); p?.append(e); return e; };
  const svg = el('svg', { viewBox: '-0.6 -0.6 33.2 16.2' }); $('map').append(svg);
  for (const w of D.walls) { let a = w.a[0]; const ops = w.ops.filter((o) => o[2] < .5).sort((p, q) => p[0] - q[0]); const seg = [];
    for (const o of ops) { seg.push([a, o[0], 1]); if (o[3] > 3.1) seg.push([o[0], o[1], 0]); a = o[1]; } seg.push([a, w.a[1], 1]);
    for (const [p, q, s] of seg) if (q > p) el('rect', w.ax === 'x' ? { x: p, y: 15 - w.c[1], width: q - p, height: w.c[1] - w.c[0], fill: s ? '#f6f3ec' : '#77736b' } : { x: w.c[0], y: 15 - q, width: w.c[1] - w.c[0], height: q - p, fill: s ? '#f6f3ec' : '#77736b' }, svg); }
  el('rect', { x: 10.9, y: 15 - 12.2, width: 6, height: 6, fill: 'none', stroke: '#e1030e', 'stroke-width': .5 }, svg);
  const dot = el('g', {}, svg); el('path', { d: 'M0 0L-2.4 -4.6A5.2 5.2 0 0 1 2.4 -4.6Z', fill: '#f6f3ec', opacity: .6 }, dot); el('circle', { r: 1, fill: '#e1030e', stroke: '#fff', 'stroke-width': .35 }, dot);

  // ---------- режимы ----------
  const fitPlan = () => { const t = Math.tan(cam.fov * Math.PI / 360), a = W / H; return portrait() ? Math.max(33 / (2 * t), 18.5 / (2 * t * a)) : Math.max(20.5 / (2 * t), 34.5 / (2 * t * a)); };
  function fov() {
    const a = W / H;
    cam.fov = mode === 'inside' ? Math.min(74, 2 * Math.atan(Math.tan(0.74) / a) * 180 / Math.PI) / me.z : mode === 'plan' ? 32 : 48;
    cam.aspect = a; cam.updateProjectionMatrix();
  }
  function setMode(m) {
    mode = m; const cut = m === 'plan';
    G.upper.visible = G.roof.visible = G.trees.visible = !cut; G.cap.visible = cut; $('pins').hidden = !cut; $('map').hidden = m !== 'inside';
    fov();
    if (m === 'plan') Object.assign(orbT, portrait() ? { t: [16, 7.2, 0], az: -1.38, el: 1.12, d: fitPlan() * 1.06 } : { t: [16, 6.6, 0], az: -.3, el: .86, d: fitPlan() });
    if (m === 'outside') Object.assign(orbT, portrait() ? { t: [25.8, 0, 3.1], az: 0.34, el: 0.03, d: 19 } : { t: [20.5, 1, 1.6], az: 0.45, el: 0.09, d: 25 });
    if (m !== 'inside') { Object.assign(orb, orbT, { t: [...orbT.t] }); orbT.t = [...orbT.t]; }
    for (const b of $('modes').querySelectorAll('[data-m]')) b.setAttribute('aria-pressed', b.dataset.m === m);
    where(true); tip(T.tips[m]);
    dirty = true;
  }
  let tipT; function tip(s) { $('tip').textContent = s; $('tip').style.opacity = 1; clearTimeout(tipT); tipT = setTimeout(() => { $('tip').style.opacity = 0; }, 6000); }
  const cutTo = (f) => { if (calm.matches) return f(); $('fade').style.opacity = 1; setTimeout(() => { f(); $('fade').style.opacity = 0; }, 190); };
  const view = (id) => { const [x, y, a, b] = VIEWS[id] ?? VIEWS.entry; return { x, y, yaw: Math.atan2(a - x, b - y), pitch: -0.1 }; };
  const roomAt = (x, y) => D.rooms.find((r) => x > r.b[0] - .06 && x < r.b[2] + .06 && y > r.b[1] - .06 && y < r.b[3] + .06);
  function where(force) {
    let id = 'o', a = T[mode] ?? T.front;
    if (mode === 'inside') {
      const r = roomAt(me.x, me.y), c = D.corridor;
      if (r) a = name(id = r.id); else if (me.x > c[0] - .1 && me.x < c[2] + .1 && me.y > c[1]) { id = 'k'; a = T.hall; } else a = T.front;
    }
    if (!force && id === cur) return; cur = id; $('where').textContent = a;
    for (const q of $('rooms').children) { const on = +q.dataset.r === id; if (on !== (q.getAttribute('aria-current') === 'true')) { q.setAttribute('aria-current', on); if (on) $('rooms').scrollTo({ left: q.offsetLeft - ($('rooms').clientWidth - q.offsetWidth) / 2, behavior: calm.matches ? 'auto' : 'smooth' }); } }
  }

  function goRoom(id) {
    stopTour(); const v = view(id);
    if (mode === 'inside' && !calm.matches) { const p = nav.path(me.x, me.y, v.x, v.y); if (p) return follow(p, v, 5.2); }
    cutTo(() => { walk = null; Object.assign(me, v, { z: 1 }); setMode('inside'); });
  }
  function follow(p, end, speed, done) {
    const len = []; let s = 0; for (let i = 1; i < p.length; i++) { s += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); len.push(s); }
    walk = { p, len, s: 0, tot: s, v: Math.max(speed, s / 7), end, turn: 0, done }; dirty = true;
  }
  const at = (w, s) => { let i = 0; while (i < w.len.length - 1 && w.len[i] < s) i++; if (!w.len.length) return w.p[0]; const a = w.p[i], b = w.p[i + 1], s0 = i ? w.len[i - 1] : 0, k = Math.min(1, Math.max(0, (s - s0) / (w.len[i] - s0 || 1))); return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k]; };
  const near = (a, b) => a + Math.atan2(Math.sin(b - a), Math.cos(b - a));

  // ---------- прогулка ----------
  const ROUTE = [9, 1, 2, 3, 8, 5, 7, 4, 6, 10];
  function startTour() {
    const go = () => { Object.assign(me, { x: 16.2, y: -4.5, yaw: 0, pitch: 0.02, z: 1 }); setMode('inside'); tour = { i: 0, wait: 0 }; next(); };
    $('tour').textContent = T.stop; cutTo(go);
  }
  function next() { if (!tour) return; if (tour.i >= ROUTE.length) return stopTour(); const v = view(ROUTE[tour.i++]), p = nav.path(me.x, me.y, v.x, v.y); if (!p) return next(); follow(p, v, 2.3, () => { if (tour) tour.wait = 2.4; }); if (tour) { walk.v = 2.3; } }
  function stopTour() { if (tour) { tour = null; walk = null; } $('tour').textContent = T.walk; }
  $('tour').onclick = () => tour ? stopTour() : startTour();

  for (const b of $('modes').querySelectorAll('[data-m]')) b.onclick = () => { if (b.dataset.m === 'inside') return goRoom('entry'); stopTour(); walk = null; cutTo(() => setMode(b.dataset.m)); };
  $('rooms').onclick = (e) => { const b = e.target.closest('button'); if (b) goRoom(+b.dataset.r); };
  $('map').onclick = (e) => { if (e.detail === 0) return; const q = $('map').getBoundingClientRect(), k = Math.min(q.width / 33.2, q.height / 16.2), x = (e.clientX - q.left - q.width / 2) / k + 16, y = 7.5 - (e.clientY - q.top - q.height / 2) / k; stopTour(); const p = nav.path(me.x, me.y, x, y); if (p) follow(p, null, 5.2); };

  // ---------- касания и мышь ----------
  const pt = new Map(); let g0 = null, moved = 0, t0 = 0;
  const pan = (dx, dy) => { const k = orbT.d * Math.tan(cam.fov * Math.PI / 360) * 2 / H, s = Math.sin(orbT.az), c = Math.cos(orbT.az), up = dy * k / Math.max(.35, Math.sin(orbT.el));
    orbT.t[0] = Math.min(36, Math.max(-4, orbT.t[0] - dx * k * c - up * s)); orbT.t[1] = Math.min(19, Math.max(-5, orbT.t[1] - dx * k * s + up * c)); };
  const zoom = (f) => { if (mode === 'inside') { me.z = Math.min(2.4, Math.max(.9, me.z * f)); fov(); } else orbT.d = Math.min(75, Math.max(7, orbT.d / f)); };
  const two = () => { const [a, b] = [...pt.values()]; return { d: Math.hypot(a.x - b.x, a.y - b.y), x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }; };
  cv.addEventListener('pointerdown', (e) => { cv.setPointerCapture?.(e.pointerId); pt.set(e.pointerId, { x: e.clientX, y: e.clientY }); if (pt.size === 1) { moved = 0; t0 = e.timeStamp; } else { moved = 99; g0 = two(); } });
  cv.addEventListener('pointermove', (e) => {
    const p = pt.get(e.pointerId); if (!p) return; const dx = e.clientX - p.x, dy = e.clientY - p.y; p.x = e.clientX; p.y = e.clientY; moved += Math.abs(dx) + Math.abs(dy);
    if (moved < 7) return;
    if (pt.size >= 2) { const n = two(); if (g0) { zoom(n.d / g0.d); if (mode !== 'inside') pan(n.x - g0.x, n.y - g0.y); } g0 = n; }
    else if (mode === 'inside') { if (tour) stopTour(); if (walk) walk.free = true; const k = cam.fov * Math.PI / 180 / H * 1.15; me.yaw -= dx * k; me.pitch = Math.min(1.1, Math.max(-1.1, me.pitch + dy * k)); }
    else if (e.buttons & 2 || e.shiftKey) pan(dx, dy);
    else { orbT.az -= dx * .0045; orbT.el = Math.min(1.5, Math.max(.03, orbT.el + dy * .005)); }
    dirty = true;
  });
  const up = (e) => { if (!pt.delete(e.pointerId)) return; g0 = pt.size >= 2 ? two() : null; if (e.type === 'pointerup' && moved < 7 && e.timeStamp - t0 < 450) tap(e); };
  cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
  cv.addEventListener('contextmenu', (e) => e.preventDefault());
  cv.addEventListener('wheel', (e) => { e.preventDefault(); zoom(Math.exp(-e.deltaY * .0012)); dirty = true; }, { passive: false });
  const ray = new THREE.Raycaster();
  function tap(e) {
    const q = cv.getBoundingClientRect(); ray.setFromCamera(new THREE.Vector2((e.clientX - q.left) / q.width * 2 - 1, 1 - (e.clientY - q.top) / q.height * 2), cam);
    const o = ray.ray.origin, d = ray.ray.direction;
    if (mode === 'plan') { const k = -(o.y - 1.2) / d.y, x = o.x + d.x * k, y = -(o.z + d.z * k), r = k > 0 && roomAt(x, y); if (r) goRoom(r.id); return; }
    if (mode !== 'inside') return;
    const h = ray.intersectObjects([G.base, G.site], true).find((i) => !i.object.material.transparent); if (!h || h.distance > 40) return;
    stopTour(); const p = nav.path(me.x, me.y, h.point.x, -h.point.z); if (p) follow(p, null, 3.4);
  }
  const keys = new Set();
  cv.addEventListener('keydown', (e) => { const k = e.code; if (/^Arrow|^Key[WASD]$|^Equal$|^Minus$/.test(k)) { e.preventDefault(); keys.add(k); if (mode === 'inside') { stopTour(); walk = null; } if (k === 'Equal') zoom(1.15); if (k === 'Minus') zoom(1 / 1.15); dirty = true; } });
  addEventListener('keyup', (e) => keys.delete(e.code)); addEventListener('blur', () => keys.clear());

  // ---------- кадр ----------
  function step(dt) {
    let live = false;
    if (keys.size) {
      const turn = (keys.has('ArrowRight') ? 1 : 0) - (keys.has('ArrowLeft') ? 1 : 0), ud = (keys.has('ArrowUp') ? 1 : 0) - (keys.has('ArrowDown') ? 1 : 0), f = (keys.has('KeyW') ? 1 : 0) - (keys.has('KeyS') ? 1 : 0), s = (keys.has('KeyD') ? 1 : 0) - (keys.has('KeyA') ? 1 : 0); live = true;
      if (mode === 'inside') { me.yaw += turn * dt * 1.6; me.pitch = Math.min(1.1, Math.max(-1.1, me.pitch + ud * dt)); const v = dt * 2.6, nx = me.x + (Math.sin(me.yaw) * f + Math.cos(me.yaw) * s) * v, ny = me.y + (Math.cos(me.yaw) * f - Math.sin(me.yaw) * s) * v; if (nav.free(nx, me.y)) me.x = nx; if (nav.free(me.x, ny)) me.y = ny; }
      else { orbT.az += turn * dt; orbT.el = Math.min(1.5, Math.max(.03, orbT.el + ud * dt * .8)); pan(-s * dt * 300, f * dt * 300); }
    }
    if (tour && tour.wait > 0) { live = true; tour.wait -= dt; if (tour.wait <= 0) next(); }
    if (walk) {
      live = true; const w = walk, ease = Math.min(1, .25 + w.s / 1.2, .25 + (w.tot - w.s) / 1.2); w.s = Math.min(w.tot, w.s + dt * w.v * ease);
      [me.x, me.y] = at(w, w.s); const left = w.tot - w.s, k = 1 - Math.exp(-dt * 4.2);
      if (!w.free) { const a = at(w, Math.min(w.tot, w.s + 1.4)); const goal = left < 1.2 && w.end ? w.end : Math.hypot(a[0] - me.x, a[1] - me.y) > .15 ? { yaw: Math.atan2(a[0] - me.x, a[1] - me.y), pitch: -.06 } : null; if (goal) { me.yaw += (near(me.yaw, goal.yaw) - me.yaw) * k; me.pitch += (goal.pitch - me.pitch) * k; } }
      if (left < .01 && (!w.end || w.free || Math.abs(near(me.yaw, w.end.yaw) - me.yaw) < .02)) { walk = null; w.done?.(); }
    }
    if (mode !== 'inside') { const k = calm.matches ? 1 : 1 - Math.exp(-dt * 12); let d = 0; const mv = (o, t, q) => { const v = t[q] - o[q]; d += Math.abs(v); o[q] += v * k; }; mv(orb, orbT, 'az'); mv(orb, orbT, 'el'); mv(orb, orbT, 'd'); for (const i of [0, 1, 2]) mv(orb.t, orbT.t, i); if (d > .002) live = true; }
    return live;
  }
  function place() {
    if (mode === 'inside') { const c = Math.cos(me.pitch); cam.up.set(0, 1, 0); cam.position.copy(toW(me.x, me.y, EYE)); cam.lookAt(toW(me.x + Math.sin(me.yaw) * c, me.y + Math.cos(me.yaw) * c, EYE + Math.sin(me.pitch))); dot.setAttribute('transform', `translate(${me.x.toFixed(2)} ${(15 - me.y).toFixed(2)}) rotate(${(me.yaw * 57.2958).toFixed(1)})`); where(); }
    else { const c = Math.cos(orb.el) * orb.d; cam.up.set(0, 1, 0); cam.position.copy(toW(orb.t[0] + Math.sin(orb.az) * c, orb.t[1] - Math.cos(orb.az) * c, Math.max(.4, orb.t[2] + Math.sin(orb.el) * orb.d))); cam.lookAt(toW(...orb.t)); }
  }
  const v3 = new THREE.Vector3();
  function frame(t) {
    if (!on) return; loop = requestAnimationFrame(frame); const dt = Math.min(.05, (t - last) / 1000 || 0); last = t;
    if (step(dt)) dirty = true; if (!dirty || document.hidden) return; dirty = false;
    place(); R.render(M.scene, cam);
    if (mode === 'plan') for (const p of pins) { v3.copy(p.p).project(cam); p.e.style.transform = `translate(${((v3.x + 1) * W / 2).toFixed(1)}px,${((1 - v3.y) * H / 2).toFixed(1)}px) translate(-50%,-50%)`; }
  }
  function size() { const w = stage.clientWidth, h = stage.clientHeight; if (!w || !h) return; const was = portrait(); W = w; H = h; R.setPixelRatio(Math.min(devicePixelRatio || 1, 2)); R.setSize(w, h, false); fov(); if (mode === 'plan' && was !== portrait()) setMode('plan'); else if (mode === 'plan') orbT.d = fitPlan(); dirty = true; }
  const watch = new ResizeObserver(size); watch.observe(stage); size();
  cv.addEventListener('webglcontextrestored', () => { dirty = true; });
  dlg.addEventListener('close', () => { on = false; cancelAnimationFrame(loop); stopTour(); walk = null; keys.clear(); pt.clear(); });
  return { open(v) {
    size(); walk = null; stopTour();
    if (v === 'plan' || v === 'outside') setMode(v); else { Object.assign(me, view(v), { z: 1 }); setMode('inside'); }
    if (!on) { on = true; last = 0; loop = requestAnimationFrame(frame); }
  } };
}
