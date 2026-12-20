const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { img: '', cols: '80', set: 'simple', invert: false, aspect: '0.5', contrast: '0' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const greys = (w, h, f) => { const d = new Uint8ClampedArray(w * h * 4); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const g = f(x, y); d.set([g, g, g, 255], (y * w + x) * 4); } return { width: w, height: h, data: d, name: 'logo.png', type: 'image/png' }; };

test('lightness to character on the simple ramp " .:-=+*#%@"', () => {
  const s = app.SETS.simple.chars;
  assert.equal(app.charFor(0, s, false), '@');     // black → densest
  assert.equal(app.charFor(255, s, false), ' ');   // white → space
  assert.equal(app.charFor(128, s, false), '=');   // ink (1 − 128/255) × 9 = 4.48 → 4 → "="
  assert.equal(app.charFor(0, s, true), ' ');      // inverted for dark screens
  // Rec. 601: pure green is 0.587 × 255 = 149.7; half-transparent black on white is 127.5
  assert.ok(Math.abs(app.lightness(0, 255, 0, 255) - 149.685) < 1e-9);
  assert.equal(app.lightness(0, 0, 0, 127.5), 127.5);
});

test('rows halve the height for tall characters', () => {
  assert.equal(app.rowsFor(400, 300, 80, 0.5), 30);  // 300 / 400 × 80 × 0.5
  assert.equal(app.rowsFor(100, 100, 40, 0.5), 20);
  assert.equal(app.rowsFor(1000, 10, 20, 0.5), 1);   // never zero rows
});

test('a 40 × 40 image, black left half and white right half, at 20 columns', () => {
  const img = greys(40, 40, x => (x < 20 ? 0 : 255));
  const r = run({ img, cols: '20' });
  const lines = r.text.split('\n');
  assert.equal(lines.length, 10);                        // 40 / 40 × 20 × 0.5
  assert.equal(lines[0], '@'.repeat(10));                // trailing spaces trimmed
  assert.equal(r.items[0].value, '20 × 10 characters');
  assert.equal(r.filename, 'logo-ascii.txt');
  const inv = run({ img, cols: '20', invert: true, set: 'blocks' });
  assert.equal(inv.text.split('\n')[0], ' '.repeat(10) + '█'.repeat(10));
});

test('contrast boost stretches a flat image to the full range', () => {
  // greys 100 and 150 only: without boost 100 → ink 0.608 × 9 = 5.5 → 5 "+", 150 → 3.7 → 4 "="
  const img = greys(40, 20, x => (x < 20 ? 100 : 150));
  assert.equal(run({ img, cols: '20' }).text.split('\n')[0], '+'.repeat(10) + '='.repeat(10));
  // full boost: 100 → 0 ("@"), 150 → 255 (space, trimmed)
  assert.equal(run({ img, cols: '20', contrast: '100' }).text.split('\n')[0], '@'.repeat(10));
});

test('bad input is refused with a friendly message', () => {
  const img = greys(4, 4, () => 0);
  assert.throws(() => run({ img, cols: '10' }), /at least 20/);
  assert.throws(() => run({ img, cols: '500' }), /at most 300/);
  assert.throws(() => run({ img, cols: 'wide' }), /Enter a valid number for width/);
  assert.throws(() => run({ img, aspect: '2' }), /at most 1/);
  assert.throws(() => run({ img, set: 'emoji' }), /Choose a valid character set/);
});

test('no image yet shows a sample disc; tiny images do not get more columns than useful', () => {
  const s = run({});
  assert.match(s.text, /@/);
  assert.equal(s.items[1].value, '40 × 20 characters');
  assert.equal(run({ img: greys(5, 5, () => 0), cols: '80' }).items[0].value, '20 × 10 characters'); // 5 px × 4 = 20 columns
});

test('a very tall image keeps its shape by using fewer columns', () => {
  // 100 × 2000 at 80 columns would need 2000 / 100 × 80 × 0.5 = 800 rows; capped at 300 rows → 80 × 300 / 800 = 30 columns
  const r = run({ img: greys(100, 2000, () => 0), cols: '80' });
  assert.equal(r.items[0].value, '30 × 300 characters');
});
