const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { format: 'image/jpeg', quality: '75', maxSide: '1920', colours: 'off', target: '', background: '#ffffff' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const solid = (w, h, rgba, type) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).map((_, i) => rgba[i % 4]), name: 'cnic scan.png', type: type || 'image/png', size: 900000 });

test('longest side limit keeps the shape and never enlarges', () => {
  // 4000 × 3000 limited to 1920: scale 0.48 → 1920 × 1440
  assert.deepEqual(app.limitSide(4000, 3000, 1920), { width: 1920, height: 1440 });
  // portrait 3024 × 4032 to 1280: scale 0.31746 → 960 × 1280
  assert.deepEqual(app.limitSide(3024, 4032, 1280), { width: 960, height: 1280 });
  assert.deepEqual(app.limitSide(800, 600, 1920), { width: 800, height: 600 });
  assert.deepEqual(app.limitSide(800, 600, 0), { width: 800, height: 600 });
});

test('posterize rounds each channel to evenly spaced shades', () => {
  // 8 levels: step 255 / 7 = 36.43; 200 / 36.43 = 5.49 → 5 × 36.43 = 182.1 → 182; 20 → 1 → 36; 255 stays
  const img = { width: 1, height: 1, data: new Uint8ClampedArray([200, 20, 255, 77]) };
  assert.deepEqual(Array.from(app.posterize(img, 8).data), [182, 36, 255, 77]);
  // 16 levels: step 17, so multiples of 17 are kept and 100 → 6 × 17 = 102
  assert.deepEqual(Array.from(app.posterize({ width: 1, height: 1, data: new Uint8ClampedArray([34, 100, 0, 255]) }, 16).data), [34, 102, 0, 255]);
});

test('a target size suggests a side that holds about 2 bits per pixel', () => {
  // 200 KB = 1,638,400 bits → 819,200 pixels; a 4000 × 3000 photo needs scale √(819200 / 12e6) = 0.26128 → side 1045
  const s = app.suggestForTarget(4000, 3000, 200);
  assert.equal(s.maxSide, 1045);
  assert.equal(s.quality, 75);
  assert.equal(app.suggestForTarget(640, 480, 200).maxSide, 0); // already few enough pixels
  const r = run({ img: solid(400, 300, [10, 20, 30, 255], 'image/jpeg'), target: '20', maxSide: '' });
  // 20 KB → 81,920 pixels; scale √(81920 / 120000) = 0.8262 → side 330, so 330 × 248
  assert.equal(r.image.width, 330); assert.equal(r.image.height, 248);
  assert.match(r.note, /about 20 KB the longest side is limited to 330 pixels and quality to 75/);
});

test('a real compression: size, quality, transparency and the original size for comparison', () => {
  const img = solid(4, 2, [0, 0, 0, 0]);
  const r = run({ img, maxSide: '', quality: '60', background: '#00ff00' });
  assert.equal(r.image.format, 'image/jpeg');
  assert.equal(r.image.quality, 0.6);
  assert.deepEqual(Array.from(r.image.data.slice(0, 4)), [0, 255, 0, 255]); // transparent → background
  assert.equal(r.image.originalBytes, 900000);
  assert.equal(r.image.filename, 'cnic scan-compressed');
  assert.equal(r.items[2].value, 'JPEG, quality 60');
  const p = run({ img: solid(2, 1, [200, 20, 255, 255]), format: 'image/png', colours: '8', maxSide: '' });
  assert.deepEqual(Array.from(p.image.data.slice(0, 4)), [182, 36, 255, 255]);
  assert.equal(p.items[2].value, 'PNG, 8 shades per channel');
});

test('bad input is refused with a friendly message', () => {
  const img = solid(10, 10, [0, 0, 0, 255]);
  assert.throws(() => run({ img, quality: '101' }), /at most 100/);
  assert.throws(() => run({ img, maxSide: 'big' }), /Enter a valid number for the longest side/);
  assert.throws(() => run({ img, maxSide: '4' }), /at least 16/);
  assert.throws(() => run({ img, target: '-5' }), /at least 5/);
  assert.throws(() => run({ img, format: 'image/gif' }), /Choose a valid file type/);
  assert.throws(() => run({ img, background: 'white' }), /hex code/);
});

test('no image yet gives guidance', () => {
  assert.equal(run({ img: '' }).items[0].value, 'Choose a photo above to compress it');
});
