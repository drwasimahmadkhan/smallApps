(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'qr-code-reader', name: 'QR Code Reader', tagline: 'Read QR codes from images safely',
    features: ['Reads a QR code from a photo or screenshot, entirely in this browser: the picture is never uploaded',
      'Standard QR codes (ISO/IEC 18004), versions 1 to 40, with Reed-Solomon error correction that repairs smudged or damaged codes',
      'Numeric, alphanumeric, byte (UTF-8) and kanji text; dark-on-light and light-on-dark codes; tilted and mirrored codes',
      'Never opens a link: shows it as plain text, with warnings for unencrypted links, shortened links, look-alike addresses and hidden characters',
      'Explains Wi-Fi, phone, SMS, email and payment (EMVCo, as used by Raast) codes; checks the payment code\'s checksum']
  };

  // ---- GF(256) arithmetic with the QR polynomial x^8 + x^4 + x^3 + x^2 + 1 ----
  const EXP = new Uint8Array(512), LOG = new Uint8Array(256);
  for (let i = 0, x = 1; i < 255; i++) { EXP[i] = x; LOG[x] = i; x <<= 1; if (x & 0x100) x ^= 0x11D; }
  for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
  const mul = (a, b) => (a && b ? EXP[LOG[a] + LOG[b]] : 0);
  const div = (a, b) => (a ? EXP[(LOG[a] + 255 - LOG[b]) % 255] : 0);
  /** p(x) with coefficients lowest degree first. */
  function polyEval(p, x) { let y = 0; for (let i = p.length - 1; i >= 0; i--) y = mul(y, x) ^ p[i]; return y; }

  /**
   * Corrects a Reed-Solomon block in place (codewords as sent: data first, then nsym error-correction words;
   * the generator's roots are α^0 … α^(nsym-1), as in QR). Returns the number of codewords fixed, or -1 when
   * there are more errors than the block can repair (up to nsym / 2).
   */
  function rsCorrect(cw, nsym) {
    const n = cw.length, S = new Array(nsym);
    let any = false;
    for (let j = 0; j < nsym; j++) { let s = 0; for (let i = 0; i < n; i++) s = mul(s, EXP[j]) ^ cw[i]; S[j] = s; if (s) any = true; }
    if (!any) return 0;
    // Berlekamp-Massey: the error locator C(x).
    let C = [1], B = [1], len = 0, m = 1, b = 1;
    for (let k = 0; k < nsym; k++) {
      let d = S[k];
      for (let i = 1; i <= len; i++) d ^= mul(C[i] || 0, S[k - i]);
      if (!d) { m++; continue; }
      const T = C.slice(), coef = div(d, b);
      while (C.length < B.length + m) C.push(0);
      for (let i = 0; i < B.length; i++) C[i + m] ^= mul(coef, B[i]);
      if (2 * len <= k) { len = k + 1 - len; B = T; b = d; m = 1; } else m++;
    }
    while (C.length > 1 && !C[C.length - 1]) C.pop();
    if (C.length - 1 !== len || 2 * len > nsym) return -1;
    // Chien search: an error at index i (power p = n - 1 - i) makes C(α^-p) zero.
    const where = [];
    for (let p = 0; p < n; p++) if (!polyEval(C, EXP[(255 - p) % 255])) where.push(p);
    if (where.length !== len) return -1;
    // Forney: magnitude = X · Ω(X⁻¹) / C'(X⁻¹), with Ω = S·C mod x^nsym.
    const om = new Array(nsym).fill(0);
    for (let i = 0; i < nsym; i++) for (let j = 0; j < C.length && i + j < nsym; j++) om[i + j] ^= mul(S[i], C[j]);
    const dC = C.map((c, i) => (i % 2 ? c : 0)).slice(1);
    for (const p of where) {
      const xi = EXP[(255 - p) % 255], den = polyEval(dC, xi);
      if (!den) return -1;
      cw[n - 1 - p] ^= mul(EXP[p], div(polyEval(om, xi), den));
    }
    for (let j = 0; j < nsym; j++) { let s = 0; for (let i = 0; i < n; i++) s = mul(s, EXP[j]) ^ cw[i]; if (s) return -1; }
    return len;
  }

  // ---- Tables from the QR standard (ISO/IEC 18004), versions 1 to 40 ----
  const ECC_PER_BLOCK = [
    [-1, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28, 28, 28, 30, 30, 26, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30],
    [-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28],
    [-1, 13, 22, 18, 26, 18, 24, 18, 22, 20, 24, 28, 26, 24, 20, 30, 24, 28, 28, 26, 30, 28, 30, 30, 30, 30, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30],
    [-1, 17, 28, 22, 16, 22, 28, 26, 26, 24, 28, 24, 28, 22, 24, 24, 30, 28, 28, 26, 28, 30, 24, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30]];
  const BLOCKS = [
    [-1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8, 8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19, 19, 20, 21, 22, 24, 25],
    [-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49],
    [-1, 1, 1, 2, 2, 4, 4, 6, 6, 8, 8, 8, 10, 12, 16, 12, 17, 16, 18, 21, 20, 23, 23, 25, 27, 29, 34, 34, 35, 38, 40, 43, 45, 48, 51, 53, 56, 59, 62, 65, 68],
    [-1, 1, 1, 2, 4, 4, 4, 5, 6, 8, 8, 11, 11, 16, 16, 18, 16, 19, 21, 25, 25, 25, 34, 30, 32, 35, 37, 40, 42, 45, 48, 51, 54, 57, 60, 63, 66, 70, 74, 77, 81]];
  // Level order in the tables is L, M, Q, H; the format bits number them M = 0, L = 1, H = 2, Q = 3.
  const LEVEL_OF_FORMAT = [{ name: 'M', ord: 1, pct: 15 }, { name: 'L', ord: 0, pct: 7 }, { name: 'H', ord: 3, pct: 30 }, { name: 'Q', ord: 2, pct: 25 }];

  function rawModules(ver) {
    let r = (16 * ver + 128) * ver + 64;
    if (ver >= 2) { const n = Math.floor(ver / 7) + 2; r -= (25 * n - 10) * n - 55; if (ver >= 7) r -= 36; }
    return r;
  }
  function alignPositions(ver) {
    if (ver === 1) return [];
    const n = Math.floor(ver / 7) + 2, size = ver * 4 + 17;
    const step = ver === 32 ? 26 : Math.ceil((ver * 4 + 4) / (n * 2 - 2)) * 2;
    const out = [6];
    for (let pos = size - 7; out.length < n; pos -= step) out.splice(1, 0, pos);
    return out;
  }
  const FORMATS = [];
  for (let d = 0; d < 32; d++) { let r = d; for (let i = 0; i < 10; i++) r = (r << 1) ^ ((r >>> 9) * 0x537); FORMATS.push(((d << 10) | r) ^ 0x5412); }
  const VERSIONS = [];
  for (let v = 7; v <= 40; v++) { let r = v; for (let i = 0; i < 12; i++) r = (r << 1) ^ ((r >>> 11) * 0x1F25); VERSIONS.push([v, (v << 12) | r]); }
  const popcount = x => { let c = 0; while (x) { c += x & 1; x >>>= 1; } return c; };
  const MASKS = [
    (x, y) => (x + y) % 2 === 0, (x, y) => y % 2 === 0, x => x % 3 === 0, (x, y) => (x + y) % 3 === 0,
    (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0, (x, y) => (x * y) % 2 + (x * y) % 3 === 0,
    (x, y) => ((x * y) % 2 + (x * y) % 3) % 2 === 0, (x, y) => ((x + y) % 2 + (x * y) % 3) % 2 === 0];

  /** Which modules are fixed patterns (finders, timing, alignment, format and version areas), not data. */
  function functionMap(ver) {
    const size = ver * 4 + 17, fn = [];
    for (let y = 0; y < size; y++) fn.push(new Uint8Array(size));
    const box = (x0, y0, w, h) => { for (let y = Math.max(0, y0); y < Math.min(size, y0 + h); y++) for (let x = Math.max(0, x0); x < Math.min(size, x0 + w); x++) fn[y][x] = 1; };
    box(0, 0, 9, 9); box(size - 8, 0, 8, 9); box(0, size - 8, 9, 8); // finders, separators and format areas
    box(6, 0, 1, size); box(0, 6, size, 1);                          // timing lines
    const al = alignPositions(ver), n = al.length;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      if ((i === 0 && j === 0) || (i === 0 && j === n - 1) || (i === n - 1 && j === 0)) continue;
      box(al[i] - 2, al[j] - 2, 5, 5);
    }
    if (ver >= 7) { box(size - 11, 0, 3, 6); box(0, size - 11, 6, 3); }
    return fn;
  }

  // ---- From a grid of modules to text ----
  /** Bits read from the sampled modules. bits[y][x] is 1 for a dark module. */
  function readFormat(bits) {
    const size = bits.length, at = (x, y) => bits[y][x];
    let a = 0, b = 0;
    for (let i = 0; i <= 5; i++) a |= at(8, i) << i;
    a |= at(8, 7) << 6; a |= at(8, 8) << 7; a |= at(7, 8) << 8;
    for (let i = 9; i < 15; i++) a |= at(14 - i, 8) << i;
    for (let i = 0; i < 8; i++) b |= at(size - 1 - i, 8) << i;
    for (let i = 8; i < 15; i++) b |= at(8, size - 15 + i) << i;
    let best = null;
    FORMATS.forEach((f, d) => { const e = Math.min(popcount(f ^ a), popcount(f ^ b)); if (!best || e < best.e) best = { e, d }; });
    if (best.e > 3) return null;
    return { level: LEVEL_OF_FORMAT[best.d >> 3], mask: best.d & 7 };
  }
  function readVersion(bits) {
    const size = bits.length;
    let a = 0, b = 0;
    for (let i = 0; i < 18; i++) { const p = size - 11 + i % 3, q = Math.floor(i / 3); a |= bits[q][p] << i; b |= bits[p][q] << i; }
    let best = null;
    for (const [v, code] of VERSIONS) { const e = Math.min(popcount(code ^ a), popcount(code ^ b)); if (!best || e < best.e) best = { e, v }; }
    return best.e <= 3 ? best.v : 0;
  }

  /** The data codewords of a sampled symbol after error correction, or throws. */
  function codewords(bits) {
    const size = bits.length, ver = (size - 17) / 4;
    if (!Number.isInteger(ver) || ver < 1 || ver > 40) throw new Error('size');
    if (ver >= 7) { const v = readVersion(bits); if (v && v !== ver) { const e = new Error('version'); e.version = v; throw e; } }
    const fmt = readFormat(bits);
    if (!fmt) throw new Error('format');
    const fn = functionMap(ver), mask = MASKS[fmt.mask];
    const raw = Math.floor(rawModules(ver) / 8), words = new Uint8Array(raw);
    let i = 0;
    for (let right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < size; vert++) for (let j = 0; j < 2; j++) {
        const x = right - j, y = ((right + 1) & 2) === 0 ? size - 1 - vert : vert;
        if (fn[y][x] || i >= raw * 8) continue;
        if (bits[y][x] ^ (mask(x, y) ? 1 : 0)) words[i >>> 3] |= 0x80 >>> (i & 7);
        i++;
      }
    }
    const nBlocks = BLOCKS[fmt.level.ord][ver], eccLen = ECC_PER_BLOCK[fmt.level.ord][ver];
    const nShort = nBlocks - raw % nBlocks, shortLen = Math.floor(raw / nBlocks);
    const blocks = [];
    for (let j = 0; j < nBlocks; j++) blocks.push([]);
    // Undo the interleaving: column by column across the blocks; short blocks have one data word fewer.
    let k = 0;
    for (let col = 0; col <= shortLen; col++) for (let j = 0; j < nBlocks; j++) {
      if (col === shortLen - eccLen && j < nShort) continue;
      blocks[j].push(words[k++]);
    }
    const data = [];
    let fixed = 0;
    for (let j = 0; j < nBlocks; j++) {
      const f = rsCorrect(blocks[j], eccLen);
      if (f < 0) throw new Error('ecc');
      fixed += f;
      for (let t = 0; t < blocks[j].length - eccLen; t++) data.push(blocks[j][t]);
    }
    return { version: ver, level: fmt.level, mask: fmt.mask, data, fixed };
  }

  const ALNUM = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:';
  function decodeBytes(bytes, eci) {
    const u8 = Uint8Array.from(bytes);
    const tryDecode = (label, fatal) => { try { return new TextDecoder(label, { fatal }).decode(u8); } catch (e) { return null; } };
    if (eci === 26 || eci === null) { const t = tryDecode('utf-8', true); if (t !== null) return t; }
    if (eci === 20) { const t = tryDecode('shift_jis', true); if (t !== null) return t; }
    return tryDecode('windows-1252', false) || String.fromCharCode.apply(null, Array.from(u8));
  }

  /** The text in the data codewords: numeric, alphanumeric, byte and kanji segments (with ECI and FNC1 headers). */
  function parseData(data, ver) {
    let pos = 0;
    const total = data.length * 8;
    const read = n => { if (pos + n > total) throw new Error('short'); let v = 0; for (let i = 0; i < n; i++, pos++) v = (v << 1) | ((data[pos >>> 3] >>> (7 - (pos & 7))) & 1); return v; };
    const g = ver <= 9 ? 0 : ver <= 26 ? 1 : 2;
    let text = '', eci = null;
    const modes = [];
    while (pos + 4 <= total) {
      const mode = read(4);
      if (mode === 0) break;
      if (mode === 1) {
        let n = read([10, 12, 14][g]), s = '';
        while (n >= 3) { const v = read(10); if (v > 999) throw new Error('num'); s += String(v).padStart(3, '0'); n -= 3; }
        if (n === 2) { const v = read(7); if (v > 99) throw new Error('num'); s += String(v).padStart(2, '0'); } else if (n === 1) { const v = read(4); if (v > 9) throw new Error('num'); s += v; }
        text += s; modes.push('numeric');
      } else if (mode === 2) {
        let n = read([9, 11, 13][g]), s = '';
        while (n >= 2) { const v = read(11); if (v >= 45 * 45) throw new Error('alnum'); s += ALNUM[Math.floor(v / 45)] + ALNUM[v % 45]; n -= 2; }
        if (n === 1) { const v = read(6); if (v >= 45) throw new Error('alnum'); s += ALNUM[v]; }
        text += s; modes.push('alphanumeric');
      } else if (mode === 4) {
        const n = read([8, 16, 16][g]), bytes = [];
        for (let i = 0; i < n; i++) bytes.push(read(8));
        text += decodeBytes(bytes, eci); modes.push('byte');
      } else if (mode === 8) {
        const n = read([8, 10, 12][g]), bytes = [];
        for (let i = 0; i < n; i++) {
          const v = read(13), c = Math.floor(v / 0xC0) << 8 | v % 0xC0, w = c + (c < 0x1F00 ? 0x8140 : 0xC140);
          bytes.push(w >> 8, w & 0xFF);
        }
        let t = null;
        try { t = new TextDecoder('shift_jis', { fatal: true }).decode(Uint8Array.from(bytes)); } catch (e) { t = null; }
        if (t === null) L.fail('This QR code holds kanji text, which this browser cannot decode.');
        text += t; modes.push('kanji');
      } else if (mode === 7) {
        const a = read(8);
        eci = (a & 0x80) === 0 ? a : (a & 0xC0) === 0x80 ? ((a & 0x3F) << 8) | read(8) : ((a & 0x1F) << 16) | read(16);
      } else if (mode === 3) { read(16); } // structured append: this is one part of several codes
      else if (mode === 5) { /* FNC1 (GS1) first position */ }
      else if (mode === 9) { read(8); }
      else throw new Error('mode');
    }
    return { text, modes: [...new Set(modes)], eci };
  }

  // ---- Finding the code in the picture ----
  /** Grey levels of the image (transparent counts as white), shrunk by whole steps to at most about 4 megapixels. */
  function greyOf(img) {
    const f = Math.max(1, Math.ceil(Math.sqrt(img.width * img.height / 4e6)));
    const w = Math.floor(img.width / f) || 1, h = Math.floor(img.height / f) || 1, d = img.data;
    const g = new Uint8Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let s = 0;
      for (let dy = 0; dy < f; dy++) for (let dx = 0; dx < f; dx++) {
        const i = ((y * f + dy) * img.width + x * f + dx) * 4, a = d[i + 3] / 255;
        s += ((d[i] * 299 + d[i + 1] * 587 + d[i + 2] * 114) / 1000) * a + 255 * (1 - a);
      }
      g[y * w + x] = Math.round(s / (f * f));
    }
    return { w, h, g, f };
  }

  /** Local thresholds by 8 × 8 blocks (as in the widely used ZXing "hybrid" binarizer): 1 = dark. */
  function binarizeLocal(gr) {
    const { w, h, g } = gr, B = 8, bw = Math.ceil(w / B), bh = Math.ceil(h / B);
    if (bw < 5 || bh < 5) return binarizeGlobal(gr);
    const avg = new Float32Array(bw * bh);
    for (let by = 0; by < bh; by++) for (let bx = 0; bx < bw; bx++) {
      let sum = 0, mn = 255, mx = 0, n = 0;
      for (let y = by * B; y < Math.min(h, by * B + B); y++) for (let x = bx * B; x < Math.min(w, bx * B + B); x++) { const v = g[y * w + x]; sum += v; n++; if (v < mn) mn = v; if (v > mx) mx = v; }
      let a = sum / n;
      if (mx - mn <= 24) {
        a = mn / 2; // a flat block: assume it is light, unless its neighbours say it is a dark area
        if (by > 0 && bx > 0) { const nb = (avg[(by - 1) * bw + bx] + 2 * avg[by * bw + bx - 1] + avg[(by - 1) * bw + bx - 1]) / 4; if (mn < nb) a = nb; }
      }
      avg[by * bw + bx] = a;
    }
    const out = new Uint8Array(w * h);
    for (let by = 0; by < bh; by++) for (let bx = 0; bx < bw; bx++) {
      let s = 0;
      const cx = Math.min(Math.max(bx, 2), bw - 3), cy = Math.min(Math.max(by, 2), bh - 3);
      for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) s += avg[(cy + j) * bw + cx + i];
      const t = s / 25;
      for (let y = by * B; y < Math.min(h, by * B + B); y++) for (let x = bx * B; x < Math.min(w, bx * B + B); x++) out[y * w + x] = g[y * w + x] <= t ? 1 : 0;
    }
    return out;
  }
  /** One threshold for the whole picture (Otsu's method): 1 = dark. */
  function binarizeGlobal(gr) {
    const hist = new Float64Array(256);
    for (const v of gr.g) hist[v]++;
    const n = gr.g.length;
    let sumAll = 0; for (let i = 0; i < 256; i++) sumAll += i * hist[i];
    let wB = 0, sumB = 0, best = -1, t = 127;
    for (let i = 0; i < 256; i++) {
      wB += hist[i]; if (!wB) continue;
      const wF = n - wB; if (!wF) break;
      sumB += i * hist[i];
      const between = wB * wF * Math.pow(sumB / wB - (sumAll - sumB) / wF, 2);
      if (between > best) { best = between; t = i; }
    }
    const out = new Uint8Array(n);
    for (let i = 0; i < n; i++) out[i] = gr.g[i] <= t ? 1 : 0;
    return out;
  }

  function ratioOk(c, slack) {
    const total = c[0] + c[1] + c[2] + c[3] + c[4];
    if (total < 7) return false;
    const m = total / 7, v = m * slack;
    return Math.abs(m - c[0]) < v && Math.abs(m - c[1]) < v && Math.abs(3 * m - c[2]) < 3 * v && Math.abs(m - c[3]) < v && Math.abs(m - c[4]) < v;
  }

  /** Runs dark-light-dark-light-dark through (x, y) along (dx, dy), or null. Returns the counts and the centre offset. */
  function crossCheck(bin, w, h, x, y, dx, dy, maxRun) {
    const at = t => { const px = Math.floor(x + t * dx), py = Math.floor(y + t * dy); return px >= 0 && py >= 0 && px < w && py < h ? bin[py * w + px] : -1; };
    if (at(0) !== 1) return null;
    const c = [0, 0, 0, 0, 0];
    let t = 0;
    while (at(t) === 1) { c[2]++; t--; }
    while (at(t) === 0 && c[1] <= maxRun) { c[1]++; t--; }
    if (at(t) !== 1 || c[1] > maxRun) return null;
    while (at(t) === 1 && c[0] <= maxRun) { c[0]++; t--; }
    if (c[0] > maxRun) return null;
    t = 1;
    while (at(t) === 1) { c[2]++; t++; }
    const endCentre = t;
    while (at(t) === 0 && c[3] <= maxRun) { c[3]++; t++; }
    if (at(t) !== 1 || c[3] > maxRun) return null;
    while (at(t) === 1 && c[4] <= maxRun) { c[4]++; t++; }
    if (c[4] > maxRun) return null;
    return { c, centre: endCentre - c[2] / 2 };
  }

  /** Candidate finder pattern centres: { x, y, size (module size), count (how many scans agreed) }. */
  function findFinders(bin, w, h) {
    const found = [];
    for (let y = 0; y < h; y++) {
      const row = y * w, runs = [];
      for (let x = 0; x < w;) { const c = bin[row + x], s = x; while (x < w && bin[row + x] === c) x++; runs.push(c, s, x - s); }
      for (let i = 0; i + 4 < runs.length / 3; i++) {
        if (runs[3 * i] !== 1) continue;
        const c = [runs[3 * i + 2], runs[3 * i + 5], runs[3 * i + 8], runs[3 * i + 11], runs[3 * i + 14]];
        if (!ratioOk(c, 0.6)) continue;
        const total = c[0] + c[1] + c[2] + c[3] + c[4];
        let cx = runs[3 * (i + 2) + 1] + c[2] / 2;
        const v = crossCheck(bin, w, h, cx, y + 0.5, 0, 1, total);
        if (!v || !ratioOk(v.c, 0.6)) continue;
        const vt = v.c.reduce((a, b) => a + b, 0);
        if (5 * Math.abs(vt - total) >= 2 * total) continue;
        const cy = y + v.centre;
        const hz = crossCheck(bin, w, h, cx, cy, 1, 0, total);
        if (!hz || !ratioOk(hz.c, 0.6)) continue;
        cx = Math.floor(cx) + hz.centre;
        const dg = crossCheck(bin, w, h, cx, cy, 1, 1, total);
        if (!dg || !ratioOk(dg.c, 0.85)) continue;
        const size = (hz.c.reduce((a, b) => a + b, 0) + vt) / 14;
        const near = found.find(f => Math.abs(f.x - cx) <= f.size && Math.abs(f.y - cy) <= f.size && Math.abs(f.size - size) <= Math.max(1, f.size));
        if (near) { const n = near.count; near.x = (near.x * n + cx) / (n + 1); near.y = (near.y * n + cy) / (n + 1); near.size = (near.size * n + size) / (n + 1); near.count++; }
        else found.push({ x: cx, y: cy, size, count: 1 });
        if (found.length > 400) return found;
      }
    }
    return found;
  }

  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  /** Triples of finder candidates that look like the three corners of one code, best first, as [topLeft, topRight, bottomLeft]. */
  function triples(found) {
    const c = found.filter(f => f.count >= 2 || found.length <= 3).sort((a, b) => b.count - a.count).slice(0, 12);
    const out = [];
    for (let i = 0; i < c.length; i++) for (let j = i + 1; j < c.length; j++) for (let k = j + 1; k < c.length; k++) {
      const p = [c[i], c[j], c[k]];
      const sizes = p.map(q => q.size), ms = (sizes[0] + sizes[1] + sizes[2]) / 3;
      if (Math.max(...sizes) > 1.6 * Math.min(...sizes)) continue;
      const d = [[dist(p[1], p[2]), 0], [dist(p[0], p[2]), 1], [dist(p[0], p[1]), 2]].sort((a, b) => a[0] - b[0]);
      const [s1, s2, s3] = d;
      if (s1[0] < 10 * ms * 0.9) continue; // the corners of the smallest code are 14 modules apart
      const err = Math.abs(s1[0] - s2[0]) / s2[0] + Math.abs(s3[0] - Math.hypot(s1[0], s2[0])) / s3[0];
      if (err > 0.5) continue;
      const tl = p[s3[1]], o = p.filter((_, x) => x !== s3[1]);
      let tr = o[0], bl = o[1];
      if ((tr.x - tl.x) * (bl.y - tl.y) - (tr.y - tl.y) * (bl.x - tl.x) < 0) { tr = o[1]; bl = o[0]; }
      out.push({ tl, tr, bl, ms, err });
    }
    return out.sort((a, b) => a.err - b.err).slice(0, 4);
  }

  /** The perspective transform taking 4 points (u, v) to 4 points (x, y): solves the 8 unknowns. */
  function homography(src, dst) {
    const A = [];
    for (let i = 0; i < 4; i++) {
      const [u, v] = src[i], [x, y] = dst[i];
      A.push([u, v, 1, 0, 0, 0, -u * x, -v * x, x]);
      A.push([0, 0, 0, u, v, 1, -u * y, -v * y, y]);
    }
    for (let col = 0; col < 8; col++) {
      let piv = col;
      for (let r = col + 1; r < 8; r++) if (Math.abs(A[r][col]) > Math.abs(A[piv][col])) piv = r;
      if (Math.abs(A[piv][col]) < 1e-12) return null;
      [A[col], A[piv]] = [A[piv], A[col]];
      for (let r = 0; r < 8; r++) if (r !== col) { const f = A[r][col] / A[col][col]; for (let k = col; k < 9; k++) A[r][k] -= f * A[col][k]; }
    }
    const h = A.map((r, i) => r[8] / r[i]);
    return (u, v) => { const z = h[6] * u + h[7] * v + 1; return [(h[0] * u + h[1] * v + h[2]) / z, (h[3] * u + h[4] * v + h[5]) / z]; };
  }

  /** Looks for the bottom-right alignment pattern near where the finders say it should be. */
  function findAlignment(bin, w, h, t, dim) {
    const k = dim - 7, ex = [(t.tr.x - t.tl.x) / k, (t.tr.y - t.tl.y) / k], ey = [(t.bl.x - t.tl.x) / k, (t.bl.y - t.tl.y) / k];
    const u = dim - 6.5 - 3.5, est = [t.tl.x + u * ex[0] + u * ey[0], t.tl.y + u * ex[1] + u * ey[1]];
    const R = Math.max(4, 5 * t.ms), step = Math.max(0.5, t.ms / 4);
    let best = -1, pts = [];
    for (let yy = est[1] - R; yy <= est[1] + R; yy += step) for (let xx = est[0] - R; xx <= est[0] + R; xx += step) {
      let s = 0;
      for (let dv = -2; dv <= 2; dv++) for (let du = -2; du <= 2; du++) {
        const px = Math.floor(xx + du * ex[0] + dv * ey[0]), py = Math.floor(yy + du * ex[1] + dv * ey[1]);
        const want = Math.max(Math.abs(du), Math.abs(dv)) !== 1 ? 1 : 0;
        if (px >= 0 && py >= 0 && px < w && py < h && bin[py * w + px] === want) s++;
      }
      if (s > best) { best = s; pts = [[xx, yy]]; } else if (s === best) pts.push([xx, yy]);
    }
    if (best < 23) return null;
    const near = pts.filter(p => Math.hypot(p[0] - pts[0][0], p[1] - pts[0][1]) <= 2 * t.ms);
    return [near.reduce((a, p) => a + p[0], 0) / near.length, near.reduce((a, p) => a + p[1], 0) / near.length];
  }

  /** The dim × dim modules sampled at their centres through the perspective from the finders (and alignment pattern). */
  function sample(bin, w, h, t, dim, useAlign, nudge) {
    const src = [[3.5, 3.5], [dim - 3.5, 3.5], [3.5, dim - 3.5]], dst = [[t.tl.x, t.tl.y], [t.tr.x, t.tr.y], [t.bl.x, t.bl.y]];
    const ap = useAlign && dim > 21 ? findAlignment(bin, w, h, t, dim) : null;
    if (ap) { src.push([dim - 6.5, dim - 6.5]); dst.push(ap); }
    else {
      // No alignment pattern: the fourth corner as if the code were a parallelogram, moved by `nudge`
      // (in modules along the code's own axes) when the picture is seen at a slant.
      const k = dim - 7, du = nudge ? nudge[0] : 0, dv = nudge ? nudge[1] : 0;
      src.push([dim - 3.5, dim - 3.5]);
      dst.push([t.tr.x + t.bl.x - t.tl.x + (du * (t.tr.x - t.tl.x) + dv * (t.bl.x - t.tl.x)) / k, t.tr.y + t.bl.y - t.tl.y + (du * (t.tr.y - t.tl.y) + dv * (t.bl.y - t.tl.y)) / k]);
    }
    const map = homography(src, dst);
    if (!map) return null;
    const bits = [];
    for (let y = 0; y < dim; y++) {
      const row = new Uint8Array(dim);
      for (let x = 0; x < dim; x++) {
        const p = map(x + 0.5, y + 0.5), px = Math.floor(p[0]), py = Math.floor(p[1]);
        row[x] = px >= 0 && py >= 0 && px < w && py < h ? bin[py * w + px] : 0;
      }
      bits.push(row);
    }
    return bits;
  }

  function transpose(bits) { return bits.map((row, y) => row.map((_, x) => bits[x][y])); }

  /** Decodes a grid of modules (rows of 0/1, 1 = dark); tries the mirror image too. */
  function decodeBits(bits) {
    let lastErr = null;
    for (const b of [bits, transpose(bits)]) {
      try {
        const cw = codewords(b);
        const p = parseData(cw.data, cw.version);
        return Object.assign(cw, p, { mirrored: b !== bits });
      } catch (e) { if (e && e.name === 'InputError') throw e; if (!lastErr || !lastErr.version) lastErr = e; }
    }
    throw lastErr || new Error('decode');
  }

  /** Finds and reads one QR code in an RGBA image. Returns null when none can be read. */
  function decodeImage(img) {
    const gr = greyOf(img);
    const tries = [() => binarizeLocal(gr), () => binarizeGlobal(gr)];
    for (let k = 0; k < 4; k++) {
      let bin = tries[k % 2]();
      if (k >= 2) bin = bin.map(v => 1 - v); // light code on a dark background
      const found = findFinders(bin, gr.w, gr.h);
      for (const t of triples(found)) {
        const est = (dist(t.tl, t.tr) + dist(t.tl, t.bl)) / 2 / t.ms + 7;
        const dims = [];
        const base = Math.round((est - 17) / 4);
        for (const v of [base, base + 1, base - 1, base + 2, base - 2]) if (v >= 1 && v <= 40 && dims.indexOf(v * 4 + 17) === -1) dims.push(v * 4 + 17);
        for (let i = 0; i < dims.length && i < 8; i++) {
          for (const useAlign of [true, false]) {
            const bits = sample(bin, gr.w, gr.h, t, dims[i], useAlign);
            if (!bits) continue;
            try { return Object.assign(decodeBits(bits), { inverted: k >= 2 }); } catch (e) {
              if (e && e.name === 'InputError') throw e;
              if (e && e.version && dims.indexOf(e.version * 4 + 17) === -1) dims.splice(i + 1, 0, e.version * 4 + 17);
            }
            if (dims[i] === 21) break;
          }
        }
        // Small codes seen at a slant: try moving the guessed fourth corner a little.
        for (const dim of dims.filter(d => d <= 29).slice(0, 2)) {
          for (let r = 0.5; r <= 3; r += 0.5) for (let a = -r; a <= r; a += 0.5) for (const [du, dv] of [[a, -r], [a, r], [-r, a], [r, a]]) {
            const bits = sample(bin, gr.w, gr.h, t, dim, false, [du, dv]);
            if (!bits || !readFormat(bits)) continue;
            try { return Object.assign(decodeBits(bits), { inverted: k >= 2 }); } catch (e) { if (e && e.name === 'InputError') throw e; }
          }
        }
      }
    }
    return null;
  }

  // ---- What the text is, and what to watch for ----
  const SHORTENERS = ['bit.ly', 'tinyurl.com', 't.co', 'goo.gl', 'is.gd', 'cutt.ly', 'rb.gy', 'ow.ly', 'shorturl.at', 'tiny.cc', 'rebrand.ly', 'buff.ly', 's.id', 't.ly', 'qrco.de'];
  const HIDDEN = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F\u00AD\u200B-\u200F\u202A-\u202E\u2060-\u2064\u2066-\u2069\uFEFF]/;

  /** Host of a link written as scheme://[user@]host[:port]/..., read by hand so nothing is fetched or opened. */
  function linkParts(text) {
    const m = /^([a-z][a-z0-9+.-]*):\/\/([^/?#\s]*)/i.exec(text.trim()) || (/^www\./i.test(text.trim()) ? /^()([^/?#\s]*)/.exec(text.trim()) : null);
    if (!m) return null;
    const auth = m[2], at = auth.lastIndexOf('@');
    const host = (at >= 0 ? auth.slice(at + 1) : auth).replace(/:\d*$/, '').toLowerCase();
    return { scheme: (m[1] || '').toLowerCase(), host, userinfo: at >= 0 };
  }

  function wifiFields(text) {
    const out = {};
    const body = text.slice(5);
    const re = /([A-Za-z]+):((?:\\.|[^;\\])*);/g;
    let m;
    while ((m = re.exec(body))) out[m[1].toUpperCase()] = m[2].replace(/\\(.)/g, '$1');
    return out;
  }

  /** CRC-16/CCITT-FALSE (polynomial 0x1021, start 0xFFFF), as EMVCo payment codes use. */
  function crc16(s) {
    let c = 0xFFFF;
    for (const b of new TextEncoder().encode(s)) { c ^= b << 8; for (let i = 0; i < 8; i++) c = c & 0x8000 ? ((c << 1) ^ 0x1021) & 0xFFFF : (c << 1) & 0xFFFF; }
    return c;
  }
  /** Top-level fields of an EMVCo merchant payment code: two-digit id, two-digit length, value. */
  function emvFields(text) {
    const f = {};
    for (let i = 0; i + 4 <= text.length;) {
      const id = text.slice(i, i + 2), n = Number(text.slice(i + 2, i + 4));
      if (!/^\d\d$/.test(id) || !/^\d\d$/.test(text.slice(i + 2, i + 4)) || i + 4 + n > text.length) return null;
      f[id] = text.slice(i + 4, i + 4 + n); i += 4 + n;
    }
    return f;
  }

  /** What kind of content this is, with facts and warnings to show beside it. */
  function describe(text) {
    const t = text.trim(), items = [], warn = [];
    let kind = 'Text';
    if (HIDDEN.test(text)) warn.push('It contains invisible or direction-changing characters, which can make text look different from what it is. Be careful copying it.');
    const link = linkParts(t);
    if (/^(javascript|data|vbscript|file):/i.test(t)) { kind = 'Script or file link'; warn.push('This is a ' + t.split(':')[0].toLowerCase() + ': link, not a web page. Do not paste it into a browser.'); }
    else if (link) {
      kind = 'Web link';
      items.push({ label: 'Link goes to', value: link.host || '(no address)' });
      if (link.scheme === 'http') warn.push('The link is not encrypted (http, not https): what you type on that page can be read on the way.');
      if (link.userinfo) warn.push('The address has an @ in it: the real site is the part after the @ (' + link.host + '), not the words before it.');
      if (/^\d{1,3}(\.\d{1,3}){3}$/.test(link.host) || /^\[/.test(link.host)) warn.push('The link is a bare number (IP address), not a named website. Real banks and shops do not use these.');
      if (/(^|\.)xn--/.test(link.host) || /[^\x00-\x7F]/.test(link.host)) warn.push('The address uses non-English letters, which can imitate a well-known site (a "look-alike" address). Check it letter by letter.');
      if (SHORTENERS.some(s => link.host === s || link.host.endsWith('.' + s))) warn.push('This is a shortened link: it hides where it really goes.');
      if (!/^https?$/.test(link.scheme) && link.scheme) warn.push('The link opens an app (' + link.scheme + '://), not a web page.');
    } else if (/^WIFI:/i.test(t)) {
      kind = 'Wi-Fi network';
      const f = wifiFields(t);
      items.push({ label: 'Network name', value: f.S || '(none)' }, { label: 'Security', value: f.T ? (f.T.toLowerCase() === 'nopass' ? 'Open (no password)' : f.T) : 'Open (no password)' });
      if (f.P) items.push({ label: 'Password', value: f.P });
      if (/^true$/i.test(f.H || '')) items.push({ label: 'Hidden network', value: 'Yes' });
    } else if (/^tel:/i.test(t)) { kind = 'Phone number'; items.push({ label: 'Number', value: t.slice(4) }); warn.push('Only call it if you know whose number it is.'); }
    else if (/^(sms|smsto):/i.test(t)) { kind = 'Text message'; const p = t.split(':'); items.push({ label: 'To', value: p[1] || '' }); if (p.length > 2) items.push({ label: 'Message', value: p.slice(2).join(':') }); warn.push('Sending it may cost money: some codes text premium-rate numbers.'); }
    else if (/^mailto:/i.test(t)) { kind = 'Email'; items.push({ label: 'To', value: t.slice(7).split('?')[0] }); }
    else if (/^geo:/i.test(t)) { kind = 'Map location'; items.push({ label: 'Place', value: t.slice(4).split('?')[0] }); }
    else if (/^BEGIN:VCARD/i.test(t)) { kind = 'Contact card'; const n = /\nFN:([^\r\n]*)/i.exec(t); if (n) items.push({ label: 'Name', value: n[1] }); }
    else if (/^000201/.test(t)) {
      const f = emvFields(t);
      if (f) {
        kind = 'Payment code (EMVCo)';
        if (f['59']) items.push({ label: 'Merchant', value: f['59'] + (f['60'] ? ', ' + f['60'] : '') });
        if (f['54']) items.push({ label: 'Amount', value: (f['53'] === '586' ? 'Rs ' : '') + f['54'] + (f['53'] && f['53'] !== '586' ? ' (currency ' + f['53'] + ')' : '') });
        if (f['63'] !== undefined) {
          const ok = /^[0-9A-F]{4}$/i.test(f['63']) && parseInt(f['63'], 16) === crc16(t.slice(0, t.length - 4));
          items.push({ label: 'Checksum', value: ok ? 'Correct' : 'Does not match (the code is damaged or was changed)' });
          if (!ok) warn.push('The payment code\'s checksum is wrong. Do not pay with it.');
        }
        warn.push('Before paying, check that your banking app shows the merchant name you expect. A sticker over a shop\'s real code is a known scam.');
      }
    }
    return { kind, items, warn };
  }

  const NOTE = 'This app never opens links or joins networks: it only shows what is inside the code. Copy the text only if you trust where it came from.';

  const spec = {
    inputs: [
      { id: 'img', label: 'Photo or screenshot of a QR code', type: 'image', help: 'PNG, JPEG, WebP, GIF or BMP. It is read in this browser and never uploaded. Crop to one code if the picture has several.' },
      { id: 'show', label: 'Show', type: 'select', value: 'text', options: [{ value: 'text', label: 'The text inside the code' }, { value: 'details', label: 'The text and technical details' }] },
      { id: 'invisible', label: 'Mark invisible characters in the text as [U+…]', type: 'checkbox', value: true }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the picture');
      const show = v.show === undefined || v.show === '' ? 'text' : v.show;
      L.choice({ text: 1, details: 1 }, show, 'what to show');
      if (!img) return { items: [{ label: 'QR code', value: 'Choose a photo or screenshot above' }, { label: 'Privacy', value: 'The picture stays on this device' }, { label: 'Links', value: 'Shown as text, never opened' }], note: NOTE };
      if (img.width < 21 || img.height < 21) L.fail(`This picture is only ${img.width} × ${img.height} pixels: a QR code needs at least 21 × 21. Use a bigger picture.`);
      const r = decodeImage(img);
      if (!r) L.fail('No QR code could be read in this picture. Make sure the whole code is in view with a light border around it, in focus and not too small; crop to one code if there are several. Very damaged codes cannot be read.');
      const d = describe(r.text);
      const shown = v.invisible === false || v.invisible === 'false' ? r.text : r.text.replace(new RegExp(HIDDEN.source, 'g'), c => '[U+' + c.charCodeAt(0).toString(16).toUpperCase().padStart(4, '0') + ']');
      const items = [{ label: 'Contains', value: d.kind }].concat(d.items);
      items.push({ label: 'Length', value: `${L.fmt([...r.text].length, 0)} characters` });
      if (d.warn.length) items.push({ label: 'Be careful', value: d.warn.join(' ') });
      if (show === 'details') {
        items.push({ label: 'QR version', value: `${r.version} (${r.version * 4 + 17} × ${r.version * 4 + 17} modules)` },
          { label: 'Error correction', value: `${r.level.name} (repairs about ${r.level.pct}%)` },
          { label: 'Damage repaired', value: r.fixed ? `${r.fixed} ${r.fixed === 1 ? 'codeword' : 'codewords'} fixed` : 'none needed' },
          { label: 'Encoding', value: (r.modes.join(' + ') || 'empty') + (r.eci !== null ? `, character set ECI ${r.eci}` : '') + (r.inverted ? ', light on dark' : '') + (r.mirrored ? ', mirrored' : '') });
      }
      return { items, text: shown, note: (d.warn.length ? 'Read the warning above before using this. ' : '') + NOTE };
    }
  };
  return { meta, spec, rsCorrect, decodeImage, decodeBits, parseData, describe, crc16, linkParts, functionMap, readFormat };
});
