// node i18n/figures/render.mjs <debug|erase|final> [--install] [slide...] : renders English figures in headless Chrome.
// Serves this folder and the site, writes work/out/<slide>.<mode>.png; --install copies final figures to assets/en/.
import http from 'node:http'; import zlib from 'node:zlib'; import { fileURLToPath } from 'node:url';
function crc32(buf) { let c, crc = 0xffffffff; for (let n = 0; n < buf.length; n++) { c = (crc ^ buf[n]) & 0xff; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crc = (crc >>> 8) ^ c; } return (crc ^ 0xffffffff) >>> 0; }
function chunk(type, data) { const len = Buffer.alloc(4); len.writeUInt32BE(data.length); const td = Buffer.concat([Buffer.from(type, 'latin1'), data]); const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td)); return Buffer.concat([len, td, crc]); }
function encodePNG(rgb, W, H) { // RGB, per-row adaptive filter (min sum of abs), zlib level 9
  const bpp = 3, stride = W * bpp, out = Buffer.alloc(H * (stride + 1)), cand = [0, 1, 2, 3, 4].map(() => Buffer.alloc(stride));
  for (let y = 0; y < H; y++) {
    const row = rgb.subarray(y * stride, (y + 1) * stride), prev = y ? rgb.subarray((y - 1) * stride, y * stride) : null;
    let best = 0, bestSum = Infinity;
    for (let f = 0; f < 5; f++) {
      const c = cand[f]; let sum = 0;
      for (let i = 0; i < stride; i++) {
        const a = i >= bpp ? row[i - bpp] : 0, b = prev ? prev[i] : 0, cc = prev && i >= bpp ? prev[i - bpp] : 0;
        let pred = 0;
        if (f === 1) pred = a; else if (f === 2) pred = b; else if (f === 3) pred = (a + b) >> 1;
        else if (f === 4) { const p = a + b - cc, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - cc); pred = pa <= pb && pa <= pc ? a : pb <= pc ? b : cc; }
        const v = (row[i] - pred) & 0xff; c[i] = v; sum += v < 128 ? v : 256 - v;
      }
      if (sum < bestSum) { bestSum = sum; best = f; }
    }
    out[y * (stride + 1)] = best; cand[best].copy(out, y * (stride + 1) + 1);
  }
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(W, 0); ihdr.writeUInt32BE(H, 4); ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  const idat = zlib.deflateSync(out, { level: 9, memLevel: 9, strategy: zlib.constants.Z_FILTERED });
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr), chunk('IDAT', idat), chunk('IEND', Buffer.alloc(0))]);
} import fs from 'node:fs'; import path from 'node:path'; import { spawn } from 'node:child_process';
const FIG = path.dirname(fileURLToPath(import.meta.url)), SITE = path.resolve(FIG, '../..'), WORK = path.join(FIG, 'work');
const FIGS = JSON.parse(fs.readFileSync(path.join(FIG, 'figs.json'), 'utf8'));
const CH = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', PORT = 8793, CDP = 9336;
const [mode, ...rest] = process.argv.slice(2);
const probeArg = rest.find(a => a.startsWith('probe=')), install = rest.includes('--install');
let slides = rest.filter(a => a !== probeArg && a !== '--install'); if (!slides.length) slides = Object.keys(FIGS);
fs.mkdirSync(path.join(WORK, 'out'), { recursive: true });
const roots = { '/fig/': FIG, '/site/': SITE };
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.ttf': 'font/ttf', '.woff2': 'font/woff2' };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  for (const [pre, dir] of Object.entries(roots)) if (u.startsWith(pre)) {
    const f = path.resolve(dir, u.slice(pre.length));
    if (f.startsWith(dir + '/') && fs.existsSync(f) && fs.statSync(f).isFile()) {
      res.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream', 'cache-control': 'no-store' });
      fs.createReadStream(f).pipe(res); return;
    }
  }
  res.writeHead(404); res.end();
}).listen(PORT, '127.0.0.1');
const prof = fs.mkdtempSync(path.join(WORK, 'prof-'));
const chrome = spawn(CH, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run', '--no-default-browser-check', '--force-color-profile=srgb',
  `--remote-debugging-port=${CDP}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws;
try {
  let wsUrl; for (let i = 0; i < 60 && !wsUrl; i++) { try { wsUrl = (await (await fetch(`http://127.0.0.1:${CDP}/json/list`)).json()).find(t => t.type === 'page')?.webSocketDebuggerUrl; } catch {} if (!wsUrl) await sleep(200); }
  ws = new WebSocket(wsUrl); await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let id = 0; const pending = new Map();
  ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
  const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  const evalJS = async e => (await send('Runtime.evaluate', { expression: e, returnByValue: true, awaitPromise: true })).result?.result?.value;
  await send('Page.enable'); await send('Runtime.enable');
  for (const slide of slides) {
    await send('Page.navigate', { url: `http://127.0.0.1:${PORT}/fig/page.html?fig=${slide}&mode=${mode}&r=${Date.now()}` + (probeArg ? '&probe=' + encodeURIComponent(probeArg.slice(6)) : '') });
    let done = false; for (let i = 0; i < 300 && !done; i++) { await sleep(100); done = await evalJS('window.__done===true'); }
    const err = await evalJS('window.__error||null'); if (err) { console.log(slide, 'ERROR', err); continue; }
    const png = await evalJS('window.__png'); const rep = await evalJS('window.__report');
    const out = path.join(WORK, 'out', `${slide}.${mode}.png`);
    if (mode === 'final') {
      const rgb = Buffer.from(await evalJS('window.__rgb'), 'base64'), [W, H] = await evalJS('window.__wh');
      fs.writeFileSync(out, encodePNG(rgb, W, H));
    } else fs.writeFileSync(out, Buffer.from(png.split(',')[1], 'base64'));
    fs.writeFileSync(path.join(WORK, 'out', `${slide}.${mode}.report.json`), JSON.stringify(rep, null, 1));
    if (install && mode === 'final') {
      const name = FIGS[slide].png, dest = path.join(SITE, 'assets', 'en', name + '.png');
      fs.mkdirSync(path.dirname(dest), { recursive: true }); fs.copyFileSync(out, dest);
      for (const alias of FIGS[slide].aliases || []) fs.copyFileSync(out, path.join(SITE, 'assets', 'en', alias + '.png'));
      console.log('  installed', path.relative(SITE, dest));
    }
    const flagged = rep.filter(r => r.problem || (r.scale && r.scale < 0.95));
    console.log(slide, mode, '->', path.basename(out), flagged.length ? 'flags: ' + JSON.stringify(flagged.map(r => [r.i, r.problem || r.scale])) : '');
    for (const r of rep.filter(r => r.probe)) console.log('  probe', JSON.stringify(r.probe), '-> bbox', JSON.stringify(r.bbox), 'bg', r.bg);
  }
} catch (e) { console.error('ERR', e.message); }
finally { try { ws?.close(); } catch {} chrome.kill(); server.close(); await sleep(300); fs.rmSync(prof, { recursive: true, force: true }); }
