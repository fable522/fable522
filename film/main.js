import { Film, W, H, FPS, FRAMES } from './film.js';
import { FIGS, densify } from './figures.js';

const params = new URLSearchParams(location.search);
const post = window.__post;
const log = (...a) => post('/log', a.map((x) => (typeof x === 'string' ? x : JSON.stringify(x))).join(' '));

const FONTS = ['400 40px "Cinzel"', '500 40px "Cinzel"', '600 40px "Cinzel"',
  '500 40px "Cormorant Garamond"', 'italic 500 40px "Cormorant Garamond"', 'italic 600 40px "Cormorant Garamond"',
  '300 40px "JetBrains Mono"', '500 40px "JetBrains Mono"'];

async function debugFigures() {
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const x = c.getContext('2d');
  x.fillStyle = '#05060c'; x.fillRect(0, 0, W, H);
  FIGS.forEach((f, i) => {
    const cx = W * (i + 0.5) / 3, cy = H / 2, sc = 185;
    x.strokeStyle = '#e8c27a'; x.lineWidth = 2;
    for (const p of f.paths) {
      const d = densify(p);
      x.globalAlpha = p.w >= 1 ? 1 : 0.55;
      x.beginPath();
      d.forEach((q, j) => { const X = cx + q[0] * sc, Y = cy - q[1] * sc; j ? x.lineTo(X, Y) : x.moveTo(X, Y); });
      x.stroke();
    }
    x.globalAlpha = 1; x.fillStyle = '#fff';
    for (const s of f.stars) { x.beginPath(); x.arc(cx + s[0] * sc, cy - s[1] * sc, 2.5 + 3 * s[2], 0, 7); x.fill(); }
    x.font = '500 26px Cinzel'; x.fillStyle = '#e8c27a'; x.fillText(f.name, cx - 280, cy + 330);
  });
  await post('/frame?f=0', x.getImageData(0, 0, W, H).data);
}

(async () => {
  let code = '0';
  try {
    await Promise.all(FONTS.map((f) => document.fonts.load(f)));
    await document.fonts.ready;
    if (params.get('debug') === 'figs') { await debugFigures(); await post('/done', '0'); return; }

    const canvas = document.getElementById('gl');
    const film = new Film(canvas);
    const gl = film.gl;
    let frames = [];
    if (params.get('times')) frames = params.get('times').split(',').map((s) => Math.round(parseFloat(s) * FPS));
    else {
      const a = +(params.get('from') || 0), b = +(params.get('to') || FRAMES);
      for (let f = a; f < b; f++) frames.push(f);
    }
    // ranges get a longer trail pre-roll so segments rendered separately join seamlessly
    if (!params.get('times')) film.preroll = 30;
    const budgetMs = +(params.get('budget') || 0) * 1000;
    const buf = new Uint8Array(W * H * 4);
    const t0 = performance.now();
    let done = 0, next = -1;
    for (const f of frames) {
      if (budgetMs && performance.now() - t0 > budgetMs) { next = f; break; }
      film.render(f);
      gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, buf);
      await post('/frame?f=' + f, buf);
      done++;
    }
    const err = gl.getError();
    await log('rendered', done, 'frames, avg ms/frame', ((performance.now() - t0) / Math.max(1, done)).toFixed(0),
      'build ms', film.avgBuild().toFixed(1), 'glError', err, next >= 0 ? 'BUDGET_REACHED next=' + next : 'RANGE_COMPLETE');
  } catch (e) {
    code = '1';
    await log('FATAL', String((e && e.stack) || e));
  }
  await post('/done', code);
})();
