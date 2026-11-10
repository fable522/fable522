// FABLE 5.2 — the film. Everything is a pure function of time, so any frame can be rendered alone.
import * as E from './engine.js';
import { FIGS, densify } from './figures.js';

const { clamp, lerp, ramp, smooth, sstep, bump, TAU, v3 } = E;

export const W = 1920, H = 1080, FPS = 30, DUR = 70, FRAMES = DUR * FPS;

// particle roles: [0,NTOP) top-spread beads, [NTOP,N0) leaf beads, [N0,N1) warp/edge beads,
// [N1,NFAR) local motes (constellation dust in the sky), [NFAR,N) far stars.
const N = 160000, NTOP = 50000, N0 = 90000, N1 = 120000, NMOTE = 12000, NFAR = N1 + NMOTE;
const NDUST = 2600, LEAVES = 5, LEAFN = (N0 - NTOP) / LEAVES, CONSTN = 11400, G = 1300;
const ROWS0 = 34, ROWS1 = 22, COLS0 = 28, COLS1 = 10;
const CW = 3.3, CL = 2.5, BW = 2.25, BL = 1.55, BY = 1.05, FLOOR = -0.55, RSKY = 60;
const D2R = Math.PI / 180, BARS = 131 / 1080;
const TCW = 2600, TCH = 800, TBASE = 460, TCY = 327;
const ORTHO = new Float32Array([2 / W, 0, 0, 0, 0, -2 / H, 0, 0, 0, 0, 1, 0, -1, 1, 0, 1]);

const dirAzAlt = (az, alt) => { az *= D2R; alt *= D2R; return [Math.sin(az) * Math.cos(alt), Math.sin(alt), -Math.cos(az) * Math.cos(alt)]; };
const CAMP = [0.8, 1.3, 3.6];
const TF = dirAzAlt(180, 19.3), TR = v3.norm(v3.cross(TF, [0, 1, 0])), TU = v3.cross(TR, TF);
const TD = 14, TP = v3.mad(CAMP, TF, TD), TFAR = v3.mad(CAMP, TF, 100);
const skyT = (az, alt) => v3.scale(dirAzAlt(az, alt), RSKY);
const BANDN = v3.norm([0.3, -0.35, -0.89]);

// ------------------------------------------------------------------ timeline
const CAM = [
  { t: 0, pos: [0, 0, 9.0], tgt: [0, 0, 0], fov: 32, fd: 9 },
  { t: 6.0, pos: [0, 0, 8.2], tgt: [0, 0, 0], fov: 32, fd: 8.2 },
  { t: 8.0, pos: [0, 2.3, 10.2], tgt: [0, 0, 0], fov: 36, fd: 10.4 },
  { t: 11.0, pos: [3.6, 7.2, 9.8], tgt: [0, -0.3, 0], fov: 38, fd: 12.6 },
  { t: 14.5, pos: [7.6, 4.6, 5.0], tgt: [0, 0.2, 0], fov: 38, fd: 10 },
  { t: 18.0, pos: [4.4, 2.6, 3.6], tgt: [0.2, 1.2, 0], fov: 33, fd: 5.5 },
  { t: 21.0, pos: [-0.6, 2.25, 4.3], tgt: [0.3, 1.3, -0.2], fov: 30, fd: 4.2 },
  { t: 24.0, pos: [-3.9, 3.2, 5.6], tgt: [0, 1.1, 0], fov: 34, fd: 6.9 },
  { t: 27.0, pos: [-3.0, 3.1, 6.2], tgt: [0, 1.2, 0], fov: 34, fd: 7.1 },
  { t: 30.5, pos: [0.4, 3.2, 6.6], tgt: [0, 1.3, 0], fov: 34, fd: 6.9 },
  { t: 33.2, pos: [2.3, 2.5, 5.2], tgt: [0, 1.7, 0], fov: 36, fd: 5.7 },
  { t: 35.2, pos: [1.5, 1.7, 4.3], tgt: [0.2, 6.5, -1.5], fov: 42, fd: 8 },
  { t: 37.0, pos: CAMP, tgt: skyT(-8, 58), fov: 46, fd: 60 },
  { t: 39.2, pos: CAMP, tgt: skyT(-20, 53.5), fov: 44, fd: 60 },
  { t: 41.6, pos: CAMP, tgt: skyT(-16, 53), fov: 43, fd: 60 },
  { t: 44.0, pos: CAMP, tgt: skyT(37, 47.5), fov: 44, fd: 60 },
  { t: 46.4, pos: CAMP, tgt: skyT(42, 47.5), fov: 43, fd: 60 },
  { t: 48.6, pos: CAMP, tgt: skyT(96, 51.5), fov: 44, fd: 60 },
  { t: 50.6, pos: CAMP, tgt: skyT(101, 51), fov: 43, fd: 60 },
  { t: 53.2, pos: CAMP, tgt: skyT(150, 32), fov: 62, fd: 40 },
  { t: 55.4, pos: CAMP, tgt: TFAR, fov: 72, fd: TD },
  { t: 57.0, pos: CAMP, tgt: TFAR, fov: 40, fd: TD },
  { t: 64.5, pos: v3.mad(CAMP, TF, 1.3), tgt: TFAR, fov: 40, fd: TD - 1.3 },
  { t: 70, pos: v3.mad(CAMP, TF, 1.9), tgt: TFAR, fov: 40, fd: TD - 1.9 },
];

const BASE = {
  nebAmt: 0.1, nebScale: 1.3, nebA: [0.05, 0.03, 0.12], nebB: [0.14, 0.06, 0.04], nebC: [0.02, 0.04, 0.10],
  band: 0, stars: 0, floor: 0, pool: 0, haze: 0, warp: 0, mirror: 0,
  pal: [[1.0, 0.88, 0.66], [1.0, 0.72, 0.44], [0.96, 0.56, 0.46], [0.62, 0.66, 1.0]],
  size: 0.013, aperture: 10, turb: 0.01, bright: 0.9, twinkle: 0.25, trail: 0.5,
  bloom: 0.2, thr: 0.8, rays: 0, streak: 0.4, ca: 0.0018, exposure: 1, vig: 0.9, grain: 0.035,
};
const LK = {
  prelude: { ...BASE, nebAmt: 0.1, nebScale: 1.4, size: 0.016, aperture: 30, turb: 0.02, twinkle: 0.3, trail: 0.45, streak: 0.5, vig: 0.95, grain: 0.04 },
  galaxy: { ...BASE, nebAmt: 0.55, nebScale: 1.1, nebA: [0.16, 0.07, 0.34], nebB: [0.50, 0.14, 0.22], nebC: [0.06, 0.16, 0.40], stars: 0.5,
    pal: [[1.0, 0.9, 0.72], [1.0, 0.62, 0.30], [0.98, 0.32, 0.46], [0.36, 0.50, 1.0]], aperture: 9, turb: 0.03, bright: 0.8, trail: 0.6, rays: 0.3, streak: 0.6, ca: 0.002 },
  weave: { ...BASE, nebAmt: 0.3, nebA: [0.06, 0.10, 0.26], nebB: [0.30, 0.10, 0.20], nebC: [0.04, 0.20, 0.26], stars: 0.3,
    pal: [[1.0, 0.80, 0.46], [1.0, 0.50, 0.34], [0.66, 0.42, 1.0], [0.30, 0.82, 0.92]], size: 0.014, aperture: 34, turb: 0.012, bright: 0.72, streak: 0.35, ca: 0.002 },
  book: { ...BASE, nebAmt: 0.22, nebA: [0.07, 0.06, 0.24], nebB: [0.26, 0.10, 0.10], nebC: [0.03, 0.10, 0.24], stars: 0.35, floor: 1, pool: 0.5, haze: 0.22, mirror: 0.32,
    pal: [[1.0, 0.93, 0.78], [1.0, 0.72, 0.36], [1.0, 0.46, 0.30], [0.42, 0.48, 1.0]], aperture: 14, turb: 0.006, bright: 0.72, rays: 0.4, streak: 0.3 },
  sky: { ...BASE, nebAmt: 0.5, nebScale: 1.0, nebA: [0.05, 0.07, 0.30], nebB: [0.30, 0.08, 0.26], nebC: [0.03, 0.13, 0.26], band: 0.8, stars: 0.7,
    pal: [[1.0, 0.94, 0.84], [0.84, 0.90, 1.0], [0.52, 0.66, 1.0], [1.0, 0.78, 0.42]], size: 0.010, aperture: 0, turb: 0, bright: 0.8, twinkle: 0.35, trail: 0, thr: 0.75 },
  warp: { ...BASE, nebAmt: 0.35, nebScale: 1.0, nebA: [0.08, 0.10, 0.36], nebB: [0.40, 0.12, 0.24], nebC: [0.05, 0.20, 0.34], band: 0.6, stars: 0.6, warp: 1,
    pal: [[1.0, 0.95, 0.84], [1.0, 0.80, 0.52], [0.70, 0.76, 1.0], [0.50, 0.62, 1.0]], size: 0.011, aperture: 0, turb: 0, bright: 0.5, trail: 0.88, bloom: 0.2, rays: 0.3, streak: 0.5, ca: 0.005 },
  title: { ...BASE, nebAmt: 0.6, nebScale: 1.1, nebA: [0.10, 0.07, 0.34], nebB: [0.50, 0.16, 0.14], nebC: [0.08, 0.14, 0.36], band: 0.5, stars: 0.8,
    pal: [[1.0, 0.95, 0.82], [1.0, 0.74, 0.40], [1.0, 0.50, 0.34], [0.55, 0.64, 1.0]], size: 0.012, aperture: 5, turb: 0.006, bright: 0.6, twinkle: 0.4, trail: 0.5, bloom: 0.15, rays: 0.25, streak: 0.35, ca: 0.0018 },
};
LK.end = { ...LK.title, nebAmt: 0.3, rays: 0, streak: 0.3, twinkle: 0.3 };
const LOOKS = [
  { a: 0, b: 5.7, L: LK.prelude }, { a: 6.4, b: 14.6, L: LK.galaxy }, { a: 17.2, b: 21, L: LK.weave }, { a: 24.6, b: 33, L: LK.book },
  { a: 37.5, b: 50.9, L: LK.sky }, { a: 52.6, b: 55.4, L: LK.warp }, { a: 57, b: 64.0, L: LK.title }, { a: 66.6, b: 70, L: LK.end },
];
const mixv = (a, b, u) => (typeof a === 'number' ? a + (b - a) * u : a.map((v, i) => mixv(v, b[i], u)));
function lookFor(t) {
  for (let i = 0; i < LOOKS.length - 1; i++) {
    if (t <= LOOKS[i].b) return LOOKS[i].L;
    if (t < LOOKS[i + 1].a) {
      const u = smooth((t - LOOKS[i].b) / (LOOKS[i + 1].a - LOOKS[i].b)), o = {};
      for (const k in LOOKS[i].L) o[k] = mixv(LOOKS[i].L[k], LOOKS[i + 1].L[k], u);
      return o;
    }
  }
  return LOOKS[LOOKS.length - 1].L;
}

