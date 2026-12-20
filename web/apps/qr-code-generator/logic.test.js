const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('HELLO WORLD at level M matches the published worked example (data and error-correction codewords)', () => {
  // Reference: the version 1-M "HELLO WORLD" example in the widely used QR tutorial (alphanumeric mode).
  const e = app.encodeData('HELLO WORLD', 'M');
  assert.equal(e.version, 1);
  assert.equal(e.mode, 'alphanumeric');
  assert.deepEqual(e.data, [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]);
  assert.deepEqual(app.rsRemainder(e.data, 10), [196, 35, 39, 119, 235, 215, 231, 226, 93, 23]);
});

test('format and version bits match the tables of the QR standard', () => {
  assert.equal(app.formatBits(app.LEVELS.L, 0), 0b111011111000100);
  assert.equal(app.formatBits(app.LEVELS.M, 0), 0b101010000010010);
  assert.equal(app.formatBits(app.LEVELS.Q, 0), 0b011010101011111);
  assert.equal(app.formatBits(app.LEVELS.H, 0), 0b001011010001001);
  assert.equal(app.versionBits(7), 0b000111110010010100);
  assert.deepEqual(app.alignPositions(7), [6, 22, 38]);
  assert.deepEqual(app.alignPositions(32), [6, 34, 60, 86, 112, 138]);
});

test('byte capacity per version matches the standard capacity table', () => {
  const cap = (v, l) => Math.floor((app.dataCodewords(v, app.LEVELS[l]) * 8 - 4 - (v <= 9 ? 8 : 16)) / 8);
  assert.deepEqual(['L', 'M', 'Q', 'H'].map(l => cap(1, l)), [17, 14, 11, 7]);
  assert.deepEqual(['L', 'M', 'Q', 'H'].map(l => cap(10, l)), [271, 213, 151, 119]);
  assert.deepEqual(['L', 'M', 'Q', 'H'].map(l => cap(40, l)), [2953, 2331, 1663, 1273]);
  // 17 bytes still fit version 1-L, 18 need version 2.
  assert.equal(app.makeQR('a'.repeat(17), 'L').version, 1);
  assert.equal(app.makeQR('a'.repeat(18), 'L').version, 2);
});

test('the symbol has finder patterns, timing lines and readable format bits', () => {
  const q = app.makeQR('https://example.com', 'Q');
  const m = q.modules, n = q.size;
  assert.equal(n, q.version * 4 + 17);
  // Top-left finder: dark ring, light ring, dark 3x3 centre.
  assert.deepEqual(m[0].slice(0, 7), [true, true, true, true, true, true, true]);
  assert.deepEqual(m[1].slice(0, 7), [true, false, false, false, false, false, true]);
  assert.deepEqual(m[3].slice(0, 7), [true, false, true, true, true, false, true]);
  // Timing pattern on row 6 alternates between the finders.
  for (let x = 8; x < n - 8; x++) assert.equal(m[6][x], x % 2 === 0);
  // Read the format bits back from beside the top-left finder and undo the mask.
  let f = 0;
  const pos = [[8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8], [7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8]];
  pos.forEach(([x, y], i) => { if (m[y][x]) f |= 1 << i; });
  assert.equal(f, app.formatBits(app.LEVELS.Q, q.mask));
  assert.equal(m[n - 8][8], true, 'the dark module');
});

test('Wi-Fi text follows the WIFI: format and escapes special characters', () => {
  assert.equal(app.wifiText('Home', 'secret123', 'WPA', false), 'WIFI:T:WPA;S:Home;P:secret123;;');
  assert.equal(app.wifiText('My;Net', 'a"b\\c:d,e', 'WPA', true), 'WIFI:T:WPA;S:My\\;Net;P:a\\"b\\\\c\\:d\\,e;H:true;;');
  assert.equal(app.wifiText('Cafe', '', 'nopass', false), 'WIFI:T:nopass;S:Cafe;;');
  const r = app.spec.compute({ kind: 'wifi', ssid: 'Home', password: 'secret123', security: 'WPA', level: 'M', output: 'content' });
  assert.equal(r.text, 'WIFI:T:WPA;S:Home;P:secret123;;');
  assert.equal(r.items[1].value, 'WIFI:T:WPA;S:Home;P:••••••;;', 'the password is masked on the page');
});

test('links get https:// added, phones become tel: links, SVG has a white quiet zone', () => {
  const r = app.spec.compute({ kind: 'url', content: ' example.com ', level: 'M', output: 'svg' });
  assert.equal(r.items[1].value, 'https://example.com');
  assert.match(r.items[0].value, /^Version 2: 25 × 25 modules \(33 with the white border\)$/);
  assert.match(r.text, /^<svg xmlns="http:\/\/www.w3.org\/2000\/svg" viewBox="0 0 33 33"/);
  assert.match(r.text, /<rect width="33" height="33" fill="#fff"\/>/);
  assert.equal(r.filename, 'qr-code.svg');
  const p = app.spec.compute({ kind: 'phone', content: '+92 300 123-4567', level: 'L', output: 'content' });
  assert.equal(p.text, 'tel:+923001234567');
  const b = app.spec.compute({ kind: 'text', content: 'Hi', level: 'L', output: 'blocks' });
  assert.equal(b.text.split('\n').length, Math.ceil((21 + 8) / 2));
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute({ kind: 'url', content: '   ', level: 'M', output: 'svg' }), /Type the link/);
  assert.throws(() => app.spec.compute({ kind: 'url', content: 'javascript:alert(1)', level: 'M', output: 'svg' }), /not a web link/);
  assert.throws(() => app.spec.compute({ kind: 'wifi', ssid: 'Home', password: 'short', security: 'WPA', level: 'M', output: 'svg' }), /8 to 63/);
  assert.throws(() => app.spec.compute({ kind: 'text', content: 'x'.repeat(1274), level: 'H', output: 'svg' }), /most is 1,273 bytes/);
  assert.throws(() => app.spec.compute({ kind: 'phone', content: '12ab', level: 'M', output: 'svg' }), /4 to 15 digits/);
  assert.throws(() => app.spec.compute({ kind: 'url', content: 'example.com', level: 'Z', output: 'svg' }), /Choose a valid error correction/);
});

test('the preview is an svg result for the runtime to show as an image, not a style rule added to the page', () => {
  const r = app.spec.compute({ kind: 'url', content: 'https://example.com', level: 'M', output: 'blocks' });
  assert.ok(r.svg.startsWith('<svg xmlns="http://www.w3.org/2000/svg"'));
  assert.equal(r.svgDownload, false); // the print file comes from the SVG output instead
  // version 2 here: 25 modules + 8 border = 33, scale floor(264 / 33) = 8 → 264 px wide
  assert.match(r.svg, /width="264"/);
});
