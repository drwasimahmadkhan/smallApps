const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { mode: 'fit', width: '1280', height: '1280', percent: '50', enlarge: false, format: 'same', quality: '90', background: '#ffffff' };
const run = o => app.spec.compute(Object.assign({}, base, o));
/** A w × h image whose every pixel is rgba. */
const solid = (w, h, rgba, type) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).map((_, i) => rgba[i % 4]), name: 'photo.jpg', type: type || 'image/jpeg', size: 5000 });

test('fit inside a box keeps the shape: 4000 × 3000 into 1920 × 1080 is 1440 × 1080', () => {
  // scale = min(1920 / 4000, 1080 / 3000) = min(0.48, 0.36) = 0.36 → 1440 × 1080
  assert.deepEqual(app.newSize(4000, 3000, Object.assign({}, base, { width: '1920', height: '1080' })), { width: 1440, height: 1080, note: '' });
  // portrait 3000 × 4000 into 1280 × 1280: scale 0.32 → 960 × 1280
  const s = app.newSize(3000, 4000, base);
  assert.equal(s.width, 960); assert.equal(s.height, 1280);
});

test('width, height and percentage modes round to whole pixels', () => {
  // width 800 of 4000 × 3000 → height 3000 × 800 / 4000 = 600
  assert.equal(app.newSize(4000, 3000, Object.assign({}, base, { mode: 'width', width: '800' })).height, 600);
  // height 500 of 1366 × 768 → width 1366 × 500 / 768 = 889.32 → 889
  assert.equal(app.newSize(1366, 768, Object.assign({}, base, { mode: 'height', height: '500' })).width, 889);
  // 25% of 1366 × 768 → 341.5 → 342 and 192
  const p = app.newSize(1366, 768, Object.assign({}, base, { mode: 'percent', percent: '25' }));
  assert.deepEqual([p.width, p.height], [342, 192]);
  // exact 100 × 100 from 4:3 warns about stretching
  assert.match(app.newSize(400, 300, Object.assign({}, base, { mode: 'exact', width: '100', height: '100' })).note, /stretched or squashed/);
});

test('small images are not enlarged unless allowed', () => {
  const s = app.newSize(640, 480, base);
  assert.deepEqual([s.width, s.height], [640, 480]);
  assert.match(s.note, /already smaller/);
  const e = app.newSize(640, 480, Object.assign({}, base, { enlarge: true }));
  assert.deepEqual([e.width, e.height], [1280, 960]); // scale 2
  assert.match(e.note, /softer/);
});

test('a real resize: 4 × 2 grey to half size averages each 2 × 2 block', () => {
  const img = solid(4, 2, [0, 0, 0, 255]);
  // left two columns 0 and 100, right two 200 and 40 → blocks average 50 and 120
  for (let y = 0; y < 2; y++) [0, 100, 200, 40].forEach((g, x) => { const i = (y * 4 + x) * 4; img.data[i] = img.data[i + 1] = img.data[i + 2] = g; });
  const r = run({ img, mode: 'percent', percent: '50', format: 'image/png' });
  assert.equal(r.image.width, 2); assert.equal(r.image.height, 1);
  assert.deepEqual(Array.from(r.image.data), [50, 50, 50, 255, 120, 120, 120, 255]);
  assert.equal(r.image.format, 'image/png');
  assert.equal(r.items[0].value, '2 × 1 pixels');
  assert.equal(r.items[3].value, '2:1 → 2:1');
  assert.equal(r.image.filename, 'photo-2x1'); // the .jpg is dropped; the runtime adds the right extension
});

test('JPEG output puts transparent pixels on the background colour; same format follows the original', () => {
  const img = solid(2, 2, [0, 0, 0, 0], 'image/png');
  const r = run({ img, mode: 'percent', percent: '100', format: 'image/jpeg', background: '#ff0000' });
  assert.deepEqual(Array.from(r.image.data.slice(0, 4)), [255, 0, 0, 255]);
  assert.match(r.note, /4 see-through pixels get the background colour #ff0000/);
  assert.equal(app.outputFormat('same', 'image/png'), 'image/png');
  assert.equal(app.outputFormat('same', 'image/gif'), 'image/png'); // GIF cannot be saved, PNG keeps it lossless
  assert.equal(run({ img: solid(2, 2, [9, 9, 9, 255]), quality: '75' }).image.quality, 0.75);
});

test('bad input is refused with a friendly message', () => {
  const img = solid(10, 10, [0, 0, 0, 255]);
  assert.throws(() => run({ img, mode: 'width', width: 'abc' }), /Enter a valid number for width/);
  assert.throws(() => run({ img, mode: 'width', width: '0' }), /at least 1/);
  assert.throws(() => run({ img, mode: 'width', width: '12.5' }), /whole number/);
  assert.throws(() => run({ img, mode: 'percent', percent: '5000', enlarge: true }), /at most 1000/);
  assert.throws(() => run({ img: solid(2000, 10, [0, 0, 0, 255]), mode: 'percent', percent: '600', enlarge: true }), /12,000 × 60 pixels\. Keep each side to 10,000 pixels or fewer/);
  assert.throws(() => run({ img: solid(1000, 1000, [0, 0, 0, 255]), mode: 'percent', percent: '900', enlarge: true }), /81\.0 megapixels\. The limit is 40/);
  assert.throws(() => run({ img, quality: '0' }), /at least 1/);
  assert.throws(() => run({ img, mode: 'zoom' }), /Choose a valid resize mode/);
  assert.throws(() => run({ img: { width: 3, height: 3, data: new Uint8ClampedArray(4) } }), /incomplete/);
});

test('no image yet shows what a phone photo would become, not an error', () => {
  const r = run({ img: '' });
  assert.equal(r.items[1].value, '1,280 × 960 pixels'); // 4000 × 3000 fitted in 1280 × 1280
});