const MORPHS = [
  { t0: 6.0, t1: 10.6, from: 'dust', to: 'galaxy', ease: E.easeOutExpo, stag: 0.25, heat: 4 },
  { t0: 15.2, t1: 20.2, from: 'galaxy', to: 'sheet', ease: E.easeInOutCubic, stag: 0.7 },
  { t0: 21.5, t1: 26.2, from: 'sheet', to: 'book', ease: E.easeInOutCubic, stag: 0.6, coh: true },
  { t0: 33.4, t1: 37.8, from: 'book', to: 'sky', ease: E.easeInOutCubic, stag: 0.9 },
  { t0: 51.0, t1: 53.4, from: 'sky', to: 'warp', ease: E.easeInOutCubic, stag: 0.5 },
  { t0: 55.0, t1: 57.05, from: 'warp', to: 'title', ease: E.easeOutCubic, stag: 0.7, twist: 2.4 },
  { t0: 64.2, t1: 67.2, from: 'title', to: 'end', ease: E.easeInOutCubic, stag: 0.6 },
];

const TEXT1 = 'Once upon a prompt…';
const TYPE1 = [1.00, 1.14, 1.26, 1.41, 1.62, 1.80, 1.93, 2.05, 2.19, 2.40, 2.58, 2.80, 2.98, 3.10, 3.24, 3.36, 3.50, 3.63, 3.95];
const TEXT2 = 'What shall we write next?';
const TYPE2 = [];
{ let sp = 0; for (let k = 0; k < TEXT2.length; k++) { TYPE2.push(66.3 + 0.085 * k + 0.05 * sp); if (TEXT2[k] === ' ') sp++; } }
const typed = (arr, t) => { let n = 0; while (n < arr.length && arr[n] <= t) n++; return n; };
const TAG = 'WHERE EVERY PROMPT BECOMES A STORY';
const CAPS = [
  { t0: 8.4, t1: 13.8, num: 'I', title: 'THE SPARK', sub: 'every story begins with a single point of light' },
  { t0: 16.8, t1: 22.4, num: 'II', title: 'THE WEAVE', sub: 'thought becomes thread, and thread becomes form' },
  { t0: 27.6, t1: 33.0, num: 'III', title: 'THE PAGE', sub: 'language, logic, code and verse, bound as one' },
  { t0: 36.6, t1: 39.7, num: 'IV', title: 'THE FABLES', sub: 'old wisdom, written in new stars' },
];
const METEORS = [
  { t: 38.5, a: [10, 72], b: [34, 58] }, { t: 41.0, a: [-52, 64], b: [-30, 47] },
  { t: 45.7, a: [70, 62], b: [48, 44] }, { t: 49.5, a: [122, 68], b: [92, 60] },
];
const FT = {
  cap: (px, w = 500) => `${w} ${px}px Cinzel`,
  it: (px, w = 500) => `italic ${w} ${px}px "Cormorant Garamond"`,
  mono: (px, w = 300) => `${w} ${px}px "JetBrains Mono"`,
};
const CREAM = 'rgb(244,233,212)', GOLD = 'rgb(236,190,120)';

// ------------------------------------------------------------------ static particle parameters
const rnd = E.mulberry(5202);
const seed = new Float32Array(N * 4);
for (let i = 0; i < N * 4; i++) seed[i] = rnd();
const delay = new Float32Array(N), delayT = new Float32Array(N);
const pLayer = new Uint8Array(N), pRow = new Int16Array(N), pA = new Float32Array(N), pB = new Float32Array(N), pU = new Float32Array(N), pV = new Float32Array(N);
const rowB = (layer, k) => -0.84 + 1.68 * (k + 0.5) / (layer === 0 ? ROWS0 : ROWS1);
const colA = (layer, m) => (layer === 0 ? -1 + 2 * m / (COLS0 - 1) : m / (COLS1 - 1));
const tdelay = (layer, idx, kind) => { const s = Math.sin((layer + 1) * 127.1 + (idx + 3) * 311.7 + (kind * 5 + 1) * 74.7) * 43758.5453; return s - Math.floor(s); };
const wrap = (x, a, b) => { const r = b - a; return a + ((((x - a) % r) + r) % r); };
for (let i = 0; i < N; i++) {
  delay[i] = rnd(); pU[i] = rnd(); pV[i] = rnd();
  if (i < NTOP) { pLayer[i] = 0; pRow[i] = Math.floor(rnd() * ROWS0); pA[i] = rnd() * 2 - 1; pB[i] = rowB(0, pRow[i]); delayT[i] = tdelay(0, pRow[i], 0) * 0.86 + rnd() * 0.14; }
  else if (i < N0) { const l = 1 + Math.floor((i - NTOP) / LEAFN); pLayer[i] = l; pRow[i] = Math.floor(rnd() * ROWS1); pA[i] = rnd(); pB[i] = rowB(l, pRow[i]); delayT[i] = tdelay(l, pRow[i], 0) * 0.86 + rnd() * 0.14; }
  else if (i < N1) { const l = rnd() < 0.55 ? 0 : 1 + Math.floor(rnd() * LEAVES); pLayer[i] = l; pRow[i] = Math.floor(rnd() * (l === 0 ? COLS0 : COLS1)); pA[i] = colA(l, pRow[i]); pB[i] = rnd() * 2 - 1; delayT[i] = tdelay(l, pRow[i], 1) * 0.86 + rnd() * 0.14; }
  else delayT[i] = rnd();
}

// sky
const skyP = new Float32Array(N * 3), skyI = new Float32Array(N), skyH = new Float32Array(N), skyS = new Float32Array(N);
{
  const bx = v3.norm(v3.cross(BANDN, [0, 1, 0])), by = v3.cross(BANDN, bx);
  for (let i = 0; i < N; i++) {
    let d;
    if (rnd() < 0.42) {
      const a = rnd() * TAU, lat = E.gaussian(rnd) * 0.17, cl = Math.cos(lat), sl = Math.sin(lat), ca = Math.cos(a), sa = Math.sin(a);
      d = [(bx[0] * ca + by[0] * sa) * cl + BANDN[0] * sl, (bx[1] * ca + by[1] * sa) * cl + BANDN[1] * sl, (bx[2] * ca + by[2] * sa) * cl + BANDN[2] * sl];
      if (d[1] < -0.2) d = [-d[0], -d[1], -d[2]];
    } else {
      do { const z = rnd() * 2 - 1, a = rnd() * TAU, r = Math.sqrt(1 - z * z); d = [r * Math.cos(a), z, r * Math.sin(a)]; } while (d[1] < -0.2);
    }
    skyP[i * 3] = d[0] * RSKY; skyP[i * 3 + 1] = d[1] * RSKY; skyP[i * 3 + 2] = d[2] * RSKY;
    const u = rnd();
    skyI[i] = 0.10 + 0.25 * u + 1.9 * Math.pow(u, 7); skyS[i] = 5.5 + 30 * Math.pow(u, 6);
    skyH[i] = u > 0.92 ? (rnd() < 0.5 ? 0.02 + 0.1 * rnd() : 0.9 + 0.1 * rnd()) : 0.25 + 0.5 * rnd();
  }
}
// galaxy
const gR = new Float32Array(NFAR), gTh = new Float32Array(NFAR), gY = new Float32Array(NFAR), gI = new Float32Array(NFAR), gH = new Float32Array(NFAR), gW = new Float32Array(NFAR);
for (let i = 0; i < NFAR; i++) {
  const u = rnd(); let r, th, y, I, h;
  if (i >= N1) { r = 2.5 + 7 * Math.pow(rnd(), 0.8); th = rnd() * TAU; y = E.gaussian(rnd) * (1.2 + r * 0.25); I = 0.12 + 0.3 * rnd() * rnd(); h = 0.5 + 0.5 * rnd(); }
  else if (u < 0.15) { r = Math.abs(E.gaussian(rnd)) * 0.6; th = rnd() * TAU; y = E.gaussian(rnd) * 0.34 * Math.exp(-r * 0.7); I = 0.45 + 0.5 * rnd(); h = 0.02 + 0.22 * rnd(); }
  else if (u < 0.8) {
    const arm = Math.floor(rnd() * 2) + (rnd() < 0.28 ? 0.5 : 0);
    r = 0.55 + 5.6 * Math.pow(rnd(), 0.8);
    th = arm * Math.PI + 2.75 * Math.log(r / 0.55) + E.gaussian(rnd) * (0.16 + 0.1 / r); r += E.gaussian(rnd) * 0.1;
    y = E.gaussian(rnd) * 0.06 * (1 + 0.2 * r); const k = rnd();
    I = 0.2 + 0.55 * k * k; h = k > 0.85 ? 0.62 + 0.1 * rnd() : 0.42 + 0.55 * rnd();
  } else { r = 6.2 * Math.sqrt(rnd()); th = rnd() * TAU; y = E.gaussian(rnd) * 0.1; I = 0.1 + 0.2 * rnd(); h = 0.15 + 0.5 * rnd(); }
  gR[i] = r; gTh[i] = th; gY[i] = y; gI[i] = I; gH[i] = h; gW[i] = 0.42 / (0.7 + 0.35 * r);
}
const dustP = new Float32Array(NDUST * 3);
for (let i = 0; i < NDUST; i++) { dustP[i * 3] = (rnd() * 2 - 1) * 7.5; dustP[i * 3 + 1] = (rnd() * 2 - 1) * 3.4; dustP[i * 3 + 2] = -5 + rnd() * 11.5; }
const mote = new Float32Array(NMOTE * 3);
for (let i = 0; i < NMOTE; i++) { mote[i * 3] = (rnd() * 2 - 1) * 6.5; mote[i * 3 + 1] = -0.6 + rnd() * 4.6; mote[i * 3 + 2] = (rnd() * 2 - 1) * 5.5; }
const WL = 150;
const wRho = new Float32Array(N), wTh = new Float32Array(N), wZ = new Float32Array(N);
for (let i = 0; i < N; i++) { wRho[i] = 1.2 + 27 * Math.pow(rnd(), 1.5); wTh[i] = rnd() * TAU; wZ[i] = rnd() * WL; }
const warpDist = (t) => 330 * E.easeInOutCubic(ramp(51.0, 56.9, t));
// glyph embers
const gT = new Float32Array(G), gR0 = new Float32Array(G), gA0 = new Float32Array(G), gY0 = new Float32Array(G), gJ = new Float32Array(G), gJ2 = new Float32Array(G), gGl = new Float32Array(G), gRot = new Float32Array(G), gHu = new Float32Array(G);

