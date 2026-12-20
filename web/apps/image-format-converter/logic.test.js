const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ to: 'image/jpeg', quality: '92', background: '#ffffff' }, o));
const pic = (pixels, name, type) => ({ width: pixels.length, height: 1, data: new Uint8ClampedArray(pixels.flat()), name, type, size: 2048 });

test('PNG with transparency to JPEG fills see-through pixels with the background', () => {
  // pixel 1 opaque red, pixel 2 fully clear, pixel 3 half-clear black (alpha 51 = 20%)
  const img = pic([[255, 0, 0, 255], [0, 0, 255, 0], [0, 0, 0, 51]], 'logo.png', 'image/png');
  const r = run({ img, background: '#ffffff' });
  // black at 20% over white: 255 × 0.8 = 204
  assert.deepEqual(Array.from(r.image.data), [255, 0, 0, 255, 255, 255, 255, 255, 204, 204, 204, 255]);
  assert.equal(r.items[0].value, 'PNG → JPEG');
  assert.equal(r.items[2].value, '2 of 3 → filled with #ffffff');
  assert.match(r.note, /67% of the pixels are see-through/);
  assert.equal(r.image.format, 'image/jpeg');
  assert.equal(r.image.filename, 'logo');
});

test('to PNG or WebP the pixels are passed on untouched, transparency kept', () => {
  const img = pic([[1, 2, 3, 0], [4, 5, 6, 255]], 'photo.jpeg', '');
  const r = run({ img, to: 'image/webp', quality: '80' });
  assert.deepEqual(Array.from(r.image.data), [1, 2, 3, 0, 4, 5, 6, 255]);
  assert.equal(r.image.quality, 0.8);
  assert.equal(r.items[0].value, 'JPEG → WebP'); // type read from the .jpeg extension
  assert.equal(r.items[2].value, '1 of 2 (kept)');
  const p = run({ img: pic([[9, 9, 9, 255]], 'a.jpg', 'image/jpeg'), to: 'image/png' });
  assert.equal(p.items[3].value, 'lossless (quality not used)');
  assert.match(p.note, /several times bigger/);
});

test('the source type comes from the browser, then the extension', () => {
  assert.equal(app.sourceType({ type: 'image/gif', name: 'x.png' }), 'image/gif');
  assert.equal(app.sourceType({ type: '', name: 'SCAN.JPG' }), 'image/jpeg');
  assert.equal(app.sourceType({ type: '', name: 'noext' }), '');
  assert.match(app.advice('image/gif', 'image/png', 0, 1).join(' '), /first frame/);
  assert.match(app.advice('image/jpeg', 'image/jpeg', 0, 1).join(' '), /already JPEG/);
});

test('bad input is refused with a friendly message', () => {
  const img = pic([[0, 0, 0, 255]], 'a.png', 'image/png');
  assert.throws(() => run({ img, to: 'image/gif' }), /Choose a valid format to convert to/);
  assert.throws(() => run({ img, quality: 'high' }), /Enter a valid number for quality/);
  assert.throws(() => run({ img, quality: '0' }), /at least 1/);
  assert.throws(() => run({ img, background: '#12' }), /hex code/);
  assert.throws(() => run({ img: { width: 0, height: 1, data: new Uint8ClampedArray(0) } }), /at least 1 × 1/);
});

test('no image yet explains the chosen format', () => {
  const r = run({ img: '', to: 'image/webp' });
  assert.equal(r.items[1].value, 'WebP');
  assert.match(r.note, /25-34% smaller than JPEG/);
});
