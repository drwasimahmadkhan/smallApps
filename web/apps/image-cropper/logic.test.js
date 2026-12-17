const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { ratio: '1:1', customW: '5', customH: '7', focusX: '50', focusY: '50', zoom: '100', outWidth: '', format: 'same', quality: '92' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const box = (sw, sh, o) => { const b = app.cropBox(sw, sh, Object.assign({}, base, o)); return [b.x, b.y, b.width, b.height]; };

test('crop boxes for common shapes, worked out by hand', () => {
  assert.deepEqual(box(4000, 3000, {}), [500, 0, 3000, 3000]);                       // centred square
  assert.deepEqual(box(4000, 3000, { ratio: '16:9' }), [0, 375, 4000, 2250]);           // 4000 × 9 / 16 = 2250; (3000 − 2250) / 2
  assert.deepEqual(box(3000, 4000, { ratio: '9:16' }), [375, 0, 2250, 4000]);
  assert.deepEqual(box(4000, 3000, { ratio: '4:5' }), [800, 0, 2400, 3000]);            // 3000 × 4 / 5 = 2400
  // passport 35:45 from 3000 × 4000: width 3000 → height 3857.1 → 3857, centred y = 71.5 → 72
  assert.deepEqual(box(3000, 4000, { ratio: '35:45' }), [0, 72, 3000, 3857]);
});

test('focus moves the box, zoom shrinks it', () => {
  assert.deepEqual(box(4000, 3000, { focusX: '0' }), [0, 0, 3000, 3000]);
  assert.deepEqual(box(4000, 3000, { focusX: '100' }), [1000, 0, 3000, 3000]);
  // zoom 200: 1500 × 1500, centred: (4000 − 1500) / 2 = 1250, (3000 − 1500) / 2 = 750
  assert.deepEqual(box(4000, 3000, { zoom: '200' }), [1250, 750, 1500, 1500]);
  // custom 5:7 from 1000 × 1000: 714.3 → 714 wide
  assert.deepEqual(box(1000, 1000, { ratio: 'custom' }), [143, 0, 714, 1000]);
});

test('a real crop copies the right pixels and can resize to an exact width', () => {
  // 4 × 2 image, red channel = column number × 10: a centred square takes columns 1-2
  const img = { width: 4, height: 2, data: new Uint8ClampedArray(32), name: 'cat.jpg', type: 'image/jpeg', size: 10 };
  for (let y = 0; y < 2; y++) for (let x = 0; x < 4; x++) img.data.set([x * 10, 0, 0, 255], (y * 4 + x) * 4);
  const r = run({ img });
  assert.deepEqual([0, 1, 2, 3].map(i => r.image.data[i * 4]), [10, 20, 10, 20]);
  assert.equal(r.image.format, 'image/jpeg');
  assert.equal(r.items[1].value, '2 × 2 from left 1, top 0');
  assert.equal(r.items[3].value, '50.0% of the photo');
  const big = run({ img, outWidth: '4' });
  assert.equal(big.image.width, 4); assert.equal(big.image.height, 4);
  assert.match(big.note, /enlarged/);
});

test('bad input is refused with a friendly message', () => {
  const img = { width: 4, height: 2, data: new Uint8ClampedArray(32), name: 'a.png', type: 'image/png' };
  assert.throws(() => run({ img, focusX: '150' }), /at most 100/);
  assert.throws(() => run({ img, zoom: '50' }), /at least 100/);
  assert.throws(() => run({ img, ratio: 'custom', customW: '0' }), /greater than 0/);
  assert.throws(() => run({ img, ratio: 'custom', customW: '1000', customH: '1' }), /too extreme/);
  assert.throws(() => run({ img, outWidth: 'wide' }), /Enter a valid number for output width/);
  assert.throws(() => run({ img, ratio: '5:3' }), /Choose a valid shape/);
});

test('no image yet shows the box for a typical phone photo', () => {
  assert.equal(run({ img: '', ratio: '16:9' }).items[1].value, '4,000 × 2,250 pixels at 0, 375');
});
