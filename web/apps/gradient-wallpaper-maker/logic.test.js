const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { screen: 'custom', width: '16', height: '16', kind: 'linear', angle: '90', c1: '#000000', c2: '#ffffff', useC3: false, c3: '#00b4db', dither: false };
const run = o => app.spec.compute(Object.assign({}, base, o));
const red = (im, x, y) => im.data[(y * im.width + x) * 4];

test('linear position follows CSS: 90° runs left to right over the whole width', () => {
  // 2 × 1 at 90°: line length 2; pixel centres 0.5 and 1.5 → (−0.5) / 2 + 0.5 = 0.25 and 0.75
  assert.equal(app.position('linear', 2, 1, 90, 0, 0), 0.25);
  assert.equal(app.position('linear', 2, 1, 90, 1, 0), 0.75);
  // 0° points up: the top row is the end (near 1), the bottom row the start
  assert.equal(app.position('linear', 1, 2, 0, 0, 0), 0.75);
  // 45° on a 2 × 2: the line is 2 sin 45° + 2 cos 45° = 2.828 long; the top-right pixel centre is
  // (0.5, −0.5) from the middle, 0.5 × 0.707 + 0.5 × 0.707 = 0.707 along it → 0.707 / 2.828 + 0.5 = 0.75
  assert.ok(Math.abs(app.position('linear', 2, 2, 45, 1, 0) - 0.75) < 1e-12);
  // radial: the centre is 0, a corner pixel's centre of a 2 × 2 is √0.5 / √2 = 0.5 of the way
  assert.equal(app.position('radial', 2, 2, 0, 0, 0), 0.5);
});

test('colours mix evenly between stops', () => {
  assert.deepEqual(app.colourAt([[0, 0, 0], [255, 255, 255]], 0.25), [63.75, 63.75, 63.75]);
  // three stops: t = 0.75 is halfway between the 2nd and 3rd
  assert.deepEqual(app.colourAt([[0, 0, 0], [100, 0, 0], [200, 50, 0]], 0.75), [150, 25, 0]);
  assert.deepEqual(app.colourAt([[0, 0, 0], [255, 0, 0]], 2), [255, 0, 0]); // clamped
});

test('a 4 × 1 black-to-white wallpaper without dither, by hand', () => {
  // positions 0.125, 0.375, 0.625, 0.875 × 255 = 31.875, 95.625, 159.375, 223.125 → rounded 32, 96, 159, 223
  const im = app.draw(4, 1, 'linear', 90, [[0, 0, 0], [255, 255, 255]], false);
  assert.deepEqual([0, 1, 2, 3].map(x => red(im, x, 0)), [32, 96, 159, 223]);
  assert.equal(im.data[3], 255);
});

test('dither turns a flat 100.5 into an even mix of 100 and 101', () => {
  // both stops at 100.5, so every pixel of the 4 × 4 area is exactly 100.5 before rounding;
  // the Bayer thresholds 0.5/16 … 15.5/16 send the 8 below one half up to 101
  const im = app.draw(4, 4, 'linear', 90, [[100.5, 100.5, 100.5], [100.5, 100.5, 100.5]], true);
  const vals = []; for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) vals.push(red(im, x, y));
  assert.equal(vals.filter(v => v === 101).length, 8);
  assert.equal(vals.filter(v => v === 100).length, 8);
  assert.equal(vals.reduce((a, b) => a + b, 0) / 16, 100.5);
});

test('screens, CSS and a full result', () => {
  const r = run({ screen: '1920x1080', angle: '135', c1: '#ff0000', c2: '#0000ff' });
  assert.equal(r.image.width, 1920); assert.equal(r.image.height, 1080);
  assert.equal(r.text, 'background: linear-gradient(135deg, #ff0000, #0000ff);');
  assert.equal(r.image.filename, 'gradient-wallpaper-1920x1080');
  assert.equal(run({ kind: 'radial', useC3: true }).text, 'background: radial-gradient(circle farthest-corner, #000000, #ffffff, #00b4db);');
  assert.equal(run({}).items[0].value, '16 × 16 pixels (square)');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ width: '10' }), /at least 16/);
  assert.throws(() => run({ width: '8000' }), /at most 7680/);
  assert.throws(() => run({ width: '7680', height: '7680' }), /59\.0 megapixels/);
  assert.throws(() => run({ angle: 'diagonal' }), /Enter a valid number for angle/);
  assert.throws(() => run({ c2: 'sky' }), /Enter the middle colour as a hex code/);
  assert.throws(() => run({ screen: '800x600' }), /Choose a valid screen/);
});

test('the fast drawing loop agrees with position() and colourAt() pixel by pixel', () => {
  const stops = [[10, 200, 30], [250, 20, 90], [0, 0, 255]];
  for (const [kind, angle] of [['linear', 160], ['linear', -45], ['radial', 0]]) {
    const im = app.draw(7, 5, kind, angle, stops, false);
    for (let y = 0; y < 5; y++) for (let x = 0; x < 7; x++) {
      const c = app.colourAt(stops, app.position(kind, 7, 5, angle, x, y)).map(v => Math.floor(v + 0.5));
      assert.deepEqual(Array.from(im.data.slice((y * 7 + x) * 4, (y * 7 + x) * 4 + 3)), c, `${kind} ${x},${y}`);
    }
  }
});
