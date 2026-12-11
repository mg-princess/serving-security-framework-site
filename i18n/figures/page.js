// Replace the Korean labels of one figure PNG with English text drawn in the same fonts.
// mode=debug: outline boxes only; mode=erase: remove Korean only; mode=final: erase and draw English.
(async () => {
  const q = new URLSearchParams(location.search), fig = q.get('fig'), mode = q.get('mode') || 'final';
  const spec = await (await fetch('/fig/work/spec/' + fig + '.json?' + Date.now())).json();
  const { W, H, k } = spec;
  const cv = document.getElementById('cv'); cv.width = W; cv.height = H;
  const ctx = cv.getContext('2d', { willReadFrequently: true });
  const img = new Image(); img.src = '/site/assets/' + spec.png + '.png?' + Date.now(); await img.decode();
  ctx.drawImage(img, 0, 0);
  const orig = ctx.getImageData(0, 0, W, H).data;
  const sample = (sx, sy) => { const q = (sy * W + sx) * 4; return `rgb(${orig[q]},${orig[q + 1]},${orig[q + 2]})`; };
  const FONT = { '페이퍼로지 7 Bold': ['Paperlogy7', 400], '프리젠테이션 5 Medium': ['Free5', 400],
    '프리젠테이션 6 SemiBold': ['Free6', 400], '프리젠테이션 7 Bold': ['Free7', 400],
    '프리젠테이션 8 ExtraBold': ['Free8', 400], 'Apple SD Gothic Neo': ['PretendardV', null] };
  for (const f of ['Paperlogy7', 'Free5', 'Free6', 'Free7', 'Free8']) await document.fonts.load(`20px ${f}`);
  for (const w of [400, 500, 600, 700]) await document.fonts.load(`${w} 20px PretendardV`);
  const hex = c => [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)];
  const report = [];
  const figo = spec.fig || {};

  // Figure-level pixel moves (e.g. shift an icon to make room), done before anything else.
  for (const m of figo.moves || []) {
    const [x, y, w, h] = m.from, part = ctx.getImageData(x, y, w, h);
    ctx.fillStyle = m.fill[0] === '@' ? sample(...m.fill.slice(1).split(',').map(Number)) : m.fill;
    ctx.fillRect(x, y, w, h);
    const [tx, ty] = m.to || [x + m.dx, y + (m.dy || 0)];
    ctx.putImageData(part, tx, ty);
  }

  function modeColor(d) {
    const cnt = new Map();
    for (let p = 0; p < d.length; p += 4) {
      const key = (d[p] >> 3) << 10 | (d[p + 1] >> 3) << 5 | (d[p + 2] >> 3);
      cnt.set(key, (cnt.get(key) || 0) + 1);
    }
    let best = 0, bk = 0; for (const [kk, v] of cnt) if (v > best) { best = v; bk = kk; }
    let s = [0, 0, 0], n = 0;
    for (let p = 0; p < d.length; p += 4) {
      const key = (d[p] >> 3) << 10 | (d[p + 1] >> 3) << 5 | (d[p + 2] >> 3);
      if (key === bk) { s[0] += d[p]; s[1] += d[p + 1]; s[2] += d[p + 2]; n++; }
    }
    return s.map(v => Math.round(v / n));
  }

  for (const sh of spec.shapes) {
    const o = sh.o || {};
    const [bx, by, bw, bh] = sh.box;
    const x = (bx - spec.ox) / k, y = (by - spec.oy) / k, w = bw / k, h = bh / k;
    const runs = sh.paras.flatMap(p => p.runs.filter(r => 't' in r));
    const fontScale = sh.body.fontScale ? +sh.body.fontScale / 100000 : 1;
    const szPx = r => (+(r.sz || sh.paras[0].endsz || 1800)) / 100 * 12700 / k * fontScale;
    const maxPx = Math.max(...runs.map(szPx));
    const algn = (sh.paras[0].algn || 'l');
    const wrapNone = sh.body.wrap === 'none';
    if (mode === 'debug') {
      ctx.lineWidth = 1; ctx.strokeStyle = 'rgba(255,0,0,.8)'; ctx.strokeRect(x + .5, y + .5, w, h);
      ctx.fillStyle = 'rgba(255,0,0,.9)'; ctx.font = '12px sans-serif'; ctx.fillText(String(sh.i), x + 2, y + 12);
    }
    // ---- find and erase the Korean glyphs: text-coloured connected components of glyph size near the box
    const ex = o.ex ?? 16, ey = o.ey ?? 10;
    const rx = Math.max(0, Math.floor(x - ex)), ry = Math.max(0, Math.floor(y - ey));
    const rx2 = Math.min(W, Math.ceil(x + w + ex)), ry2 = Math.min(H, Math.ceil(y + h + ey));
    const rw = rx2 - rx, rh = ry2 - ry;
    const id = ctx.getImageData(rx, ry, rw, rh), d = id.data;
    const core = ctx.getImageData(Math.max(0, Math.floor(x - 2)), Math.max(0, Math.floor(y - 2)), Math.ceil(w + 4), Math.ceil(h + 4)).data;
    const bg = o.bg ? hex(o.bg) : modeColor(core);
    const fgs = (o.fg ? [o.fg] : [...new Set(runs.map(r => r.color).filter(c => c && c[0] === '#'))]).map(hex);
    const tmin = o.tmin ?? 0.1;
    const textish = (p, loose) => {
      for (const fg of fgs) {
        const dv = [fg[0] - bg[0], fg[1] - bg[1], fg[2] - bg[2]], dd = dv[0] ** 2 + dv[1] ** 2 + dv[2] ** 2;
        if (dd < 400) continue;
        const v = [d[p] - bg[0], d[p + 1] - bg[1], d[p + 2] - bg[2]];
        const t = (v[0] * dv[0] + v[1] * dv[1] + v[2] * dv[2]) / dd;
        if (t < (loose ? 0.03 : tmin) || t > 1.25) continue;
        const r2 = (v[0] - t * dv[0]) ** 2 + (v[1] - t * dv[1]) ** 2 + (v[2] - t * dv[2]) ** 2;
        const lim = (loose ? 0.25 : 0.18) * Math.sqrt(dd) + 10;
        if (r2 <= lim * lim) return true;
      }
      return false;
    };
    const mask = new Uint8Array(rw * rh);
    const clip = o.clip;
    for (let j = 0; j < rh; j++) for (let i = 0; i < rw; i++) {
      if (clip && !clip.some(c => rx + i >= c[0] && ry + j >= c[1] && rx + i < c[0] + c[2] && ry + j < c[1] + c[3])) continue;
      if (textish((j * rw + i) * 4, false)) mask[j * rw + i] = 1;
    }
    const lab = new Int32Array(rw * rh), keep = new Uint8Array(rw * rh);
    const m = (o.near ?? 0.3) * maxPx;
    const kx0 = x - rx - m, kx1 = x + w - rx + m, ky0 = y - ry - m, ky1 = y + h - ry + m;
    let span = null, nComp = 0;
    for (let s0 = 0; s0 < mask.length; s0++) {
      if (!mask[s0] || lab[s0]) continue;
      nComp++; const stack = [s0], pix = []; lab[s0] = nComp;
      let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1;
      while (stack.length) {
        const q2 = stack.pop(); pix.push(q2);
        const qi = q2 % rw, qj = (q2 - qi) / rw;
        if (qi < x0) x0 = qi; if (qi > x1) x1 = qi; if (qj < y0) y0 = qj; if (qj > y1) y1 = qj;
        for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
          const ii = qi + di, jj = qj + dj; if (ii < 0 || jj < 0 || ii >= rw || jj >= rh) continue;
          const nq = jj * rw + ii; if (mask[nq] && !lab[nq]) { lab[nq] = nComp; stack.push(nq); }
        }
      }
      const cw = x1 - x0 + 1, chh = y1 - y0 + 1;
      const border = x0 === 0 || y0 === 0 || x1 === rw - 1 || y1 === rh - 1;
      const near = x1 >= kx0 && x0 <= kx1 && y1 >= ky0 && y0 <= ky1;
      const prot = (o.keep || []).some(([kx, ky, kw, kh]) => rx + x1 >= kx && rx + x0 <= kx + kw && ry + y1 >= ky && ry + y0 <= ky + kh);
      if (!border && near && !prot && chh <= (o.maxCompH ?? 1.6) * maxPx && cw <= (o.maxCompW ?? 3.2) * maxPx) {
        for (const q3 of pix) keep[q3] = 1;
        if (!span) span = { c0: x0, c1: x1, r0: y0, r1: y1 };
        else { span.c0 = Math.min(span.c0, x0); span.c1 = Math.max(span.c1, x1); span.r0 = Math.min(span.r0, y0); span.r1 = Math.max(span.r1, y1); }
      }
    }
    if (span) Object.assign(span, { x: rx + span.c0, y: ry + span.r0, w: span.c1 - span.c0 + 1, h: span.r1 - span.r0 + 1 });
    if (!span) { report.push({ i: sh.i, ko: sh.ko, problem: 'no Korean glyphs found' }); }
    if (mode === 'debug') { ctx.strokeStyle = 'rgba(0,90,255,.5)'; ctx.strokeRect(rx + .5, ry + .5, rw, rh); }
    if (span && mode !== 'debug') {
      // grow by two pixels into anti-aliasing and the light halo some renderers leave around glyphs
      const R2 = o.grow ?? 2, grown = keep.slice();
      const near2 = (j, i) => {
        for (let dj = -R2; dj <= R2; dj++) for (let di = -R2; di <= R2; di++) {
          const jj = j + dj, ii = i + di;
          if (jj >= 0 && jj < rh && ii >= 0 && ii < rw && keep[jj * rw + ii]) return true;
        }
        return false;
      };
      for (let j = Math.max(0, span.r0 - R2); j <= Math.min(rh - 1, span.r1 + R2); j++)
        for (let i = Math.max(0, span.c0 - R2); i <= Math.min(rw - 1, span.c1 + R2); i++) {
          const q4 = j * rw + i; if (keep[q4] || !near2(j, i)) continue;
          const p4 = q4 * 4, dist = Math.hypot(d[p4] - bg[0], d[p4 + 1] - bg[1], d[p4 + 2] - bg[2]);
          if (dist < (o.halo ?? 34) || textish(p4, true)) grown[q4] = 1;
        }
      for (let p = 0; p < grown.length; p++) if (grown[p]) { d[p * 4] = bg[0]; d[p * 4 + 1] = bg[1]; d[p * 4 + 2] = bg[2]; d[p * 4 + 3] = 255; }
      ctx.putImageData(id, rx, ry);
      // speckle pass: tiny leftovers (halo dots inside glyph counters) next to the erased text
      const P = 4, sx = Math.max(0, span.x - P), sy = Math.max(0, span.y - P);
      const sw = Math.min(W, span.x + span.w + P) - sx, shh = Math.min(H, span.y + span.h + P) - sy;
      const sp = ctx.getImageData(sx, sy, sw, shh), sd = sp.data, seen = new Uint8Array(sw * shh);
      const off = q5 => Math.hypot(sd[q5 * 4] - bg[0], sd[q5 * 4 + 1] - bg[1], sd[q5 * 4 + 2] - bg[2]) > 10;
      for (let s5 = 0; s5 < sw * shh; s5++) {
        if (seen[s5] || !off(s5)) continue;
        const st = [s5], pix = []; seen[s5] = 1; let edge = false;
        while (st.length && pix.length <= 12) {
          const q6 = st.pop(); pix.push(q6);
          const qi = q6 % sw, qj = (q6 - qi) / sw;
          if (qi === 0 || qj === 0 || qi === sw - 1 || qj === shh - 1) edge = true;
          for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
            const ii = qi + di, jj = qj + dj; if (ii < 0 || jj < 0 || ii >= sw || jj >= shh) continue;
            const nq = jj * sw + ii; if (!seen[nq] && off(nq)) { seen[nq] = 1; st.push(nq); }
          }
        }
        if (!edge && pix.length <= (o.speck ?? 6) && !st.length) for (const q7 of pix) { sd[q7 * 4] = bg[0]; sd[q7 * 4 + 1] = bg[1]; sd[q7 * 4 + 2] = bg[2]; }
      }
      ctx.putImageData(sp, sx, sy);
    }
    for (const r of o.fill || []) {
      const c = r[4] || `rgb(${bg})`;
      ctx.fillStyle = c[0] === '@' ? sample(...c.slice(1).split(',').map(Number)) : c;
      ctx.fillRect(r[0], r[1], r[2], r[3]);
    }
    if (mode === 'debug' && span) { ctx.strokeStyle = 'rgba(0,160,0,.9)'; ctx.strokeRect(span.x + .5, span.y + .5, span.w, span.h); }
    sh._span = span; sh._geo = { x, y, w, h, runs, szPx, algn };
    if (mode !== 'final') report.push({ i: sh.i, ko: sh.ko, span, bg: bg.join(',') });
  }
  if (mode === 'final') for (const sh of spec.shapes) {
    const o = sh.o || {}, span = sh._span;
    const { x, y, w, h, runs, szPx, algn } = sh._geo;

    // ---- draw the English text
    const style = idx => {
      const r = runs[Math.min(idx, runs.length - 1)];
      const [fam, wt] = FONT[r.font] || ['Free5', 400];
      const weight = o.weight ?? (wt ?? (r.b === '1' ? 700 : 500));
      return { fam, weight, px: szPx(r), color: o.color || r.color || '#000' };
    };
    // lines: [[{t, st}]]
    const lines = [[]];
    for (const seg of sh.en) {
      const parts = seg.t.split('\n');
      parts.forEach((t, n) => { if (n) lines.push([]); if (t) lines[lines.length - 1].push({ t, st: style(seg.s) }); });
    }
    let scale = o.scale ?? 1;
    const fontOf = (st, s) => `${st.weight} ${st.px * s}px ${st.fam}`;
    const lineWidth = (ln, s) => ln.reduce((a, g) => { ctx.font = fontOf(g.st, s); return a + ctx.measureText(g.t).width; }, 0);
    const maxW = o.maxW ?? Infinity;
    let widest = Math.max(...lines.map(l => lineWidth(l, scale)));
    if (widest > maxW) { scale *= Math.max(o.minScale ?? 0.6, maxW / widest); widest = Math.max(...lines.map(l => lineWidth(l, scale))); }
    const st0 = lines[0][0].st, px = st0.px * scale;
    ctx.font = fontOf(st0, scale);
    const cap = ctx.measureText('H').actualBoundingBoxAscent;
    const lh = (o.lh ?? 1.22) * px;
    const n = lines.length;
    const ref = (span && o.place !== 'box') ? span : { x, y, w, h };
    const al = o.align || (o.at ? 'ctr' : algn);
    // centre of the text block (cap top of the first line to the baseline of the last)
    let cx = o.at ? o.at[0] : (al === 'ctr' ? ref.x + ref.w / 2 : al === 'r' ? ref.x + ref.w - widest / 2 : ref.x + widest / 2);
    let cy = o.at ? o.at[1] : ref.y + ref.h / 2;
    if (o.left != null) cx = o.left + widest / 2;
    if (o.right != null) cx = o.right - widest / 2;
    if (o.cy != null) cy = o.cy;
    cx += o.dx || 0; cy += o.dy || 0;
    ctx.save(); ctx.translate(cx, cy); if (o.rot) ctx.rotate(o.rot * Math.PI / 180);
    const top = -(cap + (n - 1) * lh) / 2 + cap;
    for (let li = 0; li < n; li++) {
      const ln = lines[li], lw = lineWidth(ln, scale);
      let lx = al === 'ctr' ? -lw / 2 : al === 'r' ? widest / 2 - lw : -widest / 2;
      for (const g of ln) {
        ctx.font = fontOf(g.st, scale); ctx.fillStyle = g.st.color; ctx.textBaseline = 'alphabetic';
        ctx.fillText(g.t, lx, top + li * lh);
        lx += ctx.measureText(g.t).width;
      }
    }
    ctx.restore();
    report.push({ i: sh.i, ko: sh.ko, en: sh.en.map(s => s.t).join(''), scale: +scale.toFixed(2), enW: Math.round(widest),
      koW: span ? span.w : null, boxW: Math.round(w), x: Math.round(ref.x), y: Math.round(ref.y) });
  }
  if (mode === 'final') for (const ov of figo.overlays || []) {
    const col = c => c[0] === '@' ? (() => { const [sx, sy] = c.slice(1).split(',').map(Number), q0 = (sy * W + sx) * 4; return [orig[q0], orig[q0 + 1], orig[q0 + 2]]; })() : hex(c);
    const base = col(ov.base), top = col(ov.color), dv = [top[0] - base[0], top[1] - base[1], top[2] - base[2]];
    const dd = dv[0] ** 2 + dv[1] ** 2 + dv[2] ** 2;
    const [ox0, oy0, ow, oh] = ov.rect, img2 = ctx.getImageData(ox0, oy0, ow, oh), d2 = img2.data;
    for (let j = 0; j < oh; j++) for (let i = 0; i < ow; i++) {
      const qo = ((oy0 + j) * W + ox0 + i) * 4, p2 = (j * ow + i) * 4;
      const v = [orig[qo] - base[0], orig[qo + 1] - base[1], orig[qo + 2] - base[2]];
      let a = (v[0] * dv[0] + v[1] * dv[1] + v[2] * dv[2]) / dd;
      const r2 = (v[0] - a * dv[0]) ** 2 + (v[1] - a * dv[1]) ** 2 + (v[2] - a * dv[2]) ** 2;
      if (a <= 0.02 || r2 > 900) continue;
      a = Math.min(1, a);
      for (let c = 0; c < 3; c++) d2[p2 + c] = Math.round(d2[p2 + c] * (1 - a) + top[c] * a);
    }
    ctx.putImageData(img2, ox0, oy0);
  }
  const probe = q.get('probe');
  if (probe) for (const [px0, py0, pw, ph] of JSON.parse(probe)) {
    const dd = ctx.getImageData(px0, py0, pw, ph).data, bgc = modeColor(dd);
    let bx0 = 1e9, by0 = 1e9, bx1 = -1, by1 = -1;
    for (let j = 0; j < ph; j++) for (let i = 0; i < pw; i++) {
      const p = (j * pw + i) * 4;
      if (Math.hypot(dd[p] - bgc[0], dd[p + 1] - bgc[1], dd[p + 2] - bgc[2]) > 30) {
        bx0 = Math.min(bx0, i); bx1 = Math.max(bx1, i); by0 = Math.min(by0, j); by1 = Math.max(by1, j);
      }
    }
    report.push({ probe: [px0, py0, pw, ph], bg: bgc.join(','), bbox: bx1 < 0 ? null : [px0 + bx0, py0 + by0, bx1 - bx0 + 1, by1 - by0 + 1] });
  }
  window.__report = report;
  window.__png = cv.toDataURL('image/png');
  { // raw RGB for a better PNG encoder on the Node side
    const all = ctx.getImageData(0, 0, W, H).data, rgb = new Uint8Array(W * H * 3);
    for (let i = 0, j = 0; i < all.length; i += 4, j += 3) { rgb[j] = all[i]; rgb[j + 1] = all[i + 1]; rgb[j + 2] = all[i + 2]; }
    let bin = ''; for (let i = 0; i < rgb.length; i += 0x8000) bin += String.fromCharCode.apply(null, rgb.subarray(i, i + 0x8000));
    window.__rgb = btoa(bin); window.__wh = [W, H];
  }
  window.__done = true;
})().catch(e => { window.__error = String(e && e.stack || e); window.__done = true; });
