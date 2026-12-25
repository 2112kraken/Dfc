// Сцена клуба: собирает геометрию из club.bin и модель света, рассчитанную заранее.
// Координаты модели: X вдоль фасада, Y вглубь, Z вверх. Всё в метрах.
import { ACESFilmicToneMapping, BackSide, BufferAttribute, BufferGeometry, Color, DoubleSide, FrontSide, Group, LinearFilter, Mesh, MeshBasicMaterial, PerspectiveCamera, Raycaster, RepeatWrapping, SRGBColorSpace, Scene, ShaderChunk, ShaderMaterial, SphereGeometry, Texture, Vector2, Vector3, WebGLRenderer } from 'three';
export const THREE = { ACESFilmicToneMapping, BackSide, BufferAttribute, BufferGeometry, Color, DoubleSide, FrontSide, Group, LinearFilter, Mesh, MeshBasicMaterial, PerspectiveCamera, Raycaster, RepeatWrapping, SRGBColorSpace, Scene, ShaderChunk, ShaderMaterial, SphereGeometry, Texture, Vector2, Vector3, WebGLRenderer }; // только нужное: иначе в сборку попадёт вся библиотека

// Цвет как у картинок сайта: чёрно-белое, и только красное остаётся красным.
THREE.ShaderChunk.colorspace_fragment += `
{ vec3 c_=clamp(gl_FragColor.rgb,0.,1.);float x_=max(c_.r,max(c_.g,c_.b)),n_=min(c_.r,min(c_.g,c_.b)),s_=(x_-n_)/(x_+1e-4);
  float r_=0.;
#ifdef DFC_RED
  r_=clamp((c_.r-max(c_.g,c_.b)*1.9)/.16,0.,1.)*clamp((s_-.55)/.15,0.,1.)*clamp((.42-(c_.g-c_.b)/(c_.r+1e-4)*1.6)/.12,0.,1.);
#endif
  float y_=pow(dot(c_,vec3(.38,.45,.17)),.86)*1.4;y_/=1.+max(y_-.75,0.);
  gl_FragColor.rgb=mix(y_*vec3(1.,.985,.97),vec3(min(c_.r*1.35,1.)*.92,min(c_.g*.35,.1),min(c_.b*.35,.12)),r_); }`;

// распаковка club.bin: см. pack.py
export function unpack(buf) {
  const hl = new DataView(buf).getUint32(0, true), o = 4 + hl;
  const data = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, hl)));
  const cols = (A, at, n, w, f) => { const a = new A(buf, o + at, n * w), r = new Float32Array(n * w); for (let c = 0; c < w; c++) for (let i = 0; i < n; i++) r[i * w + c] = f(a[c * n + i], c); return r; };
  for (const b of data.batches) {
    b.pos = cols(Uint16Array, b.p, b.n, 3, (v, c) => b.pl[c] + v * b.pk[c]);
    const q = new Int8Array(buf, o + b.q, b.n * 3); b.nor = new Int8Array(b.n * 4);
    for (let c = 0; c < 3; c++) for (let i = 0; i < b.n; i++) b.nor[i * 4 + c] = q[c * b.n + i];
    const x = new Uint16Array(buf, o + b.x, b.i); b.idx = new Uint16Array(b.i);
    for (let i = 0, s = 0; i < b.i; i++) b.idx[i] = s = (s + x[i]) & 65535;
    if (b.u !== undefined) b.uv = cols(Uint16Array, b.u, b.n, 2, (v, c) => b.ul[c] + v * b.uk[c]);
    if (b.v !== undefined) b.uv1 = cols(Uint16Array, b.v, b.n, 2, (v, c) => b.vl[c] + v * b.vk[c]);
    if (b.k !== undefined) { const k = new Uint8Array(buf, o + b.k, b.n * 3); b.col = new Uint16Array(b.n * 4).fill(65535); for (let c = 0; c < 3; c++) for (let i = 0; i < b.n; i++) { const v = k[c * b.n + i] / 255; b.col[i * 4 + c] = Math.round(v * v * 65535); } }
  }
  return data;
}

