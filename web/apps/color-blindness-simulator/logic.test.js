const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ img: '', view: 'all', colour1: '#d62728', colour2: '#2ca02c' }, o));

test('pure red through the Machado 2009 matrices, worked by hand', () => {
  // red is linear (1, 0, 0), so the result is the matrix's first column, then back to sRGB:
  // protanopia (0.152286, 0.114503, −0.003882 → 0): 1.055 × 0.152286^(1/2.4) − 0.055 = 0.4266 → 109; 0.114503 → 95
  assert.deepEqual(app.simulate([255, 0, 0], 'protanopia'), [109, 95, 0]);
  // deuteranopia (0.367322, 0.280085, −0.01182 → 0): 0.6401 → 163, 0.5658 → 144
  assert.deepEqual(app.simulate([255, 0, 0], 'deuteranopia'), [163, 144, 0]);
  // achromatopsia: white stays white, pure green is luminance 0.7152 → 1.055 × 0.7152^(1/2.4) − 0.055 = 0.8608 → 220
  assert.deepEqual(app.simulate([0, 255, 0], 'achromatopsia'), [220, 220, 220]);
});

test('every matrix keeps greys grey (each row sums to 1)', () => {
  for (const t of Object.keys(app.TYPES)) {
    for (const row of app.TYPES[t].m) assert.ok(Math.abs(row[0] + row[1] + row[2] - 1) < 2e-6, t);
    assert.deepEqual(app.simulate([128, 128, 128], t), [128, 128, 128]);
  }
});

test('CIE Lab matches published values: sRGB red is L 53.24, a 80.09, b 67.20', () => {
  const r = app.lab([255, 0, 0]).map(x => Math.round(x * 100) / 100);
  assert.deepEqual(r, [53.24, 80.09, 67.2]);
  assert.ok(Math.abs(app.lab([255, 255, 255])[0] - 100) < 0.01);
  assert.equal(app.deltaE([10, 20, 30], [10, 20, 30]), 0);
});

test('the classic chart red and green are hard to tell apart for deuteranopia', () => {
  const r = run({});
  const deut = r.table.rows.find(x => x[0].startsWith('Deuteranopia'));
  assert.equal(deut[4], 'hard to tell apart');
  assert.match(r.items[1].value, /Deuteranopia/);
  assert.doesNotMatch(r.items[1].value, /Tritanopia/);
  assert.equal(r.table.rows[0][4], 'clearly different');  // normal vision
  // black and white stay clearly different for everyone
  assert.equal(run({ colour1: '#000000', colour2: '#ffffff' }).items[1].value, 'none of the four types');
});

test('an image is simulated pixel by pixel (alpha kept), or as a 2 × 2 grid', () => {
  const img = { width: 2, height: 1, data: new Uint8ClampedArray([255, 0, 0, 255, 128, 128, 128, 77]), name: 'chart.png', type: 'image/png' };
  const one = run({ img, view: 'protanopia' });
  assert.deepEqual(Array.from(one.image.data), [109, 95, 0, 255, 128, 128, 128, 77]);
  assert.equal(one.image.filename, 'chart-protanopia');
  const all = run({ img });
  assert.equal(all.image.width, 8); assert.equal(all.image.height, 6); // 2 × 2 + 4 gap, 1 × 2 + 4
  assert.deepEqual(Array.from(all.image.data.slice(0, 4)), [109, 95, 0, 255]);      // top-left panel is protanopia
  assert.equal(all.image.labels.map(l => l.text).join(','), 'Protanopia,Deuteranopia,Tritanopia,Achromatopsia');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ colour1: 'red' }), /Enter the first colour as a hex code/);
  assert.throws(() => run({ view: 'blue' }), /Choose a valid view/);
  assert.throws(() => run({ colour1: '#ABC', colour2: '#aabbcc' }), /The two colours are the same/);
  assert.throws(() => run({ img: { width: 2, height: 2, data: [1, 2] } }), /incomplete/);
});
