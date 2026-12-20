const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const gen = require('../qr-code-generator/logic.js');
const app = require('./logic.js');

/**
 * Draws a QR code made by this repo's QR Code Generator into an RGBA picture, the way a camera or screenshot
 * would show it: `scale` pixels per module, a 4-module light border, optionally turned, tilted (perspective),
 * mirrored, in other colours, with some modules flipped (damage). Edges are anti-aliased (2 × 2 samples).
 */
function qrImage(text, level, o) {
  o = o || {};
  const q = gen.makeQR(text, level, o.mask);
  const n = q.size, scale = o.scale || 4, W = Math.ceil((n + 8) * scale * (o.pad || 1)), H = W;
  const a = (o.rotate || 0) * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a);
  const dark = o.dark || [0, 0, 0], light = o.light || [255, 255, 255], flips = new Set(o.flip || []);
  const data = new Uint8ClampedArray(W * H * 4);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    let dk = 0;
    for (let s = 0; s < 4; s++) {
      let px = x + (s % 2 + 0.5) / 2 - W / 2, py = y + (Math.floor(s / 2) + 0.5) / 2 - H / 2;
      if (o.persp) { const z = 1 + o.persp * py / H; px /= z; py /= z; }
      let mx = Math.floor((px * cos + py * sin) / scale + n / 2), my = Math.floor((-px * sin + py * cos) / scale + n / 2);
      if (o.mirror) [mx, my] = [my, mx];
      let d = mx >= 0 && my >= 0 && mx < n && my < n && q.modules[my][mx];
      if (flips.has(my * n + mx)) d = !d;
      if (d) dk++;
    }
    const f = dk / 4, i = (y * W + x) * 4;
    for (let c = 0; c < 3; c++) data[i + c] = Math.round(dark[c] * f + light[c] * (1 - f));
    data[i + 3] = 255;
  }
  return { width: W, height: H, data, version: q.version };
}
const read = (img, over) => app.spec.compute(Object.assign({ img, show: 'details', invisible: true }, over));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('Reed-Solomon repairs up to half the error-correction codewords (published HELLO WORLD 1-M example)', () => {
  // The 16 data and 10 error-correction codewords of the widely published version 1-M "HELLO WORLD" example.
  const good = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17, 196, 35, 39, 119, 235, 215, 231, 226, 93, 23];
  const five = good.slice(); five[0] ^= 1; five[3] ^= 0xFF; five[10] = 0; five[20] ^= 7; five[25] ^= 0x80;
  assert.equal(app.rsCorrect(five, 10), 5);
  assert.deepEqual(five, good);
  assert.equal(app.rsCorrect(good.slice(), 10), 0);
  const six = good.slice(); [0, 3, 7, 10, 20, 25].forEach(i => { six[i] ^= 0x55; });
  assert.equal(app.rsCorrect(six, 10), -1); // 6 errors are more than 10 / 2: refused, not "repaired" wrongly
});

test('reads versions 1 to 10 at every error-correction level', () => {
  // Byte capacity per version from the QR standard's capacity table: text this long needs exactly that version.
  const caps = { L: [17, 32, 53, 78, 106, 134, 154, 192, 230, 271], M: [14, 26, 42, 62, 84, 106, 122, 152, 180, 213], Q: [11, 20, 32, 46, 60, 74, 86, 108, 130, 151], H: [7, 14, 24, 34, 44, 58, 64, 84, 98, 119] };
  for (const level of Object.keys(caps)) for (let v = 1; v <= 10; v++) {
    const text = `v${v}${level}:` + 'abcdefghij'.repeat(30).slice(0, caps[level][v - 1] - 4 - String(v).length);
    const r = read(qrImage(text, level, { scale: 3 }));
    assert.equal(r.text, text, `version ${v}-${level}`);
    assert.equal(item(r, 'QR version'), `${v} (${4 * v + 17} × ${4 * v + 17} modules)`);
    assert.equal(item(r, 'Error correction').charAt(0), level);
  }
  // Every one of the 8 mask patterns.
  for (let mask = 0; mask < 8; mask++) assert.equal(read(qrImage('MASK ' + mask, 'Q', { mask })).text, 'MASK ' + mask, `mask ${mask}`);
  // Digits only use numeric mode, capitals alphanumeric mode, Urdu UTF-8 bytes.
  assert.equal(read(qrImage('03001234567', 'M')).text, '03001234567');
  assert.match(item(read(qrImage('03001234567', 'M')), 'Encoding'), /^numeric/);
  assert.match(item(read(qrImage('HELLO WORLD', 'Q')), 'Encoding'), /^alphanumeric/);
  assert.equal(read(qrImage('سلام، کیا حال ہے؟', 'M')).text, 'سلام، کیا حال ہے؟');
});

