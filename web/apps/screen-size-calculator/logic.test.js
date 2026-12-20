const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, sides, parseRatio } = require('./logic.js');
const run = v => spec.compute(Object.assign({ diag: '55', unit: 'in', ratio: '16:9', diag2: '', ratio2: '' }, v));

test('a 32 inch 4:3 screen is 25.6 × 19.2 inches (a 3-4-5 triangle: 32 × 4/5 and 32 × 3/5)', () => {
  const r = run({ diag: '32', ratio: '4:3' });
  assert.equal(r.items[0].value, '25.60 in = 65.0 cm');
  assert.equal(r.items[1].value, '19.20 in = 48.8 cm');
  assert.equal(r.items[3].value, '491.5 sq in = 0.317 m²'); // 25.6 × 19.2 = 491.52
});

test('a 55 inch 16:9 TV: height = 55 × 9 / √337 = 26.96 in, width 47.94 in', () => {
  const r = run({});
  assert.equal(r.items[0].value, '47.94 in = 121.8 cm');
  assert.equal(r.items[1].value, '26.96 in = 68.5 cm');
  assert.equal(r.items[4].value, '16:9 (width is 1.778 × height)');
});

test('comparing: 55" has (55/43)² - 1 = 63.6% more area than 43"; a 32" 4:3 has 12.3% more than a 32" 16:9', () => {
  assert.equal(run({ diag2: '43' }).items[5].value, 'this one has 63.6% more area (1,293 vs 790 sq in)');
  const r = run({ diag: '32', ratio: '4:3', diag2: '32', ratio2: '16x9' });
  assert.equal(r.items[5].value, 'this one has 12.3% more area (492 vs 438 sq in)');
  assert.equal(r.table.rows.length, 2);
});

test('centimetres in and other ratio forms', () => {
  // 81.28 cm = 32 in
  assert.equal(run({ diag: '81.28', unit: 'cm', ratio: '4/3' }).items[0].value, '25.60 in = 65.0 cm');
  assert.ok(Math.abs(parseRatio('2.35', 'r').r - 2.35) < 1e-12);
  assert.equal(parseRatio('21 : 9', 'r').text, '21:9');
  const s = sides(5, 4 / 3);
  assert.ok(Math.abs(s.w - 4) < 1e-12 && Math.abs(s.h - 3) < 1e-12);
});

test('refuses unreadable or impossible sizes with a friendly message', () => {
  assert.throws(() => run({ diag: '0' }), /greater than 0/);
  assert.throws(() => run({ diag: 'big' }), /valid number for Diagonal/);
  assert.throws(() => run({ ratio: '' }), /Enter the aspect ratio/);
  assert.throws(() => run({ ratio: '16:9:2' }), /two numbers/);
  assert.throws(() => run({ ratio: '100:1' }), /between 1:10 and 10:1/);
  assert.throws(() => run({ diag2: '-3' }), /greater than 0/);
});