// filled by Film.init*
const titleW = new Float32Array(N1 * 3), titleL = new Float32Array(N1), titleI = new Float32Array(N1), titleH = new Float32Array(N1), titleS = new Float32Array(N1), endW = new Float32Array(N1 * 3);
const cP = new Float32Array(CONSTN * 3), cF = new Uint8Array(CONSTN), cRev = new Float32Array(CONSTN), cKind = new Uint8Array(CONSTN), cMag = new Float32Array(CONSTN);

// ------------------------------------------------------------------ geometry helpers
let _x = 0, _y = 0, _z = 0, _i = 0, _h = 0;
function sheet(layer, an, b, t) {
  const ph = layer * 1.7;
  let x = an * CW * (1 - 0.05 * layer), z = b * CL * (1 - 0.04 * layer);
  x += 0.16 * Math.sin(0.7 * z + 0.6 * t + ph); z += 0.13 * Math.sin(0.9 * x - 0.5 * t + ph * 0.7);
  _x = x; _z = z;
  _y = 1.5 - 0.3 * layer + 0.34 * Math.sin(0.9 * x + 0.8 * t + ph) + 0.26 * Math.sin(1.25 * z - 1.05 * t + ph * 1.3 + 0.5 * x) + 0.07 * Math.sin(2.3 * x + 1.9 * z + 1.6 * t + ph);
}
const pageY = (s) => 0.34 * Math.pow(s, 0.42) * (1 - 0.42 * s * s);
const bookY = (t) => BY + 0.035 * Math.sin(t * 0.9);
const leafU = (l, t) => ramp(27.8 + (l - 1) * 1.25, 29.9 + (l - 1) * 1.25, t);
function leaf(l, s, u, by) {
  const ue = clamp(u * 1.3 - 0.3 * s), e = ue * ue * (3 - 2 * ue), be = Math.PI * e, d = s * BW, cb = Math.cos(be), sb = Math.sin(be);
  _x = d * cb; _y = by + d * sb * 0.95 + pageY(s) * cb * cb + 0.012 * lerp(LEAVES + 1 - l, l, e);
}
function textMask(a, row, layer) {
  const s = Math.abs(a);
  if (s < 0.11 || s > 0.92) return 0;
  const para = (row * 7 + layer * 3 + (a < 0 ? 5 : 0)) % 9;
  if (para === 0) return 0;
  if (para === 8 && s > 0.5) return 0;
  if (para === 1 && s < 0.18) return 0;
  const x = s * 31 + row * 7.31 + (a < 0 ? 17.7 : 0) + layer * 3.3;
  return Math.sin(x) + Math.sin(x * 2.31 + row) + Math.sin(x * 0.57 + 2 * row) > -1.0 ? 1 : 0;
}
function bookEdge(i, by) {
  const f = (i - N0) / (N1 - N0), k = i * 4, u = pU[i], v = pV[i], w = seed[k];
  const side = u < 0.5 ? -1 : 1;
  if (f < 0.3) { const lam = Math.floor(v * 10) / 9; _x = side * BW * (1 - 0.02 * (1 - lam)); _y = by + pageY(1) * lam; _z = (w * 2 - 1) * BL; _i = 0.28 + 0.3 * seed[k + 1]; _h = 0.1; }
  else if (f < 0.6) { const lam = Math.floor(seed[k + 1] * 10) / 9, s = w; _x = side * s * BW; _y = by + pageY(s) * lam; _z = (v < 0.5 ? -1 : 1) * BL; _i = 0.22 + 0.3 * seed[k + 2]; _h = 0.1; }
  else if (f < 0.86) {
    const XW = BW + 0.12, ZW = BL + 0.1, ins = seed[k + 1] < 0.7 ? 0 : 0.13, pr = v * 4, e = Math.floor(pr), q = pr - e;
    let x, z;
    if (e === 0) { x = lerp(0.04 + ins, XW - ins, q); z = -(ZW - ins); } else if (e === 1) { x = lerp(0.04 + ins, XW - ins, q); z = ZW - ins; }
    else if (e === 2) { x = XW - ins; z = lerp(-(ZW - ins), ZW - ins, q); } else { x = 0.04 + ins; z = lerp(-(ZW - ins), ZW - ins, q); }
    _x = side * x; _z = z; _y = by - 0.035 - (seed[k + 2] < 0.3 ? 0.05 : 0); _i = 0.3 + 0.4 * seed[k + 3]; _h = 0.45 + 0.2 * seed[k + 1];
  } else { const th = (u - 0.5) * 2.4; _x = 0.16 * Math.sin(th); _y = by - 0.035 - 0.07 * Math.cos(th); _z = (v * 2 - 1) * (BL + 0.1); _i = 0.25 + 0.3 * w; _h = 0.5; }
}
function farStar(out, i) {
  const o = i * 6, j = i * 3;
  out[o] = skyP[j]; out[o + 1] = skyP[j + 1]; out[o + 2] = skyP[j + 2]; out[o + 3] = skyI[i]; out[o + 4] = skyH[i]; out[o + 5] = skyS[i];
}
const RINGS = [2.9, 3.05, 3.9, 4.6, 4.75, 6.2, 6.32];
const sweepX = (t) => {
  const u = (t - 57.5) / 1.9; if (u > 0 && u < 1) return lerp(-7.5, 7.5, u);
  const u2 = (t - 61.6) / 2.2; if (u2 > 0 && u2 < 1) return lerp(-7.5, 7.5, u2);
  return -99;
};

// ------------------------------------------------------------------ particle shapes
const GEN = {
  dust(out, t) {
    const pull = E.easeInCubic(ramp(4.9, 6.0, t)), keep = 1 - pull;
    for (let i = 0; i < N; i++) {
      const o = i * 6, k = i * 4;
      if (i < NDUST) {
        const ph = seed[k + 3] * TAU, j = i * 3;
        out[o] = (dustP[j] + 0.25 * Math.sin(t * 0.21 + ph)) * keep;
        out[o + 1] = (dustP[j + 1] + 0.2 * Math.sin(t * 0.17 + ph * 1.7) + 0.03 * t) * keep;
        out[o + 2] = (dustP[j + 2] + 0.25 * Math.cos(t * 0.19 + ph * 0.6)) * keep;
        out[o + 3] = (0.22 + 0.7 * seed[k + 1]) * sstep(0, 2.5, t + seed[k] * 1.5); out[o + 4] = 0.1 + 0.5 * seed[k + 2]; out[o + 5] = 1.6;
      } else { out[o] = 0; out[o + 1] = 0; out[o + 2] = 0; out[o + 3] = 0; out[o + 4] = 0.2; out[o + 5] = 1; }
    }
  },
  galaxy(out, t) {
    const tau = t - 6;
    for (let i = 0; i < N; i++) {
      if (i >= NFAR) { farStar(out, i); continue; }
      const o = i * 6, th = gTh[i] + gW[i] * tau, r = gR[i];
      out[o] = r * Math.cos(th); out[o + 2] = r * Math.sin(th); out[o + 1] = gY[i] + 0.012 * r * r * Math.sin(th + 0.4);
      out[o + 3] = gI[i]; out[o + 4] = gH[i]; out[o + 5] = 1.5;
    }
  },
  sheet(out, t) {
    for (let i = 0; i < N; i++) {
      if (i >= NFAR) { farStar(out, i); continue; }
      const o = i * 6, k = i * 4;
      if (i >= N1) {
        const j = (i - N1) * 3, ph = seed[k + 3] * TAU;
        out[o] = mote[j] + 0.3 * Math.sin(t * 0.23 + ph); out[o + 1] = mote[j + 1] + 0.25 * Math.sin(t * 0.19 + ph * 1.7); out[o + 2] = mote[j + 2] + 0.3 * Math.cos(t * 0.21 + ph * 0.6);
        out[o + 3] = 0.15 + 0.5 * seed[k + 1] * seed[k + 1]; out[o + 4] = seed[k + 2]; out[o + 5] = 1.5; continue;
      }
      const l = pLayer[i], dirn = (pRow[i] & 1) ? 1 : -1;
      let an, b;
      if (i < N0) { b = pB[i]; an = l === 0 ? wrap(pA[i] + 0.025 * t * dirn, -1, 1) : wrap(pA[i] + 0.0125 * t * dirn, 0, 1) * 2 - 1; }
      else { an = l === 0 ? pA[i] : pA[i] * 2 - 1; b = wrap(pB[i] + 0.02 * t * dirn, -1, 1); }
      sheet(l, an, b, t);
      out[o] = _x; out[o + 1] = _y; out[o + 2] = _z;
      out[o + 3] = (0.22 + 0.45 * seed[k + 1]) * (l === 0 ? 1 : 0.6); out[o + 4] = i < N0 ? 0.02 + 0.3 * seed[k + 2] : 0.6 + 0.4 * seed[k + 2]; out[o + 5] = 1.3;
    }
  },
  book(out, t) {
    const by = bookY(t);
    for (let i = 0; i < N; i++) {
      if (i >= NFAR) { farStar(out, i); continue; }
      const o = i * 6, k = i * 4;
      let x, y, z, I, h, s = 1.2;
      if (i < NTOP) {
        const a = pA[i], row = pRow[i];
        x = a * BW; y = by + pageY(Math.abs(a)) + 0.004; z = pB[i] * BL + (seed[k + 3] - 0.5) * 0.012;
        const cur = ((t - 26 + (a < 0 ? 0 : 4.5)) * 3.8) % (ROWS0 + 12) - 4, dr = row - cur;
        I = textMask(a, row, 0) ? (0.2 + 0.45 * seed[k + 1]) * (1 + 2.4 * Math.exp(-dr * dr * 0.4)) : 0.02 * seed[k + 1];
        h = 0.02 + 0.1 * seed[k + 2];
      } else if (i < N0) {
        const l = pLayer[i], u = leafU(l, t);
        leaf(l, pA[i], u, by); x = _x; y = _y; z = pB[i] * BL + (seed[k + 3] - 0.5) * 0.012;
        I = textMask(pA[i], pRow[i], l) ? (0.18 + 0.4 * seed[k + 1]) * (1 + 1.3 * Math.sin(Math.PI * u)) : 0.02 * seed[k + 1];
        h = 0.04 + 0.16 * seed[k + 2];
      } else if (i < N1) { bookEdge(i, by); x = _x; y = _y; z = _z; I = _i; h = _h; s = 1.1; }
      else {
        const j = i - N1;
        if (j < NMOTE / 2) {
          const ri = Math.floor(pU[i] * RINGS.length), rr = RINGS[ri] + (seed[k] - 0.5) * 0.012, a = pV[i] * TAU + t * 0.06 * (ri % 2 ? 1 : -1);
          x = rr * Math.cos(a); z = rr * Math.sin(a); y = FLOOR + 0.004; I = 0.16 + 0.32 * seed[k + 1]; h = 0.3 + 0.15 * seed[k + 2]; s = 1.1;
        } else {
          const rr = 0.7 + 3.6 * pU[i], a = pV[i] * TAU + t * 0.1 * (seed[k] - 0.3), yy = (seed[k + 3] * 5.5 + t * (0.1 + 0.25 * seed[k + 1])) % 5.5;
          x = rr * Math.cos(a); z = rr * Math.sin(a); y = FLOOR + 0.1 + yy; I = (0.15 + 0.5 * seed[k + 1]) * Math.sin(Math.PI * yy / 5.5); h = 0.1 + 0.5 * seed[k + 2]; s = 1.4;
        }
      }
      out[o] = x; out[o + 1] = y; out[o + 2] = z; out[o + 3] = I; out[o + 4] = h; out[o + 5] = s;
    }
  },
  sky(out, t) {
    for (let i = 0; i < N; i++) {
      const j = i - N1;
      if (j < 0 || j >= CONSTN) { farStar(out, i); if (j < 0) out[i * 6 + 3] *= 0.45; continue; }
      const o = i * 6, k = i * 4, f = FIGS[cF[j]], p = ramp(f.t0, f.t0 + 2.6, t), vis = sstep(cRev[j] - 0.015, cRev[j] + 0.015, p);
      out[o] = cP[j * 3]; out[o + 1] = cP[j * 3 + 1]; out[o + 2] = cP[j * 3 + 2];
      if (cKind[j]) {
        const dt = Math.max(0, (p - cRev[j]) * 2.6);
        out[o + 3] = (1.5 + 3.2 * cMag[j]) * vis * (1 + 2 * Math.exp(-dt * 5)); out[o + 4] = 0.04 + 0.2 * seed[k + 2]; out[o + 5] = 30 + 38 * cMag[j];
      } else { out[o + 3] = (0.2 + 0.4 * seed[k + 1]) * vis; out[o + 4] = 0.92 + 0.08 * seed[k + 2]; out[o + 5] = 6 + 4 * seed[k]; }
    }
  },
  warp(out, t) {
    const dist = warpDist(t);
    for (let i = 0; i < N; i++) {
      const o = i * 6, k = i * 4;
      const z = (((wZ[i] - dist) % WL) + WL) % WL - 5, cx = wRho[i] * Math.cos(wTh[i]), cy = wRho[i] * Math.sin(wTh[i]);
      out[o] = CAMP[0] + TR[0] * cx + TU[0] * cy + TF[0] * z; out[o + 1] = CAMP[1] + TR[1] * cx + TU[1] * cy + TF[1] * z; out[o + 2] = CAMP[2] + TR[2] * cx + TU[2] * cy + TF[2] * z;
      out[o + 3] = (0.35 + 1.1 * seed[k + 1] * seed[k + 1]) * (1 - ramp(WL - 40, WL - 6, z)); out[o + 4] = seed[k + 2] * 0.75; out[o + 5] = 7;
    }
  },
  title(out, t) {
    const sw = sweepX(t);
    for (let i = 0; i < N; i++) {
      if (i >= N1) { farStar(out, i); continue; }
      const o = i * 6, j = i * 3, dx = titleL[i] - sw;
      out[o] = titleW[j]; out[o + 1] = titleW[j + 1]; out[o + 2] = titleW[j + 2];
      out[o + 3] = titleI[i] * (1 + 2.6 * Math.exp(-dx * dx / 0.35)); out[o + 4] = titleH[i]; out[o + 5] = titleS[i];
      const k = i * 4;
      if (seed[k + 2] < 0.16) {
        // embers shed from the letters and drift upward through the focal plane
        const life = (t * 0.2 + seed[k + 3]) % 1, rise = 1.7 * life * life + 0.25 * life;
        const sx = (seed[k] - 0.35) * 1.3 * life + 0.12 * Math.sin(t * 1.3 + seed[k + 1] * 40) * life, sz = (seed[k + 1] - 0.5) * 2.4 * life;
        out[o] += TU[0] * rise + TR[0] * sx + TF[0] * sz; out[o + 1] += TU[1] * rise + TR[1] * sx + TF[1] * sz; out[o + 2] += TU[2] * rise + TR[2] * sx + TF[2] * sz;
        out[o + 3] = (0.35 + 0.5 * seed[k]) * Math.sin(Math.PI * Math.min(1, life * 1.15)); out[o + 5] = 2.6 + 2.5 * life;
      }
    }
  },
  end(out, t) {
    for (let i = 0; i < N; i++) {
      if (i >= N1) { farStar(out, i); continue; }
      const o = i * 6, j = i * 3, k = i * 4;
      out[o] = endW[j]; out[o + 1] = endW[j + 1] + 0.12 * (t - 64.2); out[o + 2] = endW[j + 2];
      out[o + 3] = 0.05 + 0.16 * seed[k + 1]; out[o + 4] = titleH[i] + 0.2 * seed[k + 2]; out[o + 5] = 2.4;
    }
  },
};

