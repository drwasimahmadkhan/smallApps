const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { img: '', layout: 'band', title: 'Easy Biryani in 30 Minutes', badge: 'NEW', accent: '#d62828', textColour: '#ffffff', background: '#1d3557', darken: '35' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const px = (im, x, y) => Array.from(im.data.slice((y * im.width + x) * 4, (y * im.width + x) * 4 + 4));
const solid = (w, h, rgba) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).map((_, i) => rgba[i % 4]), name: 'p.jpg', type: 'image/jpeg' });

test('the thumbnail is 1280 × 720 JPEG, the size YouTube recommends', () => {
  const r = run({});
  assert.equal(r.image.width, 1280); assert.equal(r.image.height, 720);
  assert.equal(r.image.format, 'image/jpeg');
  assert.equal(r.image.data.length, 1280 * 720 * 4);
});

test('title size follows its length; the side panel gets three quarters', () => {
  assert.equal(app.titleSize('Short title', 'band'), 120);                 // 11 characters
  assert.equal(app.titleSize('Easy Biryani in 30 Minutes', 'band'), 96);   // 26 characters
  assert.equal(app.titleSize('A'.repeat(40), 'overlay'), 76);
  assert.equal(app.titleSize('Short title', 'split'), 90);                 // 120 × 0.75
  assert.equal(app.titleSize('آسان بریانی', 'band'), 120);                 // Urdu counts letters, not bytes
});

test('band layout: photo everywhere, accent band at the bottom, title inside the band and away from the corner', () => {
  const r = run({ img: solid(1280, 720, [0, 200, 0, 255]) });
  assert.deepEqual(px(r.image, 10, 100), [0, 200, 0, 255]);                 // photo
  // band #d62828 at 230/255 = 0.902 over green (0, 200, 0): red 214 × 0.902 = 193,
  // green 40 × 0.902 + 200 × 0.098 = 55.7 → 56, blue 40 × 0.902 = 36
  assert.deepEqual(px(r.image, 10, 600), [193, 56, 36, 255]);
  const t = r.image.labels[0];
  assert.deepEqual([t.x, t.y, t.align, t.maxWidth], [48, 605, 'left', 1000]);
  assert.ok(t.x + t.maxWidth <= 1280 - 200, 'title ends before the timestamp area');
  assert.deepEqual(px(r.image, 50, 50), [214, 40, 40, 255]);              // badge at the top left
  assert.equal(r.image.labels[1].text, 'NEW');
});

test('split, overlay and plain layouts place the photo and darken it', () => {
  const s = run({ layout: 'split', img: solid(100, 100, [255, 255, 255, 255]) });
  assert.deepEqual(px(s.image, 700, 360), [255, 255, 255, 255]);          // last photo column
  assert.deepEqual(px(s.image, 704, 360), [214, 40, 40, 255]);            // panel starts at 704
  assert.match(s.note, /small \(100 × 100\)/);
  // overlay darkens white by 35%: alpha round(0.35 × 255) = 89; 255 × (1 − 89/255) = 166
  const o = run({ layout: 'overlay', badge: '', img: solid(1280, 720, [255, 255, 255, 255]) });
  assert.deepEqual(px(o.image, 640, 600), [166, 166, 166, 255]);
  assert.equal(o.image.labels.length, 1);
  assert.deepEqual(px(run({ layout: 'plain', badge: '' }).image, 640, 600), [29, 53, 87, 255]); // #1d3557
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ title: '  ' }), /Type a title/);
  assert.throws(() => run({ title: 'x'.repeat(61) }), /60 characters or fewer/);
  assert.throws(() => run({ badge: 'BRAND NEW EPISODE' }), /12 characters/);
  assert.throws(() => run({ darken: '90' }), /at most 80/);
  assert.throws(() => run({ layout: 'grid' }), /Choose a valid layout/);
  assert.throws(() => run({ accent: 'red' }), /hex code/);
});
