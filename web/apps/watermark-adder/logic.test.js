const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { img: '', text: '© My Shop 2026', place: 'bottom-right', size: '4', opacity: '60', colour: '#ffffff', shadow: true, format: 'image/jpeg', quality: '92' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const photo = (w, h, a) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).map((_, i) => (i % 4 === 3 ? (a === undefined ? 255 : a) : 90)), name: 'flat.jpg', type: 'image/jpeg' });

test('corner placement on a 4000 × 3000 photo, worked by hand', () => {
  // size 4% of 4000 = 160 px; margin 3% of 3000 = 90 px
  assert.deepEqual(app.placement(4000, 3000, 'Ali', 'bottom-right', 4), [{ text: 'Ali', size: 160, x: 3910, y: 2910, align: 'right', baseline: 'bottom' }]);
  assert.deepEqual(app.placement(4000, 3000, 'Ali', 'top-left', 4)[0], { text: 'Ali', size: 160, x: 90, y: 90, align: 'left', baseline: 'top' });
  assert.deepEqual(app.placement(1080, 1920, 'A', 'center', 10)[0], { text: 'A', size: 108, x: 540, y: 960, align: 'center', baseline: 'middle' });
  assert.equal(app.placement(100, 100, 'A', 'top-left', 1)[0].size, 8); // never below 8 px
});

test('tiled placement covers the photo in staggered rows at 30 degrees', () => {
  // 1000 × 600, size 5% = 50 px, "ABCD": text ≈ 4 × 50 × 0.6 = 120, step across 120 + 100 = 220, down 200
  const t = app.placement(1000, 600, 'ABCD', 'tiled', 5);
  const ys = [...new Set(t.map(l => l.y))];
  assert.deepEqual(ys, [-200, 0, 200, 400, 600, 800]);
  assert.deepEqual(t.filter(l => l.y === -200).map(l => l.x), [-220, 0, 220, 440, 660, 880, 1100]);
  assert.deepEqual(t.filter(l => l.y === 0).map(l => l.x), [-110, 110, 330, 550, 770, 990, 1210]); // staggered by half a step
  assert.ok(t.every(l => l.rotate === -30));
  assert.throws(() => app.placement(4000, 4000, 'A', 'tiled', 0.05), /too small for this photo to repeat/);
});

test('a real watermark: labels carry colour, opacity and shadow; pixels stay as they were', () => {
  const r = run({ img: photo(400, 300), opacity: '50', colour: '#ff0000' });
  const l = r.image.labels[0];
  assert.deepEqual([l.x, l.y, l.size, l.color, l.opacity, l.shadow], [391, 291, 16, '#ff0000', 0.5, true]);
  assert.deepEqual(Array.from(r.image.data.slice(0, 4)), [90, 90, 90, 255]);
  assert.equal(r.image.format, 'image/jpeg');
  assert.equal(r.image.quality, 0.92);
  assert.equal(r.items[2].value, 'Bottom right, 9 pixels from the edge');
  // a see-through PNG saved as JPEG is laid on white: 90 × 0.2 + 255 × 0.8 = 222
  assert.deepEqual(Array.from(run({ img: photo(10, 10, 51) }).image.data.slice(0, 4)), [222, 222, 222, 255]);
  assert.match(run({ img: photo(100, 100), text: 'A very long shop name here', size: '10' }).note, /wider than the photo/);
});

test('bad input is refused with a friendly message', () => {
  const img = photo(100, 100);
  assert.throws(() => run({ img, text: ' ' }), /Type the watermark text/);
  assert.throws(() => run({ img, text: 'x'.repeat(61) }), /60 characters/);
  assert.throws(() => run({ img, size: '0' }), /at least 1/);
  assert.throws(() => run({ img, opacity: '150' }), /at most 100/);
  assert.throws(() => run({ img, place: 'middle' }), /Choose a valid position/);
  assert.throws(() => run({ img, colour: 'white' }), /hex code/);
});

test('no photo yet previews the size on a typical photo; Urdu text is fine', () => {
  assert.equal(run({}).items[1].value, '160 pixels tall');
  const u = run({ img: photo(200, 100), text: 'صرف بینک اکاؤنٹ کے لیے' });
  assert.equal(u.image.labels[0].text, 'صرف بینک اکاؤنٹ کے لیے');
});