function layoutTitle(x) {
  x.font = FT.cap(380, 600); x.letterSpacing = '34px'; const w1 = x.measureText('FABLE').width;
  x.font = FT.cap(380, 500); x.letterSpacing = '10px'; const w2 = x.measureText('5.2').width;
  x.letterSpacing = '0px';
  const gap = 110, total = w1 + gap + w2, x1 = (TCW - total) / 2;
  return { x1, x2: x1 + w1 + gap, total };
}
function drawTitleText(x, tl, f1, f2) {
  x.textBaseline = 'alphabetic'; x.textAlign = 'left';
  x.font = FT.cap(380, 600); x.letterSpacing = '34px'; x.fillStyle = f1; x.fillText('FABLE', tl.x1, TBASE);
  x.font = FT.cap(380, 500); x.letterSpacing = '10px'; x.fillStyle = f2; x.fillText('5.2', tl.x2, TBASE);
  x.letterSpacing = '0px';
}
function spacedWidth(x, s, ls) { let w = 0; for (const ch of s) w += x.measureText(ch).width + ls; return w - ls; }
function spaced(x, s, X, Y, ls, af) {
  let cx = X;
  for (let i = 0; i < s.length; i++) {
    const a = af(i);
    if (a > 0.003 && s[i] !== ' ') { x.globalAlpha = a; x.fillText(s[i], cx, Y); }
    cx += x.measureText(s[i]).width + ls;
  }
}
const GLYPHS = ['a', 'e', 'g', 'k', 'm', 'q', 'r', 's', 't', 'y', 'A', 'B', 'F', 'L', 'E', 'Q', 'R', 'S', 'W', '&', '?', '!', '§', '¶', '“', '”',
  '{', '}', '(', ')', '<', '>', '/', ';', '=', '+', '*', '#', '[', ']',
  'λ', '∑', '∫', 'π', '∞', '≠', '→', '∴', '√', 'Δ', 'Ω', 'θ', '♪', '♫', '0', '1', '2', '5', 'あ', '文', '語', '한', 'Я', 'Ж'];
function makeAtlas() {
  const c = document.createElement('canvas'); c.width = 1024; c.height = 1024;
  const x = c.getContext('2d');
  x.fillStyle = '#fff'; x.textAlign = 'center'; x.textBaseline = 'middle';
  GLYPHS.forEach((g, i) => {
    const fallback = '"Noto Serif CJK JP","Noto Sans CJK JP","DejaVu Serif","FreeSerif",serif';
    if (i < 26) x.font = `italic 600 92px "Cormorant Garamond",${fallback}`;
    else if (i < 40) x.font = `500 74px "JetBrains Mono",${fallback}`;
    else x.font = `500 80px "Cormorant Garamond",${fallback}`;
    x.fillText(g, (i % 8) * 128 + 64, Math.floor(i / 8) * 128 + 68);
  });
  return c;
}

// ------------------------------------------------------------------ the film
export class Film {
  constructor(canvas) {
    const gl = this.gl = E.createGL(canvas);
    this.cam = new E.Camera(W, H);
    this.parts = new E.Particles(gl, N, seed);
    this.lines = new E.Lines(gl, 60000);
    this.ui = new E.Lines(gl, 2000);
    this.sprites = new E.Sprites(gl, G, makeAtlas());
    this.post = new E.Post(gl, W, H);
    this.ov = document.createElement('canvas'); this.ov.width = W; this.ov.height = H;
    this.octx = this.ov.getContext('2d', { willReadFrequently: true });
    this.ovTex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.ovTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    this.bufA = new Float32Array(N * 6); this.bufB = new Float32Array(N * 6);
    this.initTitle(); this.initFigures(); this.initText(); this.initGlyphs();
    this.last = -100; this.preroll = 14; this.buildMs = 0; this.buildN = 0; this.ovGain = 1.3;
  }
  avgBuild() { return this.buildMs / Math.max(1, this.buildN); }

  initTitle() {
    const c = document.createElement('canvas'); c.width = TCW; c.height = TCH;
    const x = c.getContext('2d', { willReadFrequently: true });
    const tl = this.tl = layoutTitle(x);
    drawTitleText(x, tl, '#fff', '#fff');
    const img = x.getImageData(0, 0, TCW, TCH).data, A = (px, py) => img[(py * TCW + px) * 4 + 3];
    const inside = [], edge = [];
    for (let py = 3; py < TCH - 3; py++) for (let px = 3; px < TCW - 3; px++) {
      if (A(px, py) > 128) {
        inside.push(py * TCW + px);
        if (A(px - 3, py) < 100 || A(px + 3, py) < 100 || A(px, py - 3) < 100 || A(px, py + 3) < 100) edge.push(py * TCW + px);
      }
    }
    if (!inside.length) throw new Error('title sampling failed (font not loaded?)');
    const ts = this.tscale = 11.2 / tl.total, r = E.mulberry(77);
    for (let i = 0; i < N1; i++) {
      const isEdge = r() < 0.24, list = isEdge ? edge : inside, idx = list[Math.floor(r() * list.length)];
      const px = (idx % TCW) + r() - 0.5, py = Math.floor(idx / TCW) + r() - 0.5;
      const lx = (px - TCW / 2) * ts, ly = (TCY - py) * ts, lz = E.gaussian(r) * (isEdge ? 0.025 : 0.07);
      for (let a = 0; a < 3; a++) {
        titleW[i * 3 + a] = TP[a] + TR[a] * lx + TU[a] * ly + TF[a] * lz;
        endW[i * 3 + a] = titleW[i * 3 + a] + E.gaussian(r) * (a === 1 ? 1.7 : 2.8) + TU[a] * 0.6;
      }
      const five = px > tl.x2 - 50;
      titleL[i] = lx; titleI[i] = isEdge ? 0.22 + 0.3 * r() : 0.09 + 0.17 * r();
      titleH[i] = five ? 0.3 + 0.16 * r() : 0.0 + 0.1 * r(); titleS[i] = isEdge ? 2.6 : 2.2;
    }
  }

