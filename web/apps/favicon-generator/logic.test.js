const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { img: '', letters: 'S', shape: 'pad', padding: '8', background: '#3554d1', transparent: false, textColour: '#ffffff', name: 'My Website', code: 'html' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const solid = (w, h, rgba) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).map((_, i) => rgba[i % 4]), name: 'logo.png', type: 'image/png', size: 100 });

test('the standard favicon sizes, in order, with the .ico holding 16, 32 and 48', () => {
  assert.deepEqual(app.SIZES.map(s => s.size), [16, 32, 48, 180, 192, 512]);
  const r = run({});
  assert.deepEqual(r.images.map(i => i.width), [16, 32, 48, 180, 192, 512]);
  assert.deepEqual(r.ico.from.map(i => r.images[i].width), [16, 32, 48]);
  assert.deepEqual(r.images.map(i => i.filename), ['favicon-16x16', 'favicon-32x32', 'favicon-48x48', 'apple-touch-icon', 'android-chrome-192x192', 'android-chrome-512x512']);
  assert.equal(r.table.rows.length, 7);
});

test('padding fits a wide logo inside the square, centred', () => {
  // 32 px icon, 8% padding: inner = 32 × 0.84 = 26.88 → 27; a 2:1 logo is 27 × 14 (13.5 rounds up), at x = 2, y = 9
  assert.deepEqual(app.fitInside(32, 200, 100, 0.08), { width: 27, height: 14, x: 2, y: 9 });
  // no padding, square logo fills the 16 px icon
  assert.deepEqual(app.fitInside(16, 50, 50, 0), { width: 16, height: 16, x: 0, y: 0 });
});

test('a logo becomes real icons: crop to a square, background behind padding, Apple icon opaque', () => {
  // 64 × 32 logo: left half red, right half blue. Crop takes the centred 32 × 32, half red and half blue.
  const img = solid(64, 32, [0, 0, 255, 255]);
  for (let y = 0; y < 32; y++) for (let x = 0; x < 32; x++) img.data.set([255, 0, 0, 255], (y * 64 + x) * 4);
  const r = run({ img, shape: 'crop', padding: '0', transparent: true });
  const i16 = r.images[0];
  // columns 0-7 of the 16 px icon come from source x 16-31 (red), 8-15 from 32-47 (blue)
  assert.deepEqual(Array.from(i16.data.slice(0, 4)), [255, 0, 0, 255]);
  assert.deepEqual(Array.from(i16.data.slice(15 * 4, 15 * 4 + 4)), [0, 0, 255, 255]);
  // with padding and a transparent background the corner is clear, but the Apple icon corner is the background colour
  const p = run({ img, shape: 'pad', padding: '20', transparent: true, background: '#00ff00' });
  assert.deepEqual(Array.from(p.images[0].data.slice(0, 4)), [0, 0, 0, 0]);
  assert.deepEqual(Array.from(p.images[3].data.slice(0, 4)), [0, 255, 0, 255]);
  assert.equal(r.items[1].value, 'logo.png, 64 × 32 pixels');
});

test('letter icons are drawn as centred labels on the background', () => {
  const r = run({ letters: 'AB', background: '#000000' });
  const l = r.images[1].labels[0];
  assert.equal(l.text, 'AB');
  assert.equal(l.size, 16);     // 32 × 0.5
  assert.equal(l.x, 16);
  assert.deepEqual(Array.from(r.images[1].data.slice(0, 4)), [0, 0, 0, 255]);
  assert.equal(run({ letters: 'ب' }).images[0].labels[0].text, 'ب'); // any script
});

test('HTML tags and the manifest match the file names', () => {
  const r = run({ background: '#112233' });
  assert.match(r.text, /<link rel="apple-touch-icon" sizes="180x180" href="\/apple-touch-icon.png">/);
  assert.match(r.text, /<meta name="theme-color" content="#112233">/);
  const m = JSON.parse(run({ code: 'manifest', name: 'Karachi Bakery & Sweets' }).text);
  assert.equal(m.name, 'Karachi Bakery & Sweets');
  assert.equal(m.short_name, 'Karachi Bake');
  assert.deepEqual(m.icons.map(i => i.sizes), ['192x192', '512x512']);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ letters: '' }), /Choose a logo image, or type one to three letters/);
  assert.throws(() => run({ letters: 'ABCD' }), /one to three letters/);
  assert.throws(() => run({ padding: '40' }), /at most 30/);
  assert.throws(() => run({ padding: 'x' }), /Enter a valid number for padding/);
  assert.throws(() => run({ img: solid(10, 10, [0, 0, 0, 255]) }), /only 10 × 10 pixels/);
  assert.throws(() => run({ shape: 'circle' }), /Choose a valid shape/);
});
