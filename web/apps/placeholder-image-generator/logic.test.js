const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { width: '1200', height: '628', background: '#cbd5e1', textColour: '#334155', text: '', format: 'image/png' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('a PNG placeholder: background pixels, size text centred', () => {
  const r = run({ width: '600', height: '400', background: '#ff8800' });
  assert.equal(r.image.width, 600); assert.equal(r.image.height, 400);
  assert.deepEqual(Array.from(r.image.data.slice(0, 4)), [255, 136, 0, 255]);
  const t = r.image.labels[0];
  // "600 × 400" is 9 characters: min(400 × 0.25, 600 × 0.9 / (0.6 × 9)) = min(100, 100) = 100
  assert.deepEqual([t.text, t.x, t.y, t.size, t.align], ['600 × 400', 300, 200, 100, 'center']);
  assert.equal(r.items[1].value, '3:2 (landscape)');
  assert.equal(r.items[2].value, '0.24');
});

test('ratios and text size', () => {
  assert.equal(app.ratio(1920, 1080), '16:9');
  assert.equal(app.ratio(1200, 628), '1.91:1'); // 300:157 in lowest terms is too big to read, 1200 / 628 = 1.911
  assert.equal(app.ratio(1000, 3), '333.33:1');
  // a long text in a narrow image is limited by the width: 200 × 0.9 / (0.6 × 20) = 15
  assert.equal(app.fontSize(200, 400, 'x'.repeat(20)), 15);
  assert.equal(app.fontSize(10, 10, 'abc'), 8); // never below 8
});

test('WCAG contrast: black on white is 21:1, same colours 1:1', () => {
  assert.equal(Math.round(app.contrast([0, 0, 0], [255, 255, 255]) * 100) / 100, 21);
  assert.equal(app.contrast([120, 120, 120], [120, 120, 120]), 1);
  // #767676 on white is the well-known 4.54:1 grey
  assert.equal(Math.round(app.contrast([0x76, 0x76, 0x76], [255, 255, 255]) * 100) / 100, 4.54);
  assert.match(run({ background: '#777777', textColour: '#7a7a7a' }).note, /too close to the background/);
});

test('SVG output escapes the text and needs no pixels', () => {
  const r = run({ format: 'svg', width: '300', height: '150', text: 'Ali & <Sons>' });
  assert.equal(r.image, undefined);
  assert.equal(r.svg, '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="150" viewBox="0 0 300 150"><rect width="300" height="150" fill="#cbd5e1"/>' +
    '<text x="150" y="75" fill="#334155" font-family="sans-serif" font-size="38" font-weight="bold" text-anchor="middle" dominant-baseline="central">Ali &amp; &lt;Sons&gt;</text></svg>');
  // "Ali & <Sons>" is 12 characters: min(37.5, 270 / 7.2 = 37.5) = 37.5 → 38
  assert.equal(r.svgFilename, 'placeholder-300x150.svg');
  assert.equal(r.text, r.svg);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ width: '0' }), /at least 1/);
  assert.throws(() => run({ width: '9000' }), /at most 8000/);
  assert.throws(() => run({ width: '7000', height: '7000' }), /49\.0 megapixels; the limit is 40/);
  assert.throws(() => run({ height: '10.5' }), /whole number/);
  assert.throws(() => run({ background: 'grey' }), /hex code/);
  assert.throws(() => run({ text: 'x'.repeat(41) }), /40 characters/);
  assert.throws(() => run({ format: 'image/gif' }), /Choose a valid file type/);
});

test('a tiny image has no room for text', () => {
  const r = run({ width: '50', height: '5' });
  assert.deepEqual(r.image.labels, []);
  assert.equal(r.items[3].value, 'none (too small for text)');
});