  initFigures() {
    const kk = Math.tan(13 * D2R), r = E.mulberry(909);
    this.figs = FIGS.map((f) => {
      const c = dirAzAlt(f.az, f.alt), rt = v3.norm(v3.cross(c, [0, 1, 0])), up = v3.cross(rt, c);
      const toW = (x, y) => {
        const X = (x + f.off[0]) * kk, Y = (y + f.off[1]) * kk;
        const d = v3.norm([c[0] + rt[0] * X + up[0] * Y, c[1] + rt[1] * X + up[1] * Y, c[2] + rt[2] * X + up[2] * Y]);
        return [d[0] * RSKY, d[1] * RSKY, d[2] * RSKY];
      };
      const paths = f.paths.map((p) => {
        const d = densify(p), pts = new Float32Array(d.length * 3), cum = [0];
        d.forEach((q, j) => { pts.set(toW(q[0], q[1]), j * 3); if (j) cum.push(cum[j - 1] + Math.hypot(q[0] - d[j - 1][0], q[1] - d[j - 1][1])); });
        return { d, pts, cum, len: cum[cum.length - 1], w: p.w };
      });
      return { f, toW, paths, total: paths.reduce((s, p) => s + p.len, 0), stars: f.stars.map((s) => ({ p: toW(s[0], s[1]), mag: s[2] })), labelW: toW(f.label[0] - f.off[0], f.label[1] - f.off[1]), centerW: toW(0, 0) };
    });
    const per = CONSTN / this.figs.length;
    for (let j = 0; j < CONSTN; j++) {
      const fi = Math.min(this.figs.length - 1, Math.floor(j / per)), F = this.figs[fi], local = j - fi * per;
      cF[j] = fi;
      if (local < F.stars.length) {
        const s = F.stars[local];
        cP.set(s.p, j * 3); cKind[j] = 1; cMag[j] = s.mag; cRev[j] = 0.06 + 0.5 * local / F.stars.length;
        continue;
      }
      let pick = r() * F.total, pi = 0;
      while (pi < F.paths.length - 1 && pick > F.paths[pi].len) { pick -= F.paths[pi].len; pi++; }
      const P = F.paths[pi], dist = Math.min(pick, P.len);
      let sgi = 1; while (sgi < P.cum.length - 1 && P.cum[sgi] < dist) sgi++;
      const q = (dist - P.cum[sgi - 1]) / Math.max(1e-6, P.cum[sgi] - P.cum[sgi - 1]);
      const fx = lerp(P.d[sgi - 1][0], P.d[sgi][0], q) + E.gaussian(r) * 0.006, fy = lerp(P.d[sgi - 1][1], P.d[sgi][1], q) + E.gaussian(r) * 0.006;
      cP.set(F.toW(fx, fy), j * 3); cKind[j] = 0;
      cRev[j] = (dist / P.len + 0.6 * pi / (F.paths.length - 1)) / 1.6;
    }
  }

  initText() {
    const x = this.octx;
    x.font = FT.it(80); x.letterSpacing = '1px'; this.pw1 = [0];
    for (let k = 1; k <= TEXT1.length; k++) this.pw1.push(x.measureText(TEXT1.slice(0, k)).width);
    x.font = FT.it(64); this.pw2 = [0];
    for (let k = 1; k <= TEXT2.length; k++) this.pw2.push(x.measureText(TEXT2.slice(0, k)).width);
    x.font = FT.cap(24); x.letterSpacing = '6px'; this.numW = {};
    for (const c of CAPS) this.numW[c.num] = x.measureText(c.num).width;
    x.letterSpacing = '0px';
  }

  initGlyphs() {
    const r = E.mulberry(4242);
    for (let g = 0; g < G; g++) {
      const side = r() < 0.5 ? -1 : 1, s = 0.14 + 0.78 * r(), x0 = side * s * BW, z0 = (r() * 2 - 1) * 0.85 * BL;
      gT[g] = 27.5 + 7.9 * Math.sqrt(r()); gR0[g] = Math.hypot(x0, z0); gA0[g] = Math.atan2(z0, x0); gY0[g] = pageY(s) + 0.03;
      gJ[g] = r(); gJ2[g] = r(); gGl[g] = Math.floor(r() * 64); gRot[g] = (r() - 0.5) * 1.2; gHu[g] = r() < 0.75 ? 0.02 + 0.4 * r() : 0.6 + 0.2 * r();
    }
  }

  fillParticles(t) {
    let m = null;
    for (const q of MORPHS) if (t >= q.t0) m = q;
    const out = this.parts.data;
    if (!m) { GEN.dust(out, t); return; }
    if (t >= m.t1) { GEN[m.to](out, t); return; }
    const A = this.bufA, B = this.bufB;
    GEN[m.from](A, t); GEN[m.to](B, t);
    const p = (t - m.t0) / (m.t1 - m.t0), s = m.stag, dl = m.coh ? delayT : delay, ease = m.ease, heat = m.heat || 0, twist = m.twist || 0;
    for (let i = 0; i < N; i++) {
      const e = ease(clamp(p * (1 + s) - s * dl[i])), o = i * 6;
      let x = A[o] + (B[o] - A[o]) * e, y = A[o + 1] + (B[o + 1] - A[o + 1]) * e, z = A[o + 2] + (B[o + 2] - A[o + 2]) * e;
      let I = A[o + 3] + (B[o + 3] - A[o + 3]) * e;
      if (heat) I += B[o + 3] * heat * (1 - e) * (1 - e) * Math.min(1, e * 10);
      if (twist && e < 1 && i < N1) {
        // swirl in around the title axis
        const th = twist * (1 - e) * (0.4 + seed[i * 4]), c = Math.cos(th), sn = Math.sin(th);
        const vx = x - TP[0], vy = y - TP[1], vz = z - TP[2], kd = (vx * TF[0] + vy * TF[1] + vz * TF[2]) * (1 - c);
        const cx = TF[1] * vz - TF[2] * vy, cy = TF[2] * vx - TF[0] * vz, cz = TF[0] * vy - TF[1] * vx;
        x = TP[0] + vx * c + cx * sn + TF[0] * kd; y = TP[1] + vy * c + cy * sn + TF[1] * kd; z = TP[2] + vz * c + cz * sn + TF[2] * kd;
      }
      out[o] = x; out[o + 1] = y; out[o + 2] = z; out[o + 3] = I;
      out[o + 4] = A[o + 4] + (B[o + 4] - A[o + 4]) * e; out[o + 5] = A[o + 5] + (B[o + 5] - A[o + 5]) * e;
    }
  }

  // woven cloth threads that fold into the book's pages
  buildThreads(t) {
    const alpha = sstep(16.6, 19.8, t) * (1 - sstep(33.6, 35.4, t));
    if (alpha <= 0.002) return;
    const mb = ramp(21.5, 26.2, t), stag = 0.6, by = bookY(t), L = this.lines;
    const em = (d) => (mb <= 0 ? 0 : E.easeInOutCubic(clamp(mb * (1 + stag) - stag * d)));
    for (let layer = 0; layer <= LEAVES; layer++) {
      const R = layer === 0 ? ROWS0 : ROWS1, PT = layer === 0 ? 64 : 30, lf = layer === 0 ? 1 : 0.55;
      const u = layer ? leafU(layer, t) : 0, turning = layer ? Math.sin(Math.PI * u) : 0;
      for (let k = -1; k <= R; k++) {
        const edge = k < 0 || k >= R, b = edge ? (k < 0 ? -1 : 1) : rowB(layer, k), e = em(tdelay(layer, edge ? (k < 0 ? 90 : 91) : k, 0));
        let px = 0, py = 0, pz = 0, pi = 0;
        for (let j = 0; j < PT; j++) {
          const q = j / (PT - 1), a = layer === 0 ? q * 2 - 1 : q, an = layer === 0 ? a : a * 2 - 1;
          let x = 0, y = 0, z = 0;
          if (e < 1) { sheet(layer, an, b, t); x = _x; y = _y; z = _z; }
          if (e > 0) {
            let bx, byy;
            if (layer === 0) { bx = a * BW; byy = by + pageY(Math.abs(a)); } else { leaf(layer, a, u, by); bx = _x; byy = _y; }
            x += (bx - x) * e; y += (byy - y) * e; z += (b * BL - z) * e;
          }
          const sA = Math.abs(a), inText = sA > 0.1 && sA < 0.93;
          const ib = edge ? 0.5 : (inText ? (layer === 0 ? 0.07 : 0.06 + 0.12 * turning) : 0);
          const I = lerp(0.2 * lf, ib, e) * alpha;
          if (j > 0) L.seg(px, py, pz, x, y, z, 1.0, 0.72, 0.38, pi, I, 1.5);
          px = x; py = y; pz = z; pi = I;
        }
      }
      const C = layer === 0 ? COLS0 : COLS1, PC = 28;
      for (let m = 0; m < C; m++) {
        const a = colA(layer, m), an = layer === 0 ? a : a * 2 - 1, e = em(tdelay(layer, m, 1));
        const isEdge = layer === 0 ? (m === 0 || m === C - 1) : m === C - 1;
        const cr = lerp(0.5, 1.0, e), cg = lerp(0.56, 0.72, e), cb = lerp(1.0, 0.38, e);
        let px = 0, py = 0, pz = 0, pi = 0;
        for (let j = 0; j < PC; j++) {
          const b = -1 + 2 * j / (PC - 1);
          let x = 0, y = 0, z = 0;
          if (e < 1) { sheet(layer, an, b, t); x = _x; y = _y; z = _z; }
          if (e > 0) {
            let bx, byy;
            if (layer === 0) { bx = a * BW; byy = by + pageY(Math.abs(a)); } else { leaf(layer, a, u, by); bx = _x; byy = _y; }
            x += (bx - x) * e; y += (byy - y) * e; z += (b * BL - z) * e;
          }
          const I = lerp(0.17 * lf, isEdge ? 0.5 : 0, e) * alpha;
          if (j > 0) L.seg(px, py, pz, x, y, z, cr, cg, cb, pi, I, 1.5);
          px = x; py = y; pz = z; pi = I;
        }
      }
    }
  }