test('reads turned, tilted, mirrored, low-contrast, light-on-dark and damaged codes', () => {
  const url = 'https://example.com/menu?table=7';
  // Large codes: 2,953 bytes fill version 40-L (the standard's largest); 1,200 bytes at level L need version 25.
  const big = 'abcdefghijklmnopqrstuvwxyz'.repeat(114).slice(0, 2953);
  assert.equal(read(qrImage(big, 'L', { scale: 2 })).text, big);
  assert.equal(item(read(qrImage(big.slice(0, 1200), 'L', { scale: 2, rotate: 10, pad: 1.3 })), 'QR version'), '25 (117 × 117 modules)');
  assert.equal(read(qrImage(url, 'Q', { rotate: 20, pad: 1.4 })).text, url);
  assert.equal(read(qrImage(url, 'Q', { rotate: 90 })).text, url);
  assert.equal(read(qrImage(url, 'M', { persp: 0.25, pad: 1.4 })).text, url);           // version 3, with an alignment pattern
  assert.equal(read(qrImage('short', 'M', { persp: 0.3, pad: 1.4 })).text, 'short');     // version 1, no alignment pattern
  const m = read(qrImage(url, 'L', { mirror: true }));
  assert.equal(m.text, url); assert.match(item(m, 'Encoding'), /mirrored/);
  assert.equal(read(qrImage(url, 'M', { dark: [70, 60, 90], light: [190, 180, 160] })).text, url);
  const inv = read(qrImage(url, 'M', { dark: [255, 255, 255], light: [20, 20, 20] }));
  assert.equal(inv.text, url); assert.match(item(inv, 'Encoding'), /light on dark/);
  // 18 modules flipped in the data area of a 2-H code (rows 10-12, columns 9-14): repaired by error correction.
  const flip = []; for (let y = 10; y <= 12; y++) for (let x = 9; x <= 14; x++) flip.push(y * 25 + x);
  const d = read(qrImage('Damaged but fine', 'H', { flip }));
  assert.equal(d.text, 'Damaged but fine');
  assert.match(item(d, 'Damage repaired'), /^[1-9]\d* codewords? fixed$/);
});

test('links are shown as text with warnings; Wi-Fi and payment codes are explained', () => {
  const a = read(qrImage('http://user@xn--pypal-4ve.com/login', 'M'));
  assert.equal(item(a, 'Contains'), 'Web link');
  assert.equal(item(a, 'Link goes to'), 'xn--pypal-4ve.com');
  assert.match(item(a, 'Be careful'), /not encrypted \(http/);
  assert.match(item(a, 'Be careful'), /real site is the part after the @/);
  assert.match(item(a, 'Be careful'), /look-alike/);
  assert.match(item(read(qrImage('https://bit.ly/3abcd', 'M')), 'Be careful'), /shortened link/);
  assert.equal(item(read(qrImage('https://example.com', 'M')), 'Be careful'), undefined);
  const w = read(qrImage('WIFI:T:WPA;S:Cafe\\;Net;P:pa55word;;', 'M'));
  assert.deepEqual([item(w, 'Contains'), item(w, 'Network name'), item(w, 'Security'), item(w, 'Password')], ['Wi-Fi network', 'Cafe;Net', 'WPA', 'pa55word']);
  // CRC-16/CCITT-FALSE check value from the CRC catalogue: "123456789" -> 0x29B1.
  assert.equal(app.crc16('123456789'), 0x29B1);
  // A Raast-style EMVCo payment code; its checksum 09BD was worked out with Python's binascii.crc_hqx(start 0xFFFF).
  const pay = '00020101021226260010pk.example0108ACME00015204581253035865406150.005802PK5910CHAI KHANA6006LAHORE6304';
  const p = app.describe(pay + '09BD');
  assert.deepEqual(p.items.map(i => i.value), ['CHAI KHANA, LAHORE', 'Rs 150.00', 'Correct']);
  assert.equal(app.describe(pay + '09BE').items[2].value, 'Does not match (the code is damaged or was changed)');
  // Invisible direction marks are shown and warned about.
  const h = read(qrImage('abc\u202Etxt.exe', 'M'), { show: 'text' });
  assert.equal(h.text, 'abc[U+202E]txt.exe');
  assert.match(item(h, 'Be careful'), /invisible or direction-changing/);
  assert.equal(item(h, 'QR version'), undefined);
});

test('kanji segments decode as in the standard\'s worked example', () => {
  // Mode 1000, count 2, then 0x0D9F and 0x1AAA: Shift JIS 935F and E4AA, the characters 点茗.
  const bits = '1000' + '00000010' + (0x0D9F).toString(2).padStart(13, '0') + (0x1AAA).toString(2).padStart(13, '0') + '0000';
  const bytes = []; for (let i = 0; i < bits.length; i += 8) bytes.push(parseInt(bits.slice(i, i + 8).padEnd(8, '0'), 2));
  assert.equal(app.parseData(bytes, 1).text, '点茗');
});

test('no picture, a picture with no code, and bad input get a friendly message', () => {
  const none = app.spec.compute({ img: '', show: 'text', invisible: true });
  assert.equal(item(none, 'QR code'), 'Choose a photo or screenshot above');
  assert.throws(() => read(L.imageNew(300, 200, [255, 255, 255, 255])), /No QR code could be read in this picture/);
  assert.throws(() => read(L.imageNew(10, 10, [255, 255, 255, 255])), /only 10 × 10 pixels/);
  assert.throws(() => read({ width: 5, height: 5, data: [1, 2, 3] }), /Could not read the picture/);
  assert.throws(() => read(qrImage('x', 'M'), { show: 'everything' }), /Choose a valid what to show/);
  // Random noise is not mistaken for a code.
  const noise = L.imageNew(120, 120), rnd = L.rng(7);
  for (let i = 0; i < noise.data.length; i++) noise.data[i] = i % 4 === 3 ? 255 : Math.floor(rnd() * 256);
  assert.throws(() => read(noise), /No QR code/);
});
