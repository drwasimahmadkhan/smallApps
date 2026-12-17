const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { img: '', top: 'When the electricity comes back', bottom: 'For exactly five minutes', style: 'classic', size: '10', upper: true, format: 'image/jpeg' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const solid = (w, h, rgba) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).map((_, i) => rgba[i % 4]), name: 'cat.jpg', type: 'image/jpeg' });
const px = (im, x, y) => Array.from(im.data.slice((y * im.width + x) * 4, (y * im.width + x) * 4 + 4));

test('word wrap by estimated letter width', () => {
  // 800 px picture, 80 px text: line 736 px wide fits floor(736 / (80 × 0.62)) = 14 letters
  assert.deepEqual(app.wrap('WHEN THE ELECTRICITY COMES BACK', 80, 736), ['WHEN THE', 'ELECTRICITY', 'COMES BACK']);
  assert.deepEqual(app.wrap('ONE TWO', 80, 736), ['ONE TWO']);
  assert.deepEqual(app.wrap('A\nB', 80, 736), ['A', 'B']);                      // a typed line break is kept
});

test('text shrinks until the longest word fits', () => {
  // 20% of 800 = 160 px: "ELECTRICITY" (11 letters) needs 11 × 160 × 0.62 = 1091 px > 736.
  // 5% steps (rounded down): 152, 144, 136, 129, 122, 115, 109, 103; at 103, 11 × 103 × 0.62 = 702.5 fits
  const t = app.fitText('ELECTRICITY', 800, 20);
  assert.equal(t.size, 103);
  assert.deepEqual(t.lines, ['ELECTRICITY']);
  assert.equal(t.fits, true);
  // 10% of 800 = 80 px fits at once, in three lines
  assert.equal(app.fitText('WHEN THE ELECTRICITY COMES BACK', 800, 10).size, 80);
  // far too long: stops at the 3% floor (24 px) and says it does not fit
  const long = app.fitText('WORD '.repeat(60).trim(), 800, 10);
  assert.deepEqual([long.size, long.fits], [24, false]);
});

test('classic style: text over the picture, top and bottom, outlined', () => {
  const r = run({ img: solid(800, 600, [200, 0, 0, 255]) });
  assert.deepEqual([r.image.width, r.image.height], [800, 600]);
  const [t, b] = r.image.labels;
  // pad = 3% of 800 = 24; text centred at x 400
  assert.deepEqual([t.x, t.y, t.baseline, t.size, t.color, t.stroke], [400, 24, 'top', 80, '#ffffff', '#000000']);
  assert.equal(t.text, 'WHEN THE\nELECTRICITY\nCOMES BACK');
  assert.deepEqual([b.y, b.baseline], [576, 'bottom']);
  assert.deepEqual(px(r.image, 400, 300), [200, 0, 0, 255]);
  assert.equal(run({ img: solid(800, 600, [200, 0, 0, 255]), upper: false }).image.labels[0].text, 'When the\nelectricity\ncomes back');
});

test('caption style adds white bands sized to the text', () => {
  // "HI" at 80 px is one line of 88 px (1.1 × 80); bands are 88 + 2 × 24 = 136 px each
  const r = run({ img: solid(800, 600, [200, 0, 0, 255]), top: 'hi', bottom: 'there', style: 'bands', format: 'image/png' });
  assert.equal(r.image.height, 600 + 136 + 136);
  assert.deepEqual(px(r.image, 10, 135), [255, 255, 255, 255]);   // top band
  assert.deepEqual(px(r.image, 10, 136), [200, 0, 0, 255]);       // picture starts
  assert.deepEqual(px(r.image, 10, 735), [200, 0, 0, 255]);       // last picture row
  assert.deepEqual(px(r.image, 10, 736), [255, 255, 255, 255]);   // bottom band
  assert.deepEqual([r.image.labels[0].y, r.image.labels[1].y, r.image.labels[1].color], [24, 760, '#000000']);
  // only bottom text: no top band
  assert.equal(run({ img: solid(800, 600, [0, 0, 0, 255]), top: '', bottom: 'hi', style: 'bands' }).image.height, 736);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ top: ' ', bottom: '' }), /Type the top text/);
  assert.throws(() => run({ top: 'x'.repeat(121) }), /120 characters/);
  assert.throws(() => run({ size: '50' }), /at most 20/);
  assert.throws(() => run({ size: 'big' }), /valid number/);
  assert.throws(() => run({ style: 'gif' }), /Choose a valid style/);
  assert.throws(() => run({ img: solid(40, 40, [0, 0, 0, 255]) }), /at least 100 pixels wide/);
  assert.throws(() => run({ img: { width: 10, height: 10, data: new Uint8ClampedArray(3) } }), /incomplete/);
});