  // binding, page-block edges, ribbon
  buildBook(t) {
    const p = sstep(23.6, 26.6, t), a = 1 - sstep(33.6, 35.4, t);
    if (p <= 0.002 || a <= 0.002) return;
    const L = this.lines, by = bookY(t), XW = BW + 0.12, ZW = BL + 0.1;
    for (const side of [-1, 1]) {
      for (let lv = 1; lv <= 8; lv++) {
        const lam = lv / 9, x = side * BW * (1 - 0.02 * (1 - lam)), y = by + pageY(1) * lam;
        L.seg(x, y, -BL, x, y, lerp(-BL, BL, p), 1.0, 0.8, 0.5, 0.16 * a, 0.16 * a, 1.1);
        for (const end of [-1, 1]) {
          let px = 0, py = 0;
          for (let j = 0; j <= 14; j++) {
            const s = (j / 14) * p, xx = side * s * BW, yy = by + pageY(s) * lam;
            if (j) L.seg(px, py, end * BL, xx, yy, end * BL, 1.0, 0.8, 0.5, 0.11 * a, 0.11 * a, 1.0);
            px = xx; py = yy;
          }
        }
      }
      // cover boards
      for (const yo of [-0.035, -0.085]) {
        const y = by + yo, x0 = side * 0.05, x1 = side * lerp(0.05, XW, p), I = 0.5 * a;
        L.seg(x0, y, -ZW, x1, y, -ZW, 1.0, 0.56, 0.34, I, I, 1.6); L.seg(x0, y, ZW, x1, y, ZW, 1.0, 0.56, 0.34, I, I, 1.6);
        L.seg(side * XW, y, -ZW, side * XW, y, lerp(-ZW, ZW, p), 1.0, 0.56, 0.34, I, I, 1.6);
      }
      for (const z of [-ZW, ZW]) L.seg(side * XW, by - 0.035, z, side * XW, by - 0.085, z, 1.0, 0.56, 0.34, 0.4 * a * p, 0.4 * a * p, 1.4);
      // inner gilt rule on the board
      const ins = 0.13, yb = by - 0.034, I2 = 0.22 * a * p;
      L.seg(side * (XW - ins), yb, -(ZW - ins), side * (XW - ins), yb, ZW - ins, 1.0, 0.8, 0.45, I2, I2, 1.0);
    }
    // spine
    for (const z of [-ZW, ZW]) {
      let px = 0, py = 0;
      for (let j = 0; j <= 12; j++) {
        const th = (j / 12 - 0.5) * 2.4, x = 0.16 * Math.sin(th), y = by - 0.035 - 0.07 * Math.cos(th);
        if (j) L.seg(px, py, z, x, y, z, 1.0, 0.56, 0.34, 0.45 * a * p, 0.45 * a * p, 1.5);
        px = x; py = y;
      }
    }
    L.seg(0, by + 0.004, -BL, 0, by + 0.004, lerp(-BL, BL, p), 1.0, 0.82, 0.55, 0.3 * a, 0.3 * a, 1.2);
    // ribbon marker
    const R = [[0.03, by + 0.02, -0.5], [0.03, by + 0.02, BL], [0.05, by - 0.12, BL + 0.11], [0.04 + 0.03 * Math.sin(t * 1.1), by - 0.42, BL + 0.2], [0.02 + 0.06 * Math.sin(t * 1.1 + 0.8), by - 0.78, BL + 0.24]];
    for (let j = 1; j < R.length; j++) L.seg(R[j - 1][0], R[j - 1][1], R[j - 1][2], R[j][0], R[j][1], R[j][2], 1.0, 0.36, 0.28, 0.9 * a * p, 0.9 * a * p, 3.0);
  }

  // celestial dial engraved in light on the floor beneath the book
  buildFloor(t) {
    const a = sstep(22.6, 26.4, t) * (1 - sstep(34.0, 36.0, t));
    if (a <= 0.002) return;
    const L = this.lines, y = FLOOR + 0.003, cr = 1.0, cg = 0.74, cb = 0.42;
    const ring = (r, I, rot, dash) => {
      const n = 144;
      for (let j = 0; j < n; j++) {
        if (dash && (j % dash) >= dash / 2) continue;
        const a0 = rot + j / n * TAU, a1 = rot + (j + 1) / n * TAU;
        L.seg(r * Math.cos(a0), y, r * Math.sin(a0), r * Math.cos(a1), y, r * Math.sin(a1), cr, cg, cb, I * a, I * a, 1.3);
      }
    };
    const r1 = t * 0.05, r2 = -t * 0.035, r3 = t * 0.08;
    ring(2.9, 0.24, 0, 0); ring(3.05, 0.12, 0, 0); ring(3.9, 0.16, 0, 0); ring(4.6, 0.22, 0, 0); ring(4.75, 0.1, 0, 0);
    ring(6.2, 0.14, r2, 6); ring(6.32, 0.07, 0, 0); ring(2.25, 0.16, r3, 12);
    for (let j = 0; j < 72; j++) {
      const an = r1 + j / 72 * TAU, c = Math.cos(an), s = Math.sin(an), ro = j % 6 === 0 ? 3.32 : 3.17, I = (j % 6 === 0 ? 0.3 : 0.16) * a;
      L.seg(3.05 * c, y, 3.05 * s, ro * c, y, ro * s, cr, cg, cb, I, I, 1.2);
    }
    for (let j = 0; j < 24; j++) {
      const an = r2 + j / 24 * TAU, c = Math.cos(an), s = Math.sin(an), I = 0.12 * a;
      L.seg(3.9 * c, y, 3.9 * s, 4.6 * c, y, 4.6 * s, cr, cg, cb, I, I, 1.2);
    }
    for (let j = 0; j < 12; j++) {
      const a0 = r1 * 0.6 + j / 12 * TAU, a1 = a0 + 5 / 12 * TAU, I = 0.07 * a;
      L.seg(4.6 * Math.cos(a0), y, 4.6 * Math.sin(a0), 4.6 * Math.cos(a1), y, 4.6 * Math.sin(a1), cr, cg, cb, I, I, 1.1);
    }
  }

  // star atlas: graticule, ecliptic, constellation figures, meteors
  buildSky(t) {
    const a = sstep(36.2, 39, t) * (1 - sstep(51.0, 52.6, t));
    if (a <= 0.002) return;
    const L = this.lines, cam = this.cam, R = RSKY;
    const P = (az, alt) => { const d = dirAzAlt(az, alt); return [d[0] * R, d[1] * R, d[2] * R]; };
    for (let alt = 20; alt <= 80; alt += 10) {
      const I = (alt % 30 === 0 ? 0.085 : 0.045) * a;
      let p0 = P(0, alt);
      for (let az = 3; az <= 360; az += 3) { const p1 = P(az, alt); L.seg(p0[0], p0[1], p0[2], p1[0], p1[1], p1[2], 0.55, 0.68, 1.0, I, I, 1.0); p0 = p1; }
    }
    for (let az = 0; az < 360; az += 15) {
      const I = (az % 45 === 0 ? 0.075 : 0.04) * a;
      let p0 = P(az, 12);
      for (let j = 1; j <= 20; j++) { const p1 = P(az, 12 + j * 3.7); L.seg(p0[0], p0[1], p0[2], p1[0], p1[1], p1[2], 0.55, 0.68, 1.0, I, I, 1.0); p0 = p1; }
    }
    // dashed ecliptic with degree ticks
    const en = v3.norm([0.35, 0.62, 0.7]), ex = v3.norm(v3.cross(en, [0, 1, 0])), ey = v3.cross(en, ex);
    const EP = (d, k) => { const c = Math.cos(d * D2R), s = Math.sin(d * D2R); return [(ex[0] * c + ey[0] * s + en[0] * k) * R, (ex[1] * c + ey[1] * s + en[1] * k) * R, (ex[2] * c + ey[2] * s + en[2] * k) * R]; };
    for (let d = 0; d < 360; d += 2) {
      if ((d / 2) % 2 === 0) { const p0 = EP(d, 0), p1 = EP(d + 2, 0); L.seg(p0[0], p0[1], p0[2], p1[0], p1[1], p1[2], 1.0, 0.76, 0.42, 0.2 * a, 0.2 * a, 1.2); }
      if (d % 10 === 0) { const p0 = EP(d, 0), p1 = EP(d, d % 30 === 0 ? 0.03 : 0.015); L.seg(p0[0], p0[1], p0[2], p1[0], p1[1], p1[2], 1.0, 0.76, 0.42, 0.26 * a, 0.26 * a, 1.1); }
    }
    // figures
    const fo = 1 - sstep(51.0, 52.4, t);
    this.figs.forEach((F) => {
      const p = ramp(F.f.t0, F.f.t0 + 2.6, t);
      if (p <= 0) return;
      const np = F.paths.length;
      F.paths.forEach((Pth, pi) => {
        const pj = clamp(p * 1.6 - 0.6 * pi / (np - 1)), lim = pj * Pth.len, I = (0.4 + 0.7 * Pth.w) * fo, pts = Pth.pts;
        for (let j = 1; j < Pth.cum.length; j++) {
          if (Pth.cum[j - 1] >= lim) break;
          let bx = pts[j * 3], byy = pts[j * 3 + 1], bz = pts[j * 3 + 2];
          const ax = pts[j * 3 - 3], ay = pts[j * 3 - 2], az = pts[j * 3 - 1];
          if (Pth.cum[j] > lim) { const q = (lim - Pth.cum[j - 1]) / (Pth.cum[j] - Pth.cum[j - 1]); bx = ax + (bx - ax) * q; byy = ay + (byy - ay) * q; bz = az + (bz - az) * q; }
          L.seg(ax, ay, az, bx, byy, bz, 1.0, 0.78, 0.45, I, I, 1.2 + 0.8 * Pth.w);
        }
      });
      // diffraction spikes on the principal stars
      const k = R / cam.projScale, rt = cam.right, up = cam.upv;
      F.stars.forEach((s, si) => {
        const rev = 0.06 + 0.5 * si / F.stars.length;
        if (p < rev) return;
        const dt = (p - rev) * 2.6, pop = 1 + 2 * Math.exp(-dt * 5), len = (9 + 26 * s.mag) * Math.sqrt(pop) * k;
        const I = (0.5 + 0.9 * s.mag) * (0.8 + 0.2 * Math.sin(t * 3.1 + si * 1.7)) * fo * Math.min(1, dt * 6), c = s.p;
        for (const sg of [-1, 1]) {
          L.seg(c[0], c[1], c[2], c[0] + rt[0] * len * sg, c[1] + rt[1] * len * sg, c[2] + rt[2] * len * sg, 1.0, 0.95, 0.85, I, 0, 1.3);
          L.seg(c[0], c[1], c[2], c[0] + up[0] * len * sg, c[1] + up[1] * len * sg, c[2] + up[2] * len * sg, 1.0, 0.95, 0.85, I, 0, 1.3);
        }
      });
      // survey reticle
      const rr = 1.95, n = 96, off = F.f.off;
      for (let j = 0; j < n * Math.min(1, p * 1.5); j++) {
        if (j % 24 >= 22) continue;
        const a0 = j / n * TAU + 0.13, a1 = (j + 1) / n * TAU + 0.13;
        const p0 = F.toW(rr * Math.cos(a0) - off[0], rr * 0.56 * Math.sin(a0) - off[1]), p1 = F.toW(rr * Math.cos(a1) - off[0], rr * 0.56 * Math.sin(a1) - off[1]);
        L.seg(p0[0], p0[1], p0[2], p1[0], p1[1], p1[2], 0.7, 0.8, 1.0, 0.1 * fo, 0.1 * fo, 1.0);
      }
    });
    for (const m of METEORS) {
      const u = (t - m.t) / 0.7;
      if (u <= 0 || u >= 1) continue;
      const u0 = Math.max(0, u - 0.14), h = P(lerp(m.a[0], m.b[0], u), lerp(m.a[1], m.b[1], u)), tl = P(lerp(m.a[0], m.b[0], u0), lerp(m.a[1], m.b[1], u0));
      L.seg(tl[0], tl[1], tl[2], h[0], h[1], h[2], 1.0, 0.96, 0.9, 0, 3.2 * Math.sin(Math.PI * u) * a, 2.2);
    }
  }