export function buildScene(data, tex) {
  const root = new THREE.Group();
  root.rotation.x = -Math.PI / 2; // Z вверх -> Y вверх
  const groups = {};
  const lamps = { value: tex.lamps };

  const material = (b) => {
    const m = data.mats[b.m], map = m.t ? tex['tex-' + m.t.toLowerCase()] : null;
    const col = new THREE.Color(m.c);
    if (b.c === 'G') return new THREE.MeshBasicMaterial({ color: b.m === 'glass_door' ? 0x9db4bb : 0x7f97a6, transparent: true, opacity: b.m === 'glass_door' ? 0.22 : 0.10, side: THREE.DoubleSide, depthWrite: false });
    if (b.c === 'E') {
      if (/^sign_/.test(b.m)) return new THREE.MeshBasicMaterial({ color: col, side: THREE.DoubleSide, toneMapped: false }); // цвета логотипа без изменений
      const k = { led: 1.7, led_amb: 1.5, exit: 1.2, screen: 0.8, fridge: 1.1, cap: 0.55, far: 0.5, mirror: 0.45 }[b.m] || 1;
      return new THREE.MeshBasicMaterial({ color: col.multiplyScalar(k), side: THREE.DoubleSide });
    }
    if (b.c === 'V') {
      const mt = new THREE.MeshBasicMaterial({ map, color: col.multiplyScalar(data.MV), vertexColors: true, side: THREE.DoubleSide });
      const gloss = (1 - m.r) * (0.08 + 0.3 * m.k);
      if (gloss > 0.03) sheen(mt, gloss, col.clone().multiplyScalar(1 / data.MV), m.k);
      return mt;
    }
    const out = b.c === 'S';
    const mt = new THREE.MeshBasicMaterial({ map, color: col, lightMap: out ? tex['light-outside'] : tex['light-inside'], lightMapIntensity: Math.PI * (out ? data.MS : data.ML), side: b.m === 'grass' ? THREE.FrontSide : THREE.DoubleSide });
    if (/^floor/.test(b.m)) mirrorFloor(mt, lamps, b.m === 'floor' ? 0.55 : 0.7);
    return mt;
  };
  for (const b of data.batches) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(b.pos, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(b.nor, 4, true));
    g.setIndex(new THREE.BufferAttribute(b.idx, 1));
    if (b.uv) g.setAttribute('uv', new THREE.BufferAttribute(b.uv, 2));
    if (b.uv1) g.setAttribute('uv1', new THREE.BufferAttribute(b.uv1, 2));
    if (b.col) g.setAttribute('color', new THREE.BufferAttribute(b.col, 4, true));
    const mt = material(b), c = new THREE.Color(data.mats[b.m].c);
    if (c.r > 2.5 * Math.max(c.g, c.b)) mt.defines = { DFC_RED: '' }; // тёплое дерево в сауне красным не считаем
    const mesh = new THREE.Mesh(g, mt);
    mesh.matrixAutoUpdate = false;
    if (b.c === 'G') mesh.renderOrder = 2;
    (groups[b.g] ??= new THREE.Group()).add(mesh);
  }
  for (const k in groups) root.add(groups[k]);
  const scene = new THREE.Scene();
  scene.add(root, sky());
  return { scene, root, groups };
}

// блик на металле, коже и пластике от потолочного света
function sheen(mt, k, tint, metal) {
  mt.onBeforeCompile = (s) => {
    s.uniforms.sk = { value: k };
    s.uniforms.st = { value: new THREE.Color(1, 0.86, 0.68).lerp(tint, metal * 0.4) };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vN;varying vec3 vW;').replace('#include <project_vertex>', '#include <project_vertex>\nvN=mat3(modelMatrix)*normal;vW=(modelMatrix*vec4(position,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vN;varying vec3 vW;uniform float sk;uniform vec3 st;').replace('#include <opaque_fragment>',
      `vec3 V_=normalize(cameraPosition-vW),N_=normalize(vN);if(dot(V_,N_)<0.)N_=-N_;
       vec3 R_=reflect(-V_,N_);float f_=.35+.65*pow(1.-max(dot(V_,N_),0.),4.);
       float up=smoothstep(.35,.95,R_.y);float band=.55+.45*sin(R_.x*9.+R_.z*7.);
       outgoingLight+=st*sk*f_*(up*band*1.5+.12)*clamp(dot(vColor.rgb,vec3(1.3)),0.,1.);
       #include <opaque_fragment>`);
  };
}
// отражение линейных светильников в полу
function mirrorFloor(mt, lamps, k) {
  mt.onBeforeCompile = (s) => {
    s.uniforms.lamps = lamps;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vM;varying vec3 vC;').replace('#include <project_vertex>', '#include <project_vertex>\nvM=position;vC=vec3(cameraPosition.x,-cameraPosition.z,cameraPosition.y);');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vM;varying vec3 vC;uniform sampler2D lamps;').replace('#include <opaque_fragment>',
      `vec3 I_=normalize(vM-vC);float c_=max(-I_.z,.02);vec2 h_=vM.xy+I_.xy/c_*3.4;
       float fr=.03+.6*pow(1.-c_,4.);vec2 q_=h_/vec2(32.,15.);
       vec3 l_=texture2D(lamps,q_,2.).rgb*step(0.,q_.x)*step(q_.x,1.)*step(0.,q_.y)*step(q_.y,1.);
       outgoingLight+=l_*fr*${k.toFixed(2)}*smoothstep(.02,.25,dot(texture2D(lightMap,vLightMapUv).rgb,vec3(.6)))*(.6+.6*diffuseColor.g/.2);
       #include <opaque_fragment>`);
  };
}
function sky() {
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, depthTest: false,
    vertexShader: 'varying vec3 d;void main(){d=position;vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position,1.);gl_Position=p.xyww;}',
    fragmentShader: 'varying vec3 d;void main(){float h=normalize(d).y;vec3 a=vec3(.03,.034,.04),b=vec3(.008,.01,.013),g=vec3(.004,.006,.007);vec3 c=mix(a,b,smoothstep(0.,.45,h));c=mix(g,c,smoothstep(-.004,.004,h));gl_FragColor=vec4(c,1.);\n#include <colorspace_fragment>\n}' });
  const s = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), m);
  s.frustumCulled = false; s.renderOrder = -1; s.name = 'sky';
  return s;
}

