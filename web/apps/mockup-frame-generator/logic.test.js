const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { img: '', device: 'phone', width: '400', frameColour: '#1c1c1e', url: 'myshop.pk', back: 'clear', backColour: '#ffffff', padding: '8', format: 'image/png' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const solid = (w, h, rgba) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).map((_, i) => rgba[i % 4]), name: 'shot.png', type: 'image/png' });
const px = (im, x, y) => Array.from(im.data.slice((y * im.width + x) * 4, (y * im.width + x) * 4 + 4));
const GREEN = [0, 200, 0, 255], FRAME = [28, 28, 30, 255];

test('smooth edges: how much of a pixel a rounded box covers', () => {
  assert.equal(app.coverage(5, 5, 0, 0, 10, 10, 0), 1);       // well inside
  assert.equal(app.coverage(10, 5, 0, 0, 10, 10, 0), 0.5);    // pixel centre on the right edge: half
  assert.equal(app.coverage(11, 5, 0, 0, 10, 10, 0), 0);      // a pixel beyond the edge
  // 10 × 10 with radius 5 is a circle: the corner pixel's centre (0.5, 0.5) is 6.36 from the middle, 1.36 outside
  assert.equal(app.coverage(0.5, 0.5, 0, 0, 10, 10, 5), 0);
});

test('phone frame geometry, portrait and landscape', () => {
  // Screen 400 × 800: shorter side 400, bezel round(0.045 × 400) = 18, screen radius 40, body radius 58
  const f = app.frame('phone', 400, 800);
  assert.deepEqual([f.w, f.h, f.body.r], [436, 836, 58]);
  assert.deepEqual(f.screen, { x: 18, y: 18, w: 400, h: 800, r: 40 });
  // camera pill 112 × 30 (0.28 and 0.075 of 400), 10 px below the screen top, centred: x = 18 + 144
  assert.deepEqual(f.parts[0], { kind: 'island', x: 162, y: 28, w: 112, h: 30, r: 15 });
  // sideways: the pill moves to the left edge and stands upright
  assert.deepEqual(app.frame('phone', 800, 400).parts[0], { kind: 'island', x: 28, y: 162, w: 30, h: 112, r: 15 });
});

test('laptop and browser frame geometry', () => {
  // Laptop, screen 400 wide: side bezel 12, top 18, bottom 20, base 12 high, base overhang 32 each side
  const l = app.frame('laptop', 400, 300);
  assert.deepEqual([l.w, l.h], [488, 338 + 12]);
  assert.deepEqual(l.screen, { x: 44, y: 18, w: 400, h: 300, r: 0 });
  // Browser, page 1000 wide: border 2, title bar 55; dots of radius 8 at x 22, 47, 72; address bar from 123, 851 wide
  const b = app.frame('browser', 1000, 600);
  assert.deepEqual([b.w, b.h, b.screen.y], [1004, 659, 57]);
  assert.deepEqual(b.parts.slice(0, 3).map(p => p.x), [22, 47, 72]);
  assert.deepEqual([b.parts[3].x, b.parts[3].y, b.parts[3].w, b.parts[3].h], [123, 13, 851, 33]);
});

test('a screenshot in a phone frame: bezel, screen, camera pill and transparent corners', () => {
  // padding round(8% of 436) = 35: mockup 506 × 906, screen at 53, 53
  const r = run({ img: solid(400, 800, GREEN) });
  assert.deepEqual([r.image.width, r.image.height], [506, 906]);
  assert.equal(r.items[1].value, '400 × 800 pixels at 53, 53');
  assert.deepEqual(px(r.image, 40, 453), FRAME);              // left bezel
  assert.deepEqual(px(r.image, 253, 453), GREEN);             // middle of the screen
  assert.deepEqual(px(r.image, 36, 36), [0, 0, 0, 0]);        // outside the rounded body corner
  assert.deepEqual(px(r.image, 253, 78), [0, 0, 0, 255]);     // camera pill (y 63 to 93)
  // browser frame with the address text, on a coloured JPEG background
  const b = run({ img: solid(1000, 600, GREEN), device: 'browser', width: '1000', back: 'colour', backColour: '#ff0000', format: 'image/jpeg' });
  assert.deepEqual(px(b.image, 2, 2), [255, 0, 0, 255]);
  assert.equal(b.image.labels[0].text, 'myshop.pk');
  assert.match(run({ img: solid(1000, 800, GREEN), width: '1000' }).note, /tablet frame may suit/);   // 1000 : 800 = 1.25
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ format: 'image/jpeg' }), /JPEG cannot be transparent/);
  assert.throws(() => run({ width: '100' }), /at least 200/);
  assert.throws(() => run({ width: 'wide' }), /valid number/);
  assert.throws(() => run({ device: 'watch' }), /Choose a valid device/);
  assert.throws(() => run({ img: solid(100, 1000, GREEN) }), /more than 4 times longer/);
  assert.throws(() => run({ frameColour: 'black' }), /hex code/);
  assert.throws(() => run({ url: 'x'.repeat(81) }), /80 characters/);
});
