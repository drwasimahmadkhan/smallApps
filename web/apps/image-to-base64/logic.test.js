const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = (file, o) => app.spec.compute(Object.assign({ file, format: 'uri', alt: 'Logo', wrap: false }, o));

// The widely published 1×1 PNG used as a reference data URI.
const PNG_B64 = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=';
const png = new Uint8Array(Buffer.from(PNG_B64, 'base64'));

test('Base64 follows RFC 4648 including padding: Man, Ma, M', () => {
  const b = s => app.base64(new Uint8Array([...s].map(c => c.charCodeAt(0))));
  assert.equal(b('Man'), 'TWFu');
  assert.equal(b('Ma'), 'TWE=');
  assert.equal(b('M'), 'TQ==');
  assert.equal(b('GIF'), 'R0lG');
  assert.equal(app.base64(png), PNG_B64, 'round-trips the reference PNG');
});

test('a 1×1 PNG becomes the reference data URI, with type and size read from the file', () => {
  const r = run(png);
  assert.equal(r.text, 'data:image/png;base64,' + PNG_B64);
  assert.equal(r.items[0].value, 'PNG (image/png)');
  assert.equal(r.items[1].value, '1 × 1 pixels');
  assert.equal(r.items[2].value, '68 bytes'); // 92 Base64 characters × 3 / 4 − 1 padding byte
  const html = run(png, { format: 'html', alt: 'A "dot"' });
  assert.equal(html.text, `<img src="data:image/png;base64,${PNG_B64}" alt="A &quot;dot&quot;" width="1" height="1">`);
  assert.equal(run(png, { format: 'css' }).text, `background-image: url("data:image/png;base64,${PNG_B64}");`);
});

test('GIF, JPEG and SVG are recognised from their bytes, with their pixel size', () => {
  // GIF89a, width 10 (0x0A 0x00), height 5 (0x05 0x00), little-endian
  const gif = new Uint8Array([0x47, 0x49, 0x46, 0x38, 0x39, 0x61, 0x0A, 0x00, 0x05, 0x00, 0x80, 0x00, 0x00]);
  let r = run(gif);
  assert.equal(r.items[0].value, 'GIF (image/gif)');
  assert.equal(r.items[1].value, '10 × 5 pixels');
  // JPEG: SOI, then a SOF0 segment with height 480 (0x01E0) and width 640 (0x0280)
  const jpg = new Uint8Array([0xFF, 0xD8, 0xFF, 0xC0, 0x00, 0x11, 0x08, 0x01, 0xE0, 0x02, 0x80, 0x03, 1, 0x22, 0, 2, 0x11, 1, 3, 0x11, 1, 0xFF, 0xD9]);
  r = run(jpg);
  assert.equal(r.items[1].value, '640 × 480 pixels');
  const svg = new Uint8Array(Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="16"></svg>'));
  r = run(svg, { format: 'b64' });
  assert.equal(r.items[0].value, 'SVG (image/svg+xml)');
  assert.equal(r.items[1].value, '24 × 16 pixels');
  assert.equal(r.text, Buffer.from(svg).toString('base64'));
});

test('no file yet gives guidance, not an error; wrapping breaks lines at 76 characters', () => {
  const r = run('');
  assert.equal(r.items[0].value, 'Choose an image file above to convert it');
  const big = new Uint8Array(200); big.set([0x47, 0x49, 0x46, 0x38, 0x39, 0x61, 1, 0, 1, 0]);
  const w = run(big, { format: 'b64', wrap: true });
  const lines = w.text.split('\n');
  assert.equal(lines[0].length, 76);
  assert.equal(lines.join('').length, 268); // 200 bytes → 4 × ceil(200 / 3) = 268 characters
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run(new Uint8Array(Buffer.from('%PDF-1.7 not an image'))), /not an image a browser can show/);
  assert.throws(() => run(new Uint8Array(0)), /empty/);
  assert.throws(() => run(png, { format: 'zip' }), /Choose a valid output format/);
  assert.throws(() => run(new Uint8Array(5 * 1024 * 1024 + 1)), /limit is 5 MB/);
});