  buildUI(t) {
    const ui = this.ui, cam = this.cam;
    if (t < 6.03) {
      const n = typed(TYPE1, t), full = this.pw1[TEXT1.length], mv = sstep(4.5, 5.3, t);
      const cx = lerp(W / 2 - full / 2 + this.pw1[n] + 9, W / 2, mv), cy = lerp(H / 2 + 2, H / 2, mv), h = lerp(64, 3, mv);
      const typing = t >= TYPE1[0] - 0.05 && t <= TYPE1[TYPE1.length - 1] + 0.3;
      const vis = mv > 0 || typing || ((t * 1.25) % 1) < 0.55 ? 1 : 0;
      const charge = E.easeInCubic(ramp(5.15, 6.0, t)), I = (2.4 + 70 * charge) * vis * sstep(0.2, 0.9, t), wd = lerp(3.2, 4 + 12 * charge, mv);
      ui.seg(cx, cy - h / 2, 0, cx, cy + h / 2, 0, 1.0, 0.82, 0.58, I, I, wd);
    }
    for (const c of CAPS) {
      const a = bump(c.t0, c.t0 + 0.8, c.t1 - 0.9, c.t1, t);
      if (a <= 0.002) continue;
      const X = 168, Y = H - 131 - 150, x0 = X + this.numW[c.num] + 14, len = 300 * E.easeOutCubic((t - c.t0) / 1.6);
      ui.seg(x0, Y - 74, 0, x0 + len, Y - 74, 0, 0.93, 0.74, 0.47, 0.7 * a, 0.0, 1.2);
    }
    this.figs.forEach((F) => {
      const f = F.f, ts = f.t0 + 1.4, a = bump(ts, ts + 0.9, Math.min(ts + 4.6, 50.6), Math.min(ts + 5.4, 51.4), t);
      if (a <= 0.002) return;
      const p = cam.project(F.labelW);
      if (p[2] <= 0) return;
      const len = 420 * E.easeOutCubic((t - ts) / 1.4);
      ui.seg(p[0], p[1] - 34, 0, p[0] + len, p[1] - 34, 0, 0.93, 0.74, 0.47, 0.6 * a, 0.0, 1.1);
    });
    const ta = sstep(57.7, 59.0, t) * (1 - sstep(64.0, 65.2, t));
    if (ta > 0.002) {
      const p = cam.project(TP), dist = v3.dot(v3.sub(TP, cam.pos), cam.fwd), ss = cam.projScale / dist * this.tscale;
      const y = p[1] + (TBASE + 96 - TCY) * ss, e = E.easeOutCubic((t - 57.7) / 1.8), d = 14 * ss;
      for (const sg of [-1, 1]) ui.seg(p[0] + sg * 46 * ss, y, 0, p[0] + sg * lerp(46, 760, e) * ss, y, 0, 0.95, 0.76, 0.48, 0.9 * ta, 0.0, 1.3);
      const D = [[0, -d], [d, 0], [0, d], [-d, 0], [0, -d]];
      for (let j = 1; j < 5; j++) ui.seg(p[0] + D[j - 1][0], y + D[j - 1][1], 0, p[0] + D[j][0], y + D[j][1], 0, 0.95, 0.76, 0.48, 1.2 * ta, 1.2 * ta, 1.3);
    }
    if (t >= 66.2) {
      const n = typed(TYPE2, t), full = this.pw2[TEXT2.length], cx = W / 2 - full / 2 + this.pw2[n] + 8, cy = H / 2;
      const typing = t <= TYPE2[TYPE2.length - 1] + 0.3, vis = typing || (((t - 0.2) * 1.25) % 1) < 0.55 ? 1 : 0;
      ui.seg(cx, cy - 26, 0, cx, cy + 26, 0, 1.0, 0.82, 0.58, 2.4 * vis, 2.4 * vis, 3.0);
    }
  }

  buildSprites(t) {
    const S = this.sprites, d = S.data;
    let n = 0;
    if (t > 27.4 && t < 44) {
      const by = bookY(t);
      for (let g = 0; g < G; g++) {
        const age = t - gT[g];
        if (age <= 0 || age > 8.5) continue;
        const rise = 0.3 * age + 0.33 * age * age, col = smooth(ramp(0.2, 3.2, age)), spread = Math.max(0, rise - 7);
        const r = lerp(gR0[g], 0.22 + 0.5 * gJ[g], col) + 0.035 * spread * spread * (0.4 + gJ[g]);
        const ang = gA0[g] + (0.9 + 0.8 * gJ[g]) * age * col + 0.25 * rise, o = n * 8;
        d[o] = Math.cos(ang) * r; d[o + 1] = by + gY0[g] + rise; d[o + 2] = Math.sin(ang) * r;
        d[o + 3] = lerp(0.2, 0.07, ramp(0, 6, age)) * (0.6 + 0.8 * gJ2[g]);
        d[o + 4] = gGl[g]; d[o + 5] = gRot[g] + age * (gJ[g] - 0.5) * 1.2;
        d[o + 6] = ramp(0, 0.5, age) * (1 - ramp(5.5, 8.5, age)) * (0.5 + 0.8 * gJ2[g]); d[o + 7] = gHu[g];
        n++;
      }
    }
    S.n = n;
  }

  drawOverlay(t) {
    const x = this.octx, cam = this.cam;
    x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, W, H);
    x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; x.textBaseline = 'alphabetic'; x.textAlign = 'left'; x.letterSpacing = '0px';
    let used = false; this.ovGain = 1.3;

