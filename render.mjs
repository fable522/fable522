#!/usr/bin/env node
// Frame server + headless Chrome driver. The page renders frames deterministically and
// POSTs raw RGBA to /frame; frames are piped straight into ffmpeg.
//   node render.mjs --out=out/master.mp4                       full film
//   node render.mjs --times=1,6.1,20 --sheet=3x1 --out=x.jpg   contact sheet
//   node render.mjs --times=57.2 --stills --out=out/s_%03d.jpg full-res stills
//   node render.mjs --from=0 --budget=500 --out=out/seg_0.mp4  stop after 500s and report the next frame
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const arg = Object.fromEntries(process.argv.slice(2).map((a) => {
  const m = a.match(/^--([^=]+)(?:=(.*))?$/);
  return m ? [m[1], m[2] ?? '1'] : [a, '1'];
}));
const W = 1920, H = 1080, FPS = 30;
const root = path.join(here, 'film');
const out = arg.out || 'out/test.jpg';
fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });

const query = new URLSearchParams();
for (const k of ['times', 'from', 'to', 'debug', 'budget']) if (arg[k] !== undefined) query.set(k, arg[k]);

const input = ['-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba',
  '-s', `${W}x${H}`, '-framerate', String(FPS), '-i', '-'];
let outArgs;
if (arg.sheet) {
  const [c, r] = arg.sheet.split('x');
  outArgs = ['-vf', `scale=${arg.tw || 640}:-2,tile=${c}x${r}`, '-frames:v', '1', '-q:v', '3', out];
} else if (arg.stills) {
  outArgs = ['-q:v', '2', '-start_number', '0', out];
} else {
  outArgs = ['-vf', 'scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p',
    '-c:v', 'libx264', '-preset', arg.preset || 'faster', '-crf', arg.crf || '14',
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
    '-movflags', '+faststart', out];
}

const mime = { '.html': 'text/html', '.js': 'text/javascript', '.woff2': 'font/woff2', '.json': 'application/json' };
let frames = 0, chrome = null, finishing = false, lastActivity = Date.now();
const t0 = Date.now();
const ff = spawn('ffmpeg', [...input, ...outArgs], { stdio: ['pipe', 'inherit', 'inherit'] });
ff.stdin.on('error', (e) => console.error('ffmpeg stdin error', e.message));

function finish(code) {
  if (finishing) return;
  finishing = true;
  ff.stdin.end();
  const bye = () => {
    try { chrome && chrome.kill('SIGKILL'); } catch {}
    console.log(`done: ${frames} frames in ${((Date.now() - t0) / 1000).toFixed(1)}s -> ${out}`);
    process.exit(code);
  };
  ff.on('close', bye);
  setTimeout(bye, 60000);
}

const srv = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  lastActivity = Date.now();
  if (req.method === 'POST') {
    if (u.pathname === '/frame') {
      req.pipe(ff.stdin, { end: false });
      req.on('end', () => {
        frames++;
        if (frames % 60 === 0) {
          const el = (Date.now() - t0) / 1000;
          console.log(`frame ${frames} (f=${u.searchParams.get('f')})  ${(frames / el).toFixed(2)} fps  elapsed ${el.toFixed(0)}s`);
        }
        res.end('ok');
      });
      return;
    }
    const ch = [];
    req.on('data', (d) => ch.push(d));
    req.on('end', () => {
      res.end('ok');
      const body = Buffer.concat(ch).toString();
      if (u.pathname === '/log') console.log('[page]', body);
      if (u.pathname === '/done') finish(body === '1' ? 1 : 0);
    });
    return;
  }
  const p = path.join(root, u.pathname === '/' ? 'index.html' : decodeURIComponent(u.pathname));
  if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.statusCode = 404; res.end(); return; }
  res.setHeader('content-type', mime[path.extname(p)] || 'application/octet-stream');
  res.setHeader('cache-control', 'no-store');
  fs.createReadStream(p).pipe(res);
});

srv.listen(0, '127.0.0.1', () => {
  const url = `http://127.0.0.1:${srv.address().port}/?${query}`;
  const prof = fs.mkdtempSync('/tmp/fable-chrome-');
  chrome = spawn('google-chrome', ['--headless=new', '--no-sandbox', '--disable-dev-shm-usage',
    '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
    '--disable-backgrounding-occluded-windows', `--window-size=${W},${H}`, `--user-data-dir=${prof}`,
    '--no-first-run', '--mute-audio', '--js-flags=--max-old-space-size=4096', url], { stdio: 'ignore' });
  chrome.on('exit', () => { if (!finishing) { console.error('chrome exited early'); finish(1); } });
});

// watchdog: the page must keep talking to us
setInterval(() => {
  if (Date.now() - lastActivity > 240000) { console.error('watchdog: no activity for 240s'); finish(1); }
}, 5000);
