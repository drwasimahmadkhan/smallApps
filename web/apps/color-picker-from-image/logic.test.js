const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ x: '0', y: '0', sample: '1', count: '6' }, o));
const strip = cols => ({ width: cols.length, height: 1, data: new Uint8ClampedArray(cols.flatMap(c => c.length === 4 ? c : c.concat(255))), name: 'a.png', type: 'image/png' });

test('HSL by hand: dodger blue #1e90ff is hsl(210, 100%, 56%)', () => {
  // max 255, min 30: L = 285 / 510 = 0.559; d = 0.882, S = 0.882 / (1 − |2 × 0.559 − 1|) = 1;
  // H = 60 × ((30 − 144) / 225 + 4) = 209.6 → 210
  assert.deepEqual(app.hsl([30, 144, 255]), [210, 100, 56]);
  assert.deepEqual(app.hsl([255, 0, 0]), [0, 100, 50]);
  assert.deepEqual(app.hsl([128, 128, 128]), [0, 0, 50]);
  assert.deepEqual(app.hsl([255, 0, 128]), [330, 100, 50]); // (0 − 128) / 255 % 6 = −0.502 × 60 = −30 → 330
});

test('reading a point and a 3 × 3 average', () => {
  // 3 × 3 image: all black except a white centre → the 3 × 3 average is 255 / 9 = 28.3 → 28
  const img = { width: 3, height: 3, data: new Uint8ClampedArray(36).map((_, i) => (i % 4 === 3 ? 255 : 0)) };
  img.data.set([255, 255, 255, 255], 16);
  assert.deepEqual(app.average(img, 1, 1, 1), [255, 255, 255, 255]);
  assert.deepEqual(app.average(img, 1, 1, 3), [28, 28, 28, 255]);
  // at the corner only 2 × 2 pixels exist: 255 / 4 = 63.75 → 64
  assert.deepEqual(app.average(img, 0, 0, 3), [64, 64, 64, 255]);
  const r = run({ img: Object.assign(img, { name: 'x.png' }), x: '1', y: '1' });
  assert.equal(r.items[0].value, '#ffffff');
  assert.equal(r.swatch, '#ffffff');
  assert.equal(r.items[3].value, '3 × 3 pixels');
});

test('main colours: exact when few, with their share', () => {
  const red = [255, 0, 0], blue = [0, 0, 255], green = [0, 128, 0];
  const p = app.mainColours(strip([red, red, red, red, red, red, blue, blue, blue, green]), 3);
  assert.deepEqual(p.map(c => [c.rgb, c.share]), [[red, 0.6], [blue, 0.3], [green, 0.1]]);
  // see-through pixels are left out: 2 red of 2 counted
  assert.deepEqual(app.mainColours(strip([red, [0, 0, 255, 0], red]), 2).map(c => c.share), [1]);
});

test('main colours: clusters found by median cut and k-means', () => {
  // three reds and one blue, asked for 2: median cut splits 2 / 2, then k-means moves
  // the reds together: (250 + 240 + 230) / 3 = 240, (0 + 10 + 0) / 3 = 3.3 → 3, (0 + 0 + 10) / 3 → 3
  const p = app.mainColours(strip([[250, 0, 0], [240, 10, 0], [230, 0, 10], [0, 0, 250]]), 2);
  assert.deepEqual(p.map(c => c.rgb), [[240, 3, 3], [0, 0, 250]]);
  assert.deepEqual(p.map(c => c.share), [0.75, 0.25]);
  const r = run({ img: strip([[250, 0, 0], [240, 10, 0], [230, 0, 10], [0, 0, 250]]), count: '2' });
  assert.deepEqual(r.table.rows, [['#f00303', '240, 3, 3', '75.0%'], ['#0000fa', '0, 0, 250', '25.0%']]);
  assert.equal(r.images[1].width, 160); // two 80 px swatches
});

test('bad input is refused with a friendly message', () => {
  const img = strip([[1, 2, 3], [4, 5, 6]]);
  assert.throws(() => run({ img, x: '2' }), /outside the image, which is 2 × 1 pixels/);
  assert.throws(() => run({ img, x: '-1' }), /at least 0/);
  assert.throws(() => run({ img, y: 'top' }), /Enter a valid number for the top position/);
  assert.throws(() => run({ img, count: '20' }), /at most 12/);
  assert.throws(() => run({ img, sample: '4' }), /Choose a valid sample size/);
});

test('a see-through point says so instead of inventing a colour', () => {
  const r = run({ img: strip([[9, 9, 9, 0], [9, 9, 9, 0]]) });
  assert.equal(r.items[4].value, 'fully see-through here (no colour)');
  assert.deepEqual(r.table.rows, []);
});