// ---- перевод координат и ракурсы ----
export const toW = (x, y, z) => new THREE.Vector3(x, z, -y);
export const VIEWS = { // откуда и куда смотрим, x и y в метрах
  1: [9.7, 9.5, 2.6, 4.6], 2: [12.3, 3.7, 14.3, 9.2], 3: [21.4, 3.9, 18.9, 11.6], 4: [26.7, 12.65, 23.3, 13.7], 5: [26.75, 6.6, 23.4, 4.4],
  6: [29.15, 11.0, 30.6, 14.6], 7: [29.0, 7.95, 30.9, 9.1], 8: [29.05, 5.75, 31.2, 4.4], 9: [17.0, 3.3, 11.9, 1.6], 10: [29.0, 2.0, 31.0, 2.9],
  turf: [18.3, 3.6, 20.6, 9], lounge: [26.6, 1.9, 19, 1.2], entry: [16.4, 2.7, 13.9, 8],
};

// ---- путь по залу: сетка 10 см, A* ----
export function makeNav(g) {
  const raw = Uint8Array.from(atob(g.bits), (c) => c.charCodeAt(0));
  const N = g.nx * g.ny, no = new Uint8Array(N);
  for (let i = 0; i < N; i++) no[i] = (raw[i >> 3] >> (7 - (i & 7))) & 1;
  const ix = (x) => Math.round((x - g.x0) / g.c), iy = (y) => Math.round((y - g.y0) / g.c);
  const free = (a, b) => a >= 0 && b >= 0 && a < g.nx && b < g.ny && !no[b * g.nx + a];
  const snap = (x, y) => {
    const a = ix(x), b = iy(y);
    for (let r = 0; r < 40; r++) { let best = null, bd = 1e9;
      for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) if (Math.max(Math.abs(i), Math.abs(j)) === r && free(a + i, b + j)) { const d = i * i + j * j; if (d < bd) { bd = d; best = [a + i, b + j]; } }
      if (best) return best; }
    return null;
  };
  const clear = (p, q) => { const n = Math.ceil(Math.hypot(q[0] - p[0], q[1] - p[1]) * 2); for (let i = 0; i <= n; i++) if (!free(Math.round(p[0] + (q[0] - p[0]) * i / n), Math.round(p[1] + (q[1] - p[1]) * i / n))) return false; return true; };
  const path = (x0, y0, x1, y1) => {
    const s = snap(x0, y0), t = snap(x1, y1); if (!s || !t) return null;
    const S = s[1] * g.nx + s[0], E = t[1] * g.nx + t[0], cost = new Float64Array(N).fill(1e9), from = new Int32Array(N).fill(-1);
    const heap = [[0, S]]; cost[S] = 0;
    const push = (v) => { let i = heap.push(v) - 1; while (i) { const p = (i - 1) >> 1; if (heap[p][0] <= v[0]) break; heap[i] = heap[p]; i = p; } heap[i] = v; };
    const pop = () => { const r = heap[0], v = heap.pop(); if (heap.length) { let i = 0; for (;;) { let c = 2 * i + 1; if (c >= heap.length) break; if (c + 1 < heap.length && heap[c + 1][0] < heap[c][0]) c++; if (heap[c][0] >= v[0]) break; heap[i] = heap[c]; i = c; } heap[i] = v; } return r; };
    while (heap.length) { const [, u] = pop(); if (u === E) break; const a = u % g.nx, b = (u / g.nx) | 0;
      for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) { if ((!i && !j) || !free(a + i, b + j) || !free(a + i, b) || !free(a, b + j)) continue; const v = (b + j) * g.nx + a + i, c = cost[u] + Math.hypot(i, j); if (c < cost[v]) { cost[v] = c; from[v] = u; push([c + Math.hypot(a + i - t[0], b + j - t[1]), v]); } } }
    if (from[E] < 0 && S !== E) return null;
    let P = []; for (let u = E; u >= 0; u = from[u]) P.push([u % g.nx, (u / g.nx) | 0]); P.reverse();
    const Q = [P[0]]; let i = 0; while (i < P.length - 1) { let j = P.length - 1; while (j > i + 1 && !clear(P[i], P[j])) j--; Q.push(P[j]); i = j; }
    return Q.map(([a, b]) => [g.x0 + a * g.c, g.y0 + b * g.c]);
  };
  return { path, free: (x, y) => free(ix(x), iy(y)) };
}
