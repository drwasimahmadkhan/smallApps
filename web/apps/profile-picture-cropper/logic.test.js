const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { img: '', size: '512', zoom: '100', focusX: '50', focusY: '50', ring: '0', ringColour: '#3554d1', back: 'clear', backColour: '#ffffff' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const solid = (w, h, rgba) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).map((_, i) => rgba[i % 4]), name: 'me.jpg', type: 'image/jpeg' });
const px = (im, x, y) => Array.from(im.data.slice((y * im.width + x) * 4, (y * im.width + x) * 4 + 4));

test('circle mask on a 10 px red square: centre solid, corner clear, edge pixel partly covered', () => {
  const m = app.roundMask(solid(10, 10, [255, 0, 0, 255]), 0, [0, 0, 0], [0, 0, 0, 0]);
  assert.deepEqual(px(m, 5, 5), [255, 0, 0, 255]);
  // corner pixel: its nearest sample (0.875, 0.875) is 5.83 from the centre (5, 5), beyond the radius 5
  assert.deepEqual(px(m, 0, 0), [0, 0, 0, 0]);
  // pixel (0, 2): of its 16 sample points, 5 lie within radius 5 (worked by hand), so alpha = 255 × 5 / 16 = 79.7 → 80
  assert.deepEqual(px(m, 0, 2), [255, 0, 0, 80]);
  // pixel (0, 4): all 16 points are inside (the farthest is 4.95 away)
  assert.deepEqual(px(m, 0, 4), [255, 0, 0, 255]);
});

test('a ring and a coloured square behind the circle', () => {
  // 10 px, ring 2: pixel (1, 5) centre is 3.5 from the middle, between the inner radius 3 and 5 → all ring
  const m = app.roundMask(solid(10, 10, [255, 0, 0, 255]), 2, [0, 0, 255], [255, 255, 255, 255]);
  assert.deepEqual(px(m, 1, 5), [0, 0, 255, 255]);
  assert.deepEqual(px(m, 5, 5), [255, 0, 0, 255]);
  assert.deepEqual(px(m, 0, 0), [255, 255, 255, 255]);   // corner is the square colour
});

test('a real avatar: square crop placed by focus and zoom, PNG with clear corners', () => {
  // 400 × 200 photo: left half black, right half white. Focus 100 puts the 200 × 200 circle on the right half.
  const img = solid(400, 200, [255, 255, 255, 255]);
  for (let y = 0; y < 200; y++) for (let x = 0; x < 200; x++) img.data.set([0, 0, 0, 255], (y * 400 + x) * 4);
  const r = run({ img, size: '128', focusX: '100' });
  assert.equal(r.image.format, 'image/png');
  assert.equal(r.image.width, 128);
  assert.deepEqual(px(r.image, 64, 64), [255, 255, 255, 255]);
  assert.deepEqual(px(r.image, 0, 0), [0, 0, 0, 0]);
  assert.equal(r.items[1].value, '200 × 200 from left 200, top 0');
  // zoom 200 at the centre: 100 × 100 from (150, 50), enlarged to 128, with a note
  const z = run({ img, size: '128', zoom: '200' });
  assert.equal(z.items[1].value, '100 × 100 from left 150, top 50');
  assert.match(z.note, /only 100 pixels wide/);
  assert.equal(run({ img, size: '128', back: 'colour' }).image.format, 'image/jpeg');
});

test('bad input is refused with a friendly message', () => {
  const img = solid(300, 300, [0, 0, 0, 255]);
  assert.throws(() => run({ img, size: '64' }), /at least 128/);
  assert.throws(() => run({ img, size: '5000' }), /at most 2048/);
  assert.throws(() => run({ img, ring: '200' }), /at most 128/);    // a quarter of 512
  assert.throws(() => run({ img, zoom: 'close' }), /Enter a valid number for zoom/);
  assert.throws(() => run({ img, back: 'blur' }), /Choose a valid background/);
});

test('no photo yet gives guidance', () => {
  assert.equal(run({}).items[1].value, '512 × 512 pixels');
});
