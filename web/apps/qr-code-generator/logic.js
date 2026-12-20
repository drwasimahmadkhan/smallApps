(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'qr-code-generator', name: 'QR Code Generator', tagline: 'QR codes for links, text and Wi‑Fi',
    features: ['Standard QR codes (ISO/IEC 18004, versions 1 to 40) for a link, any text, a phone number or Wi-Fi details', 'Wi-Fi codes that phones join with one tap (WPA/WPA2, WEP or open network); the password is never saved in this browser',
      'Error correction L, M, Q or H: higher survives smudges and logos but makes a bigger code', 'Picks the smallest size and the best mask pattern automatically',
      'Shows the code on screen and gives a crisp SVG file to download and print at any size', 'Works offline: nothing you type is sent anywhere']
  };

  // ---- Reed-Solomon over GF(256) with the QR polynomial x^8 + x^4 + x^3 + x^2 + 1 ----
  function gfMul(x, y) {
    let z = 0;
    for (let i = 7; i >= 0; i--) { z = (z << 1) ^ ((z >>> 7) * 0x11D); z ^= ((y >>> i) & 1) * x; }
    return z & 0xFF;
  }
  function rsDivisor(degree) {
    const r = new Array(degree).fill(0); r[degree - 1] = 1;
    let root = 1;
    for (let i = 0; i < degree; i++) {
      for (let j = 0; j < r.length; j++) { r[j] = gfMul(r[j], root); if (j + 1 < r.length) r[j] ^= r[j + 1]; }
      root = gfMul(root, 0x02);
    }
    return r;
  }
  /** Error-correction codewords for data (the remainder of data(x) * x^n divided by the generator). */
  function rsRemainder(data, degree) {
    const div = rsDivisor(degree), r = new Array(degree).fill(0);
    for (const b of data) {
      const f = b ^ r.shift(); r.push(0);
      for (let i = 0; i < degree; i++) r[i] ^= gfMul(div[i], f);
    }
    return r;
  }

  // ---- Tables from the QR standard ----
  const LEVELS = { L: { ord: 0, fmt: 1, label: 'L (recovers about 7%)' }, M: { ord: 1, fmt: 0, label: 'M (about 15%)' }, Q: { ord: 2, fmt: 3, label: 'Q (about 25%)' }, H: { ord: 3, fmt: 2, label: 'H (about 30%)' } };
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

  /** Modules left for data and error correction after the fixed patterns. */
  function rawModules(ver) {
    let r = (16 * ver + 128) * ver + 64;
    if (ver >= 2) { const n = Math.floor(ver / 7) + 2; r -= (25 * n - 10) * n - 55; if (ver >= 7) r -= 36; }
    return r;
  }
  function dataCodewords(ver, lv) { return Math.floor(rawModules(ver) / 8) - ECC_PER_BLOCK[lv.ord][ver] * BLOCKS[lv.ord][ver]; }

  // ---- Data encoding (one segment: numeric, alphanumeric or byte) ----
  const ALNUM = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:';
  const MODES = {
    numeric: { bits: 0x1, count: [10, 12, 14] },
    alphanumeric: { bits: 0x2, count: [9, 11, 13] },
    byte: { bits: 0x4, count: [8, 16, 16] }
  };
  function countBits(mode, ver) { return MODES[mode].count[ver <= 9 ? 0 : ver <= 26 ? 1 : 2]; }
  function pickMode(text) { return /^[0-9]*$/.test(text) ? 'numeric' : /^[0-9A-Z $%*+\-./:]*$/.test(text) ? 'alphanumeric' : 'byte'; }

  /** The data bits of text in a mode (without mode and count headers), and the character count. */
  function payload(text, mode) {
    const bits = [];
    const put = (v, n) => { for (let i = n - 1; i >= 0; i--) bits.push((v >>> i) & 1); };
    if (mode === 'numeric') {
      for (let i = 0; i < text.length; i += 3) { const g = text.slice(i, i + 3); put(+g, g.length * 3 + 1); }
      return { bits, count: text.length };
    }
    if (mode === 'alphanumeric') {
      for (let i = 0; i < text.length; i += 2) {
        if (i + 1 < text.length) put(ALNUM.indexOf(text[i]) * 45 + ALNUM.indexOf(text[i + 1]), 11);
        else put(ALNUM.indexOf(text[i]), 6);
      }
      return { bits, count: text.length };
    }
    const bytes = new TextEncoder().encode(text);
    for (const b of bytes) put(b, 8);
    return { bits, count: bytes.length };
  }

  /** Data codewords (with mode, count, terminator and padding) for the smallest version that fits. */
  function encodeData(text, level) {
    const lv = L.choice(LEVELS, level, 'error correction level');
    const mode = pickMode(text);
    const p = payload(text, mode);
    for (let ver = 1; ver <= 40; ver++) {
      const cb = countBits(mode, ver);
      if (p.count >= 1 << cb) continue;
      const capBits = dataCodewords(ver, lv) * 8;
      const used = 4 + cb + p.bits.length;
      if (used > capBits) continue;
      const bits = [];
      const put = (v, n) => { for (let i = n - 1; i >= 0; i--) bits.push((v >>> i) & 1); };
      put(MODES[mode].bits, 4); put(p.count, cb);
      for (const b of p.bits) bits.push(b);
      put(0, Math.min(4, capBits - bits.length));
      put(0, (8 - bits.length % 8) % 8);
      const words = [];
      for (let i = 0; i < bits.length; i += 8) { let w = 0; for (let k = 0; k < 8; k++) w = (w << 1) | bits[i + k]; words.push(w); }
      for (let pad = 0xEC; words.length < capBits / 8; pad ^= 0xEC ^ 0x11) words.push(pad);
      return { version: ver, mode, level: lv, data: words, count: p.count };
    }
    const max = { L: 2953, M: 2331, Q: 1663, H: 1273 }[level];
    L.fail(`Too much to fit in a QR code at level ${level}: the most is ${L.fmt(max, 0)} bytes of text (about ${L.fmt(max, 0)} English letters, fewer in Urdu). Shorten it or choose level L.`);
  }

  /** Splits data into blocks, adds error correction to each and interleaves them as the standard requires. */
  function addEcc(data, ver, lv) {
    const nBlocks = BLOCKS[lv.ord][ver], eccLen = ECC_PER_BLOCK[lv.ord][ver];
    const raw = Math.floor(rawModules(ver) / 8);
    const nShort = nBlocks - raw % nBlocks, shortLen = Math.floor(raw / nBlocks);
    const blocks = [];
    for (let i = 0, k = 0; i < nBlocks; i++) {
      const dat = data.slice(k, k + shortLen - eccLen + (i < nShort ? 0 : 1));
      k += dat.length;
      const ecc = rsRemainder(dat, eccLen);
      if (i < nShort) dat.push(0);
      blocks.push(dat.concat(ecc));
    }
    const out = [];
    for (let i = 0; i < blocks[0].length; i++) {
      for (let j = 0; j < blocks.length; j++) if (i !== shortLen - eccLen || j >= nShort) out.push(blocks[j][i]);
    }
    return out;
  }

  function alignPositions(ver) {
    if (ver === 1) return [];
    const n = Math.floor(ver / 7) + 2, size = ver * 4 + 17;
    const step = ver === 32 ? 26 : Math.ceil((ver * 4 + 4) / (n * 2 - 2)) * 2;
    const out = [6];
    for (let pos = size - 7; out.length < n; pos -= step) out.splice(1, 0, pos);
    return out;
  }

  /** The 15 format bits (level and mask, BCH-protected and masked with 101010000010010). */
  function formatBits(lv, mask) {
    const d = (lv.fmt << 3) | mask;
    let r = d;
    for (let i = 0; i < 10; i++) r = (r << 1) ^ ((r >>> 9) * 0x537);
    return ((d << 10) | r) ^ 0x5412;
  }
  /** The 18 version bits used from version 7 up. */
  function versionBits(ver) {
    let r = ver;
    for (let i = 0; i < 12; i++) r = (r << 1) ^ ((r >>> 11) * 0x1F25);
    return (ver << 12) | r;
  }

  const MASKS = [
    (x, y) => (x + y) % 2 === 0, (x, y) => y % 2 === 0, x => x % 3 === 0, (x, y) => (x + y) % 3 === 0,
    (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0, (x, y) => (x * y) % 2 + (x * y) % 3 === 0,
    (x, y) => ((x * y) % 2 + (x * y) % 3) % 2 === 0, (x, y) => ((x + y) % 2 + (x * y) % 3) % 2 === 0];

  function bit(v, i) { return ((v >>> i) & 1) !== 0; }

  function baseMatrix(ver) {
    const size = ver * 4 + 17;
    const m = [], fn = [];
    for (let y = 0; y < size; y++) { m.push(new Array(size).fill(false)); fn.push(new Array(size).fill(false)); }
    const set = (x, y, dark) => { m[y][x] = dark; fn[y][x] = true; };
    for (let i = 0; i < size; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
    for (const [cx, cy] of [[3, 3], [size - 4, 3], [3, size - 4]]) {
      for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) {
        const d = Math.max(Math.abs(dx), Math.abs(dy)), x = cx + dx, y = cy + dy;
        if (x >= 0 && x < size && y >= 0 && y < size) set(x, y, d !== 2 && d !== 4);
      }
    }
    const al = alignPositions(ver), n = al.length;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      if ((i === 0 && j === 0) || (i === 0 && j === n - 1) || (i === n - 1 && j === 0)) continue;
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) set(al[i] + dx, al[j] + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
    }
    // Reserve the format areas (filled in once the mask is chosen) and draw the version blocks.
    placeFormat(m, fn, set, 0);
    if (ver >= 7) {
      const vb = versionBits(ver);
      for (let i = 0; i < 18; i++) { const a = size - 11 + i % 3, b = Math.floor(i / 3); set(a, b, bit(vb, i)); set(b, a, bit(vb, i)); }
    }
    return { size, m, fn, set };
  }

  function placeFormat(m, fn, set, bits) {
    const size = m.length;
    for (let i = 0; i <= 5; i++) set(8, i, bit(bits, i));
    set(8, 7, bit(bits, 6)); set(8, 8, bit(bits, 7)); set(7, 8, bit(bits, 8));
    for (let i = 9; i < 15; i++) set(14 - i, 8, bit(bits, i));
    for (let i = 0; i < 8; i++) set(size - 1 - i, 8, bit(bits, i));
    for (let i = 8; i < 15; i++) set(8, size - 15 + i, bit(bits, i));
    set(8, size - 8, true); // the dark module
  }

  /** Places codewords in the zigzag order of the standard. */
  function placeData(g, words) {
    const { size, m, fn } = g;
    let i = 0;
    for (let right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < size; vert++) {
        for (let j = 0; j < 2; j++) {
          const x = right - j, up = ((right + 1) & 2) === 0, y = up ? size - 1 - vert : vert;
          if (!fn[y][x] && i < words.length * 8) { m[y][x] = bit(words[i >>> 3], 7 - (i & 7)); i++; }
        }
      }
    }
  }

  /** Penalty score of a finished symbol (rules N1 to N4 of the standard); lower is easier to scan. */
  function penalty(m) {
    const size = m.length;
    let p = 0;
    const line = get => {
      let s = 0, run = 1;
      for (let i = 1; i <= size; i++) {
        if (i < size && get(i) === get(i - 1)) run++;
        else { if (run >= 5) s += 3 + run - 5; run = 1; }
      }
      // 1:1:3:1:1 finder-like pattern with 4 light modules on one side.
      for (let i = 0; i + 6 < size; i++) {
        if (get(i) && !get(i + 1) && get(i + 2) && get(i + 3) && get(i + 4) && !get(i + 5) && get(i + 6)) {
          const lightBefore = [1, 2, 3, 4].every(k => i - k < 0 || !get(i - k));
          const lightAfter = [1, 2, 3, 4].every(k => i + 6 + k >= size || !get(i + 6 + k));
          if (lightBefore) s += 40;
          if (lightAfter) s += 40;
        }
      }
      return s;
    };
    for (let y = 0; y < size; y++) p += line(x => m[y][x]);
    for (let x = 0; x < size; x++) p += line(y => m[y][x]);
    for (let y = 0; y + 1 < size; y++) for (let x = 0; x + 1 < size; x++) {
      const c = m[y][x];
      if (c === m[y][x + 1] && c === m[y + 1][x] && c === m[y + 1][x + 1]) p += 3;
    }
    let dark = 0;
    for (const row of m) for (const c of row) if (c) dark++;
    const total = size * size;
    p += (Math.ceil(Math.abs(dark * 20 - total * 10) / total) - 1) * 10;
    return p;
  }

  /** A full QR symbol: { version, size, modules (rows of booleans, true = dark), mask, mode, level }. */
  function makeQR(text, level, forceMask) {
    const enc = encodeData(text, level);
    const words = addEcc(enc.data, enc.version, enc.level);
    let best = null;
    for (let mask = 0; mask < 8; mask++) {
      if (forceMask !== undefined && mask !== forceMask) continue;
      const g = baseMatrix(enc.version);
      placeData(g, words);
      for (let y = 0; y < g.size; y++) for (let x = 0; x < g.size; x++) if (!g.fn[y][x] && MASKS[mask](x, y)) g.m[y][x] = !g.m[y][x];
      placeFormat(g.m, g.fn, g.set, formatBits(enc.level, mask));
      const score = penalty(g.m);
      if (!best || score < best.score) best = { score, mask, m: g.m };
    }
    return { version: enc.version, size: best.m.length, modules: best.m, mask: best.mask, mode: enc.mode, level, count: enc.count, codewords: words };
  }

  /** Escapes \ ; , : and " as the Wi-Fi QR format requires. */
  function wifiEscape(s) { return String(s).replace(/([\\;,:"])/g, '\\$1'); }
  function wifiText(ssid, password, security, hidden) {
    const id = String(ssid || '');
    if (!id.trim()) L.fail('Type the Wi-Fi network name (SSID).');
    if (new TextEncoder().encode(id).length > 32) L.fail('A Wi-Fi network name can be at most 32 bytes long.');
    const sec = L.choice({ WPA: 'WPA', WEP: 'WEP', nopass: 'nopass' }, security, 'Wi-Fi security type');
    const pw = String(password || '');
    if (sec === 'WPA' && (pw.length < 8 || pw.length > 63)) L.fail('A WPA/WPA2 Wi-Fi password is 8 to 63 characters long.');
    if (sec === 'WEP' && !pw) L.fail('Type the WEP password, or choose "Open network".');
    return `WIFI:T:${sec};S:${wifiEscape(id)};${sec === 'nopass' ? '' : `P:${wifiEscape(pw)};`}${hidden ? 'H:true;' : ''};`;
  }

  /** SVG with a 4-module quiet zone; horizontal runs of dark modules are drawn as one rectangle. */
  function toSVG(q, px) {
    const n = q.size + 8;
    let d = '';
    q.modules.forEach((row, y) => {
      for (let x = 0; x < q.size; x++) {
        if (!row[x]) continue;
        let e = x; while (e + 1 < q.size && row[e + 1]) e++;
        d += `M${x + 4} ${y + 4}h${e - x + 1}v1h-${e - x + 1}z`;
        x = e;
      }
    });
    const size = px ? ` width="${n * px}" height="${n * px}"` : '';
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${n} ${n}"${size} shape-rendering="crispEdges"><rect width="${n}" height="${n}" fill="#fff"/><path fill="#000" d="${d}"/></svg>`;
  }

  /** Two rows of modules per text line with half blocks (dark = block), quiet zone included. */
  function toText(q) {
    const n = q.size, at = (x, y) => x >= 0 && y >= 0 && x < n && y < n && q.modules[y][x];
    const out = [];
    for (let y = -4; y < n + 4; y += 2) {
      let s = '';
      for (let x = -4; x < n + 4; x++) { const a = at(x, y), b = at(x, y + 1); s += a && b ? '█' : a ? '▀' : b ? '▄' : ' '; }
      out.push(s);
    }
    return out.join('\n');
  }

  // Shows the code as a real image above the results. The runtime itself can only show text,
  // so this adds one style rule to this page (built only from the SVG made here).
  function showPreview(svg) {
    if (typeof document === 'undefined' || !document.head) return;
    let s = document.getElementById('qr-preview-style');
    if (!s) { s = document.createElement('style'); s.id = 'qr-preview-style'; document.head.appendChild(s); }
    s.textContent = svg ? `.sa-results::before{content:url("data:image/svg+xml,${encodeURIComponent(svg)}");display:block;margin:0 0 14px;}` : '';
  }

  const KINDS = { url: 'Link (web address)', text: 'Text', phone: 'Phone number', wifi: 'Wi-Fi network' };

  function contentFor(v) {
    const kind = v.kind === undefined || v.kind === '' ? 'url' : v.kind;
    L.choice(KINDS, kind, 'kind of QR code');
    if (kind === 'wifi') return { kind, text: wifiText(v.ssid, v.password, v.security || 'WPA', !!v.hidden) };
    const raw = String(v.content === undefined || v.content === null ? '' : v.content);
    const t = kind === 'text' ? raw : raw.trim();
    if (!t.trim()) L.fail(kind === 'url' ? 'Type the link to put in the QR code, like https://example.com.' : kind === 'phone' ? 'Type the phone number, like +92 300 1234567.' : 'Type the text to put in the QR code.');
    if (kind === 'url') {
      if (/\s/.test(t)) L.fail('A link cannot contain spaces. Check what you pasted.');
      if (/^(javascript|data|vbscript):/i.test(t)) L.fail('That is not a web link. Use an address starting with https://.');
      const full = /^[a-z][a-z0-9+.-]*:/i.test(t) ? t : 'https://' + t;
      if (!/^(https?|mailto|tel|sms|geo):/i.test(full)) L.fail('Use a web link starting with https:// (or http://).');
      if (/^https?:/i.test(full) && !/^https?:\/\/[^/?#\s]+\.[^/?#\s]+/i.test(full) && !/^https?:\/\/localhost/i.test(full)) L.fail('That link has no domain, like example.com.');
      return { kind, text: full, added: full !== t };
    }
    if (kind === 'phone') {
      const digits = t.replace(/[\s()-]/g, '');
      if (!/^\+?\d{4,15}$/.test(digits)) L.fail('A phone number has 4 to 15 digits, with an optional + at the start.');
      return { kind, text: 'tel:' + digits };
    }
    return { kind, text: t };
  }

  const spec = {
    inputs: [
      { id: 'kind', label: 'What goes in the code', type: 'select', value: 'url', options: Object.keys(KINDS).map(k => ({ value: k, label: KINDS[k] })) },
      { id: 'content', label: 'Link, text or phone number', type: 'textarea', rows: 3, value: 'https://example.com', wide: true, help: 'Not used for Wi-Fi codes.' },
      { id: 'ssid', label: 'Wi-Fi network name (SSID)', type: 'text', value: '', help: 'For Wi-Fi codes only, spelled exactly as phones show it.' },
      { id: 'password', label: 'Wi-Fi password', type: 'text', value: '', noSave: true, help: 'Never saved in this browser.' },
      { id: 'security', label: 'Wi-Fi security', type: 'select', value: 'WPA', options: [{ value: 'WPA', label: 'WPA / WPA2 / WPA3 (most routers)' }, { value: 'WEP', label: 'WEP (old routers)' }, { value: 'nopass', label: 'Open network (no password)' }] },
      { id: 'hidden', label: 'The Wi-Fi network is hidden', type: 'checkbox', value: false },
      { id: 'level', label: 'Error correction', type: 'select', value: 'M', options: Object.keys(LEVELS).map(k => ({ value: k, label: LEVELS[k].label })) },
      { id: 'output', label: 'Text box shows', type: 'select', value: 'svg', options: [{ value: 'svg', label: 'SVG file (download to print or share)' }, { value: 'blocks', label: 'The code drawn with text blocks' }, { value: 'content', label: 'The exact text inside the code' }] }
    ],
    compute(v) {
      showPreview('');
      const c = contentFor(v);
      const level = v.level === undefined || v.level === '' ? 'M' : v.level;
      L.choice(LEVELS, level, 'error correction level');
      const out = v.output === undefined || v.output === '' ? 'svg' : v.output;
      L.choice({ svg: 1, blocks: 1, content: 1 }, out, 'output');
      const q = makeQR(c.text, level);
      const svg = toSVG(q);
      const scale = Math.max(2, Math.min(8, Math.floor(264 / (q.size + 8))));
      showPreview(toSVG(q, scale));
      const modeName = { numeric: 'numeric (digits only, most compact)', alphanumeric: 'alphanumeric (capitals, digits and $%*+-./: space)', byte: 'byte (any text, UTF-8)' }[q.mode];
      const shown = c.kind === 'wifi' ? c.text.replace(/;P:(?:\\.|[^;\\])*;/, ';P:••••••;') : c.text;
      const items = [
        { label: 'QR code', value: `Version ${q.version}: ${q.size} × ${q.size} modules (${q.size + 8} with the white border)` },
        { label: 'Contains', value: shown.length > 120 ? shown.slice(0, 117) + '…' : shown },
        { label: 'Error correction', value: LEVELS[level].label },
        { label: 'Encoding', value: `${modeName}, ${L.fmt(q.count, 0)} ${q.mode === 'byte' ? (q.count === 1 ? 'byte' : 'bytes') : (q.count === 1 ? 'character' : 'characters')}` },
        { label: 'Print size', value: `at least ${L.fmt(Math.max(2, (q.size + 8) * 0.05), 1)} cm wide; to scan from further away, about a tenth of the distance (10 cm for 1 metre)` }
      ];
      let note = 'The image above is drawn in this page. Test-scan it with your phone before printing. ';
      if (c.added) note += 'https:// was added to the front of the link. ';
      if (c.kind === 'wifi') note += 'Anyone who scans this code can join your Wi-Fi. The password is hidden on this page but is inside the code and the SVG file. ';
      if (q.version > 10) note += 'This is a large code: shorter text (or a short link) gives bigger squares that scan more easily. ';
      if (out === 'svg') return { items, text: svg, filename: 'qr-code.svg', mime: 'image/svg+xml', note: note + 'Download the SVG to print it sharp at any size.' };
      if (out === 'blocks') return { items, text: toText(q), note: note + 'Text blocks are for copying into a plain-text message; use the SVG file for printing.' };
      return { items, text: c.text, note: note + 'This is exactly what a phone reads from the code.' };
    }
  };
  return { meta, spec, gfMul, rsRemainder, rsDivisor, encodeData, addEcc, formatBits, versionBits, alignPositions, dataCodewords, rawModules, makeQR, wifiText, toSVG, toText, penalty, LEVELS };
});
