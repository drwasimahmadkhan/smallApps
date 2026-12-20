const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');

// A 40 × 20 pad: a red line (pen 2) from (10, 10) to (30, 10), then an eraser dot (pen 4) at (20, 10).
const sketch = { width: 40, height: 20, strokes: [
  { color: '#ff0000', size: 2, points: [[10, 10], [30, 10]] },
  { color: '#000000', size: 4, erase: true, points: [[20, 10]] }] };
const run = over => app.spec.compute(Object.assign({ pad: sketch, background: 'white', bgColor: '#fff8e1', scale: '1' }, over));

test('strokes are painted in their colour and the eraser rubs back to the background', () => {
  const r = run({});
  assert.equal(r.image.width, 40); assert.equal(r.image.height, 20);
  assert.deepEqual(L.imagePixel(r.image, 15, 9), [255, 0, 0, 255]);     // centre (15.5, 9.5) is 0.5 from the line: red
  assert.deepEqual(L.imagePixel(r.image, 20, 9), [255, 255, 255, 255]); // 0.71 from the eraser dot (radius 2): rubbed out to white
  // Pixel (21, 9): centre 1.58 from the eraser, which removes 2.5 - 1.58 = 0.919 of the paint: alpha 255 × 0.081 = 21,
  // so over white green and blue are 255 - 21 = 234.
  assert.deepEqual(L.imagePixel(r.image, 21, 9), [255, 234, 234, 255]);
  assert.deepEqual(L.imagePixel(r.image, 23, 9), [255, 0, 0, 255]);     // 3.54 away: untouched
  assert.deepEqual(L.imagePixel(r.image, 0, 0), [255, 255, 255, 255]);
  assert.equal(r.items[0].value, '40 × 20 pixels');
  assert.equal(r.items[1].value, '2 (1 with the eraser)');
  assert.equal(r.items[2].value, '#ff0000');
});

test('transparent and custom backgrounds, and a 2× download that redraws the strokes', () => {
  const t = run({ background: 'transparent' });
  assert.equal(L.imagePixel(t.image, 20, 9)[3], 0);
  assert.deepEqual(L.imagePixel(t.image, 0, 0), [0, 0, 0, 0]);
  const c = run({ background: 'custom', bgColor: '#102030' });
  assert.deepEqual(L.imagePixel(c.image, 0, 0), [16, 32, 48, 255]);
  assert.equal(c.items[3].value, '#102030');
  // At 2× the line runs along y = 20 with pen 4: pixel (30, 19) has its centre 0.5 away (and far from the eraser at 40, 20).
  const big = run({ scale: '2' });
  assert.equal(big.image.width, 80); assert.equal(big.image.height, 40);
  assert.deepEqual(L.imagePixel(big.image, 30, 19), [255, 0, 0, 255]);
  assert.deepEqual(L.imagePixel(big.image, 30, 17), [255, 255, 255, 255]); // 2.5 away from the line, radius 2: none
});

test('an empty pad asks for a drawing; only the eraser means no colours', () => {
  const r = run({ pad: '' });
  assert.equal(r.items[0].value, 'Draw on the pad above');
  assert.equal(r.image, undefined);
  const e = run({ pad: { width: 10, height: 10, strokes: [{ color: '#000000', size: 2, erase: true, points: [[5, 5]] }] } });
  assert.equal(e.items[2].value, 'none (only the eraser)');
  assert.deepEqual(L.imagePixel(e.image, 5, 5), [255, 255, 255, 255]);
});

test('bad settings and broken drawings are refused with a friendly message', () => {
  assert.throws(() => run({ scale: '10' }), /Choose a valid PNG size/);
  assert.throws(() => run({ background: 'plaid' }), /Choose a valid background/);
  assert.throws(() => run({ background: 'custom', bgColor: 'teal' }), /Enter the background colour as a hex code/);
  assert.throws(() => run({ pad: { width: 40, height: 20, strokes: [{ color: '#ff0000', size: 0, points: [[1, 1]] }] } }), /Could not read the drawing/);
  assert.throws(() => run({ pad: { width: 4000, height: 4000, strokes: sketch.strokes }, scale: '3' }), /The limit is 40 megapixels/);
});

test('at 1× the pad\'s own pixels give the same picture as redrawing the strokes', () => {
  const pixels = L.rasterStrokes(40, 20, sketch.strokes).data; // what the pad hands over as you draw
  const fast = app.spec.compute({ pad: Object.assign({ data: pixels }, sketch), background: 'white', bgColor: '#ffffff', scale: '1' });
  const slow = run({});
  assert.deepEqual(Array.from(fast.image.data), Array.from(slow.image.data));
  assert.deepEqual(L.imagePixel(fast.image, 21, 9), [255, 234, 234, 255]);
});
