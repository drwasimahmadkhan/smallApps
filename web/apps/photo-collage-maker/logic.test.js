const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { size: 'square', grid: 'auto', fit: 'fill', gap: '12', background: '#ffffff', format: 'image/png' };
for (let i = 1; i <= 9; i++) base['p' + i] = '';
const run = o => app.spec.compute(Object.assign({}, base, o));
const solid = (w, h, rgba) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).map((_, i) => rgba[i % 4]), name: 'p.jpg', type: 'image/jpeg' });
const px = (im, x, y) => Array.from(im.data.slice((y * im.width + x) * 4, (y * im.width + x) * 4 + 4));
const RED = [220, 0, 0, 255], BLUE = [0, 0, 220, 255], WHITE = [255, 255, 255, 255];

test('box edges tile the side exactly, with equal gaps', () => {
  // 1080 with 2 boxes and 10 px gaps: 1080 − 3 × 10 = 1050, so 525 each, at 10 and 10 + 525 + 10 = 545
  assert.deepEqual(app.edges(1080, 2, 10), [{ start: 10, size: 525 }, { start: 545, size: 525 }]);
  // 100 into 3 with no gap: 33, 33, 34 (the spare pixel goes to the last box)
  assert.deepEqual(app.edges(100, 3, 0).map(e => e.size), [33, 33, 34]);
  // 2 × 2 on 1080 with 12 px: (1080 − 36) / 2 = 522; boxes start at 12 and 546
  const b = app.boxes(1080, 1080, 2, 2, 12);
  assert.deepEqual(b[3], { x: 546, y: 546, w: 522, h: 522 });
  assert.throws(() => app.boxes(100, 100, 3, 3, 30), /spacing is too wide/);
});

test('automatic grid: fewest empty boxes, then the squarest boxes', () => {
  // Portrait 1080 × 1350 with 2 photos: stacked boxes 1080 × 675 are squarer than 540 × 1350 side by side
  assert.deepEqual(app.autoGrid(2, 1080, 1350), { cols: 1, rows: 2 });
  // Landscape with 5 photos: 3 × 2 (boxes 640 × 540) beats 2 × 3 (960 × 360)
  assert.deepEqual(app.autoGrid(5, 1920, 1080), { cols: 3, rows: 2 });
  // Story 1080 × 1920 with 6: 2 × 3 (540 × 640) beats 3 × 2 (360 × 960)
  assert.deepEqual(app.autoGrid(6, 1080, 1920), { cols: 2, rows: 3 });
  assert.deepEqual(app.autoGrid(4, 1080, 1080), { cols: 2, rows: 2 });
  assert.deepEqual(app.autoGrid(7, 1080, 1080), { cols: 3, rows: 3 });
});

test('two photos side by side, filling their boxes, gaps in the background colour', () => {
  // Square 1080, 2 photos → 2 × 1. Boxes 522 × 1056 at x 12 and 546.
  const r = run({ p1: solid(100, 100, RED), p2: solid(100, 100, BLUE) });
  assert.deepEqual([r.image.width, r.image.height], [1080, 1080]);
  assert.deepEqual(px(r.image, 5, 500), WHITE);      // outer margin
  assert.deepEqual(px(r.image, 12, 500), RED);
  assert.deepEqual(px(r.image, 533, 500), RED);      // last column of box 1 (12 + 522 − 1)
  assert.deepEqual(px(r.image, 540, 500), WHITE);    // gap
  assert.deepEqual(px(r.image, 546, 500), BLUE);
  assert.deepEqual(px(r.image, 1075, 500), WHITE);
  // A square photo in a 522 × 1056 box keeps round(100 × 522 / 1056) = 49 of its 100 columns: 49%
  assert.deepEqual(r.table.rows[0].slice(3), ['522 × 1056 at 12, 12', '49%']);
  assert.match(r.note, /enlarged/);
});

test('fit mode centres the whole photo; JPEG takes the background colour; empty boxes noted', () => {
  // 200 × 100 photo in a 522 × 1056 box: 522 × 261, top at 12 + floor((1056 − 261) / 2) = 409
  const r = run({ p1: solid(200, 100, RED), p2: solid(200, 100, BLUE), fit: 'fit', background: '#000000', format: 'image/jpeg' });
  assert.deepEqual(px(r.image, 20, 408), [0, 0, 0, 255]);
  assert.deepEqual(px(r.image, 20, 409), RED);
  assert.deepEqual(px(r.image, 20, 669), RED);         // 409 + 261 − 1
  assert.deepEqual(px(r.image, 20, 670), [0, 0, 0, 255]);
  assert.equal(r.table.rows[0][4], '100%');
  const e = run({ p1: solid(50, 50, RED), grid: '2x2' });
  assert.match(e.note, /3 boxes are empty/);
  assert.equal(e.items[2].value, '1 of 4 boxes');
  // Photo slot 2 left empty: photo 3 goes into the second box and keeps its own number
  const s = run({ p1: solid(100, 100, RED), p3: solid(100, 100, BLUE) });
  assert.deepEqual(px(s.image, 546, 500), BLUE);
  assert.equal(s.table.rows[1][0], 3);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ p1: solid(9, 9, RED), p2: solid(9, 9, RED), p3: solid(9, 9, RED), grid: '2x1' }), /2 side by side grid has 2 boxes but you chose 3 photos/);
  assert.throws(() => run({ gap: '-1' }), /at least 0/);
  assert.throws(() => run({ gap: '4.5' }), /whole number/);
  assert.throws(() => run({ size: 'poster' }), /Choose a valid collage size/);
  assert.throws(() => run({ background: 'white' }), /hex code/);
  assert.throws(() => run({ p2: { width: 2, height: 2, data: [1, 2] } }), /photo 2/);
});