    if (t < 5.3) {
      const n = typed(TYPE1, t);
      if (n > 0) {
        used = true;
        x.font = FT.it(80); x.letterSpacing = '1px'; x.fillStyle = CREAM; x.globalAlpha = 1 - sstep(4.5, 5.25, t);
        x.fillText(TEXT1.slice(0, n), W / 2 - this.pw1[TEXT1.length] / 2, H / 2 + 26);
      }
    }
    for (const c of CAPS) {
      const a = bump(c.t0, c.t0 + 0.8, c.t1 - 0.9, c.t1, t);
      if (a <= 0.002) continue;
      used = true;
      const X = 168, Y = H - 131 - 150, u = t - c.t0;
      const sg = x.createRadialGradient(0, 0, 30, 0, 0, 640);
      sg.addColorStop(0, `rgba(0,0,0,${0.85 * a})`); sg.addColorStop(1, 'rgba(0,0,0,0)');
      x.save(); x.translate(X + 300, Y - 4); x.scale(1, 0.32); x.fillStyle = sg; x.fillRect(-640, -640, 1280, 1280); x.restore();
      x.shadowColor = 'rgba(0,0,0,0.85)'; x.shadowBlur = 14;
      x.font = FT.cap(24); x.letterSpacing = '6px'; x.fillStyle = GOLD; x.globalAlpha = a; x.fillText(c.num, X, Y - 66);
      x.font = FT.cap(52); x.letterSpacing = '0px'; x.fillStyle = CREAM;
      spaced(x, c.title, X, Y, lerp(30, 15, E.easeOutCubic(u / 2.2)), (i) => a * sstep(0.15 + i * 0.06, 0.75 + i * 0.06, u));
      x.font = FT.it(35); x.letterSpacing = '0.5px'; x.globalAlpha = a * 0.86 * sstep(0.9, 2.0, u);
      x.fillText(c.sub, X, Y + 54 + 10 * (1 - E.easeOutCubic((u - 0.9) / 1.2)));
      x.shadowColor = 'transparent'; x.shadowBlur = 0;
    }
    const skyA = sstep(36.6, 39, t) * (1 - sstep(51.0, 52.2, t));
    if (skyA > 0.01) {
      x.font = FT.mono(13); x.letterSpacing = '1px'; x.fillStyle = 'rgb(150,175,235)'; x.globalAlpha = 0.34 * skyA;
      for (const alt of [30, 40, 50, 60, 70]) for (let az = -180; az < 180; az += 30) {
        const d = dirAzAlt(az + 0.5, alt + 0.4), p = cam.project([d[0] * RSKY, d[1] * RSKY, d[2] * RSKY]);
        if (p[2] > 0 && p[0] > 30 && p[0] < W - 120 && p[1] > 150 && p[1] < H - 150) { x.fillText(`${alt}° · ${(az + 360) % 360}°`, p[0] + 5, p[1] - 6); used = true; }
      }
      this.figs.forEach((F) => {
        const f = F.f, ts = f.t0 + 1.4, a = bump(ts, ts + 0.9, Math.min(ts + 4.6, 50.6), Math.min(ts + 5.4, 51.4), t);
        if (a <= 0.002) return;
        const p = cam.project(F.labelW);
        if (p[2] <= 0) return;
        used = true;
        const u = t - ts, X = p[0], Y = p[1];
        x.shadowColor = 'rgba(0,0,0,0.8)'; x.shadowBlur = 12;
        x.font = FT.cap(19); x.letterSpacing = '7px'; x.fillStyle = GOLD; x.globalAlpha = a * 0.92; x.fillText('FABLE  ' + f.num, X, Y - 46);
        x.font = FT.cap(34); x.letterSpacing = '0px'; x.fillStyle = CREAM;
        spaced(x, f.name, X, Y + 6, 7, (i) => a * sstep(i * 0.035, 0.5 + i * 0.035, u));
        x.font = FT.it(32); x.letterSpacing = '0.5px'; x.globalAlpha = a * 0.86 * sstep(0.8, 1.8, u);
        x.fillText('“' + f.moral + '”', X, Y + 50);
        x.shadowColor = 'transparent'; x.shadowBlur = 0;
      });
    }
    const ta = sstep(56.95, 57.45, t) * (1 - sstep(64.0, 65.2, t));
    if (ta > 0.002) {
      used = true;
      const p = cam.project(TP), dist = v3.dot(v3.sub(TP, cam.pos), cam.fwd), ss = cam.projScale / dist * this.tscale;
      x.setTransform(ss, 0, 0, ss, p[0] - TCW / 2 * ss, p[1] - TCY * ss);
      const g1 = x.createLinearGradient(0, TBASE - 270, 0, TBASE); g1.addColorStop(0, 'rgb(255,250,238)'); g1.addColorStop(1, 'rgb(240,205,150)');
      const g2 = x.createLinearGradient(0, TBASE - 270, 0, TBASE); g2.addColorStop(0, 'rgb(255,226,170)'); g2.addColorStop(1, 'rgb(232,150,92)');
      x.shadowColor = 'rgba(0,0,0,0.75)'; x.shadowBlur = 30;
      x.globalAlpha = ta * 0.9; drawTitleText(x, this.tl, g1, g2);
      x.shadowColor = 'transparent'; x.shadowBlur = 0;
      const sx = sweepX(t);
      if (sx > -50) {
        const cx = TCW / 2 + sx / this.tscale, g = x.createLinearGradient(cx - 240, TBASE, cx + 240, TBASE - 270);
        g.addColorStop(0, 'rgba(255,255,255,0)'); g.addColorStop(0.5, 'rgba(255,255,255,0.95)'); g.addColorStop(1, 'rgba(255,255,255,0)');
        x.globalCompositeOperation = 'lighter'; x.globalAlpha = ta; drawTitleText(x, this.tl, g, g); x.globalCompositeOperation = 'source-over';
      }
      x.shadowColor = 'rgba(0,0,0,0.8)'; x.shadowBlur = 12;
      x.font = FT.cap(52, 400); x.letterSpacing = '0px'; x.fillStyle = CREAM;
      const u = t - 58.3, tw = spacedWidth(x, TAG, 22);
      spaced(x, TAG, TCW / 2 - tw / 2, TBASE + 196, 22, (i) => ta * sstep(i * 0.03, 0.6 + i * 0.03, u));
      x.font = FT.mono(30); x.letterSpacing = '9px'; x.textAlign = 'center'; x.fillStyle = GOLD; x.globalAlpha = ta * 0.6 * sstep(60.0, 61.2, t);
      x.fillText('claude-fable-5-2', TCW / 2, TBASE + 280); x.textAlign = 'left';
      x.shadowColor = 'transparent'; x.shadowBlur = 0;
      x.setTransform(1, 0, 0, 1, 0, 0);
      this.ovGain = 1.35 + 2.2 * Math.exp(-Math.max(0, t - 57) * 2.2);
    }
    if (t >= 66.2) {
      used = true;
      x.font = FT.it(64); x.letterSpacing = '1px'; x.fillStyle = CREAM; x.globalAlpha = 1;
      x.fillText(TEXT2.slice(0, typed(TYPE2, t)), W / 2 - this.pw2[TEXT2.length] / 2, H / 2 + 20);
      x.font = FT.cap(17); x.letterSpacing = '9px'; x.textAlign = 'center'; x.fillStyle = GOLD; x.globalAlpha = 0.62 * sstep(67.6, 68.8, t);
      x.fillText('IMAGINED · WRITTEN · RENDERED IN CODE BY FABLE 5.2', W / 2, H - 131 - 64); x.textAlign = 'left';
    }
    return used;
  }

  setCam(t) {
    const cam = this.cam;
    cam.pos = E.spline(CAM, t, 'pos'); cam.fov = E.spline(CAM, t, 'fov');
    const tg = E.spline(CAM, t, 'tgt'), hh = 0.0035 * v3.len(v3.sub(tg, cam.pos));
    cam.target = [tg[0] + hh * Math.sin(t * 0.83), tg[1] + hh * Math.sin(t * 0.61 + 1.3), tg[2] + hh * Math.sin(t * 0.47 + 2.1)];
    cam.roll = 0.006 * Math.sin(t * 0.37) * (1 - sstep(52, 55, t));
    cam.update();
    return E.spline(CAM, t, 'fd');
  }

  build(t, lite) {
    const T0 = performance.now(), gl = this.gl, cam = this.cam, S = this.S = {}, L = S.L = lookFor(t);
    this.setCam(t - 1 / FPS);
    const prev = { uPR: cam.right, uPU: cam.upv, uPF: cam.fwd, uPTanH: cam.tanH };
    const fd = this.setCam(t);
    // the camera only rotates between 37s and 57s, so reprojection blur is exact there
    S.mb = 0.5 * sstep(36.6, 37.2, t) * (1 - sstep(56.7, 57.0, t));
    S.mbU = { ...prev, uCamR: cam.right, uCamU: cam.upv, uCamF: cam.fwd, uTanH: cam.tanH, uAspect: W / H, uAmt: S.mb };

    const tb = t - 6.0, th = t - 57.0, charge = t < 6 ? E.easeInCubic(ramp(5.0, 6.0, t)) : 0;
    const eb = tb >= 0 ? Math.exp(-tb) : 0, eh = th >= 0 ? Math.exp(-th) : 0;
    S.flash = 1.3 * Math.pow(eb, 7) * (tb >= 0 ? 1 : 0) + 0.9 * Math.pow(eh, 5.5) * (th >= 0 ? 1 : 0);
    S.shock = [0.5, 0.5, 5, 0];
    if (tb >= 0 && tb < 4) { const p = cam.project([0, 0, 0]); S.shock = [p[0] / W, 1 - p[1] / H, 0.05 + tb * 0.5, 0.045 * Math.exp(-tb * 1.3)]; }
    else if (th >= 0 && th < 4) { const p = cam.project(TP); S.shock = [p[0] / W, 1 - p[1] / H, 0.05 + th * 0.55, 0.035 * Math.exp(-th * 1.4)]; }
    S.fade = sstep(0, 1.4, t) * (1 - sstep(69.1, 69.9, t));
    S.bars = BARS; S.thr = L.thr; S.bloom = L.bloom; S.exposure = L.exposure; S.vig = L.vig; S.grain = L.grain;
    S.ca = L.ca + 0.007 * (Math.pow(eb, 2.5) + Math.pow(eh, 2.5)) + 0.003 * charge;
    S.mirror = L.mirror; S.trail = Math.max(L.trail, tb >= 0 && tb < 2.5 ? 0.84 : 0);
    S.streakTint = [0.72, 0.82, 1.0];
    S.streak = L.streak + 2.2 * (Math.pow(eb, 2.2) + Math.pow(eh, 2.2)) + 1.4 * charge;
    S.rays = L.rays + 0.9 * charge + 1.3 * Math.pow(eb, 1.1) + 1.1 * Math.pow(eh, 1.4);

    let lw = t < 16 ? [0, 0, 0] : t < 44 ? [0, bookY(t) + 0.15, 0] : TP;
    const lp = cam.project(lw);
    if (lp[2] <= 0.1) S.rays = 0;
    S.light = [clamp(lp[0] / W, -0.6, 1.6), clamp(1 - lp[1] / H, -0.6, 1.6)];

    let glow = 0, glowRad = 0.3, glowCol = [1.0, 0.72, 0.45];
    if (t < 16.5) {
      glow = (0.035 * sstep(0.5, 3, t) + 1.6 * charge + (tb >= 0 ? 1.7 * Math.pow(eb, 2.6) + 0.3 * sstep(0, 2, tb) : 0)) * (1 - sstep(14.3, 16.5, t));
      glowRad = 0.16 + 0.2 * charge + (tb >= 0 ? 0.16 : 0);
    } else if (t < 37) { glow = 0.3 * sstep(23, 26.5, t) * (1 - sstep(34, 36.5, t)); glowRad = 0.33; glowCol = [1.0, 0.66, 0.36]; }
    else if (t > 54) { glow = 0.3 * sstep(54.5, 57, t) * (1 - sstep(64.2, 66.4, t)) + 1.2 * Math.pow(eh, 2); glowRad = 0.42; glowCol = [1.0, 0.62, 0.38]; }

    S.bgU = {
      uCamR: cam.right, uCamU: cam.upv, uCamF: cam.fwd, uCamPos: cam.pos, uTanH: cam.tanH, uAspect: W / H, uTime: t,
      uNebAmt: L.nebAmt, uNebScale: L.nebScale, uBand: L.band, uStars: L.stars, uFloor: L.floor, uFloorY: FLOOR, uPool: L.pool, uHaze: L.haze, uWarp: L.warp,
      uGlowRad: glowRad, uNebA: L.nebA, uNebB: L.nebB, uNebC: L.nebC, uBandN: BANDN, uGlow: [S.light[0], S.light[1], glow], uGlowCol: glowCol,
      uPoolCol: [1.0, 0.62, 0.34], uHazeCol: [0.20, 0.16, 0.42], uWarpC: [0.6, 0.7, 1.0],
    };
    const pal = L.pal.flat();
    S.partU = { uVP: cam.vp, uTime: t, uProj: cam.projScale, uFocus: fd, uAperture: L.aperture, uSize: L.size, uTurb: L.turb, uTwinkle: L.twinkle, uFloorY: FLOOR, uPal: pal };
    S.lineU = { uVP: cam.vp, uRes: [W, H], uFocus: fd, uAperture: L.aperture, uPersp: 1, uFloorY: FLOOR };
    S.uiU = { uVP: ORTHO, uRes: [W, H], uFocus: 1, uAperture: 0, uPersp: 0, uMirror: 0, uFloorY: 0, uBright: 1 };
    S.sprU = { uVP: cam.vp, uProj: cam.projScale, uFocus: fd, uAperture: L.aperture * 0.8, uBright: 1.0, uPal: pal };

    this.fillParticles(t); this.parts.upload();
    this.lines.reset(); this.ui.reset();
    this.buildThreads(t); this.buildBook(t); this.buildFloor(t); this.buildSky(t); this.buildUI(t);
    this.buildSprites(t); this.sprites.upload();
    S.ovOn = false; S.ovGain = 1;
    if (!lite) {
      S.ovOn = this.drawOverlay(t); S.ovGain = this.ovGain;
      if (S.ovOn) {
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.ovTex);
        gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, this.ov);
        gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      }
      this.buildMs += performance.now() - T0; this.buildN++;
    }
  }

  drawContent() {
    const S = this.S;
    if (S.mirror > 0.004) {
      this.parts.draw({ ...S.partU, uMirror: 1, uBright: S.L.bright * S.mirror, uAperture: S.L.aperture + 7 });
      this.lines.draw({ ...S.lineU, uMirror: 1, uBright: S.mirror * 0.8 });
    }
    this.parts.draw({ ...S.partU, uMirror: 0, uBright: S.L.bright });
    this.lines.draw({ ...S.lineU, uMirror: 0, uBright: 1 });
    this.sprites.draw(S.sprU);
    this.ui.draw(S.uiU);
  }

  render(f) {
    const P = this.post;
    if (f !== this.last + 1) {
      // standalone frame: rebuild the motion-trail history first
      P.clearTrail();
      for (let g = f - Math.min(this.preroll, f); g < f; g++) { this.build(g / FPS, true); P.drawLayer(() => this.drawContent()); P.trailPass(this.S.trail); }
    }
    this.build(f / FPS, false);
    P.background(this.S.bgU);
    P.drawLayer(() => this.drawContent());
    P.trailPass(this.S.trail);
    P.finish(this.S, this.ovTex, f);
    this.last = f;
  }
}
