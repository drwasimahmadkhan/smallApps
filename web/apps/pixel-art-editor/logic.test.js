const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');

const grid = (n, set) => { const cells = new Array(n * n).fill(''); for (const k of Object.keys(set)) cells[k] = set[k]; return { cols: n, rows: n, cells }; };
// 8 × 8: red at the top-left square (0) and bottom-right square (63), blue at row 1, column 1 (square 9).
const art = grid(8, { 0: '#ff0000', 9: '#0000ff', 63: '#ff0000' });
const run = over => app.spec.compute(Object.assign({ art, scale: '2', background: 'transparent', bgColor: '#ffffff' }, over));

test('PNG at 2 pixels per square: each square is a sharp 2 × 2 block', () => {
  const r = run({});
  assert.equal(r.image.width, 16); assert.equal(r.image.height, 16);
  assert.deepEqual(L.imagePixel(r.image, 0, 0), [255, 0, 0, 255]);
  assert.deepEqual(L.imagePixel(r.image, 1, 1), [255, 0, 0, 255]);
  assert.deepEqual(L.imagePixel(r.image, 2, 2), [0, 0, 255, 255]);   // square (1, 1) covers pixels 2-3
  assert.deepEqual(L.imagePixel(r.image, 3, 3), [0, 0, 255, 255]);
  assert.deepEqual(L.imagePixel(r.image, 2, 0), [0, 0, 0, 0]);       // empty square: transparent
  assert.deepEqual(L.imagePixel(r.image, 15, 15), [255, 0, 0, 255]);
  assert.deepEqual(r.items.map(i => i.value), ['16 × 16 pixels', '8 × 8 squares', '3 of 64', '2']);
});

test('text copy has a legend and one letter per square; the table counts each colour', () => {
  const r = run({});
  const lines = r.text.split('\n');
  assert.deepEqual(lines.slice(0, 5), ['Pixel art 8 × 8, 2 colours', '. = empty', 'A = #ff0000', 'B = #0000ff', '']);
  assert.equal(lines[5], 'A.......');
  assert.equal(lines[6], '.B......');
  assert.equal(lines[12], '.......A');
  assert.equal(lines.length, 13);
  assert.deepEqual(r.table.rows, [['A', '#ff0000', 2], ['B', '#0000ff', 1]]);
  // 64 different colours is more than the 62 letters and digits: each row lists colour codes instead.
  const many = grid(8, Object.fromEntries(Array.from({ length: 64 }, (_, i) => [i, '#0000' + i.toString(16).padStart(2, '0')])));
  const t = app.gridText(L.drawingInput(many));
  assert.equal(t.split('\n')[3].split(',').length, 8);
  assert.ok(t.split('\n')[3].startsWith('#000000,#000001,'));
});

test('white or coloured background fills empty squares; 1 pixel per square keeps the grid size', () => {
  const w = run({ background: 'white', scale: '1' });
  assert.equal(w.image.width, 8);
  assert.deepEqual(L.imagePixel(w.image, 1, 0), [255, 255, 255, 255]);
  assert.deepEqual(L.imagePixel(w.image, 1, 1), [0, 0, 255, 255]);
  const c = run({ background: 'custom', bgColor: '#336699' });
  assert.deepEqual(L.imagePixel(c.image, 5, 0), [51, 102, 153, 255]);
  const big = run({ art: grid(64, { 0: '#000000' }), scale: '64' }); // 64 × 64 = 4096, the largest allowed
  assert.equal(big.image.width, 4096);
  const empty = run({ art: '' });
  assert.equal(empty.items[0].value, 'Tap squares on the grid to colour them');
  assert.equal(empty.image, undefined);
});

test('bad settings and broken pixel art are refused with a friendly message', () => {
  assert.throws(() => run({ scale: 'big' }), /Enter a valid number for pixels per square/);
  assert.throws(() => run({ scale: '2.5' }), /must be a whole number/);
  assert.throws(() => run({ scale: '0' }), /must be at least 1/);
  assert.throws(() => run({ art: grid(48, {}), scale: '90' }), /must be at most 64/);
  assert.throws(() => run({ art: grid(64, { 0: '#000000' }), scale: '65' }), /must be at most 64/); // 64 × 65 would pass 4,096 pixels
  assert.throws(() => run({ art: grid(4, { 0: '#000000' }) }), /from 8 to 64 squares/);
  assert.throws(() => run({ art: grid(8, { 0: 'red' }) }), /Could not read the pixel art/);
  assert.throws(() => run({ art: { width: 10, height: 10, strokes: [] } }), /Could not read the pixel art/);
});
