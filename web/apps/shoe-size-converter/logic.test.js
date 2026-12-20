const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, convert } = require('./logic.js');
const run = o => spec.compute(Object.assign({ size: '8', from: 'uk', who: 'men' }, o));

test('men UK 8 = US 9 = EU 1.27 x 33 = 41.9, so 42; foot 31/3 inch = 26.2 cm', () => {
  const r = run({});
  assert.equal(r.items[0].value, '8');
  assert.equal(r.items[1].value, '9');
  assert.equal(r.items[2].value, '42');
  assert.equal(r.items[3].value, '8 (UK numbering)');
  assert.equal(r.items[4].value, '26.2 cm');
});

test('women EU 38 = UK 38/1.27 - 25 = 4.92, so UK 5 and US 7 (standard chart)', () => {
  const r = run({ size: '38', from: 'eu', who: 'women' });
  assert.equal(r.items[0].value, '5');
  assert.equal(r.items[1].value, '7');
  assert.equal(r.items[3].value, 'UK 5 or EU 38 (brands differ)');
});

test('US men 10 = UK 9 = EU 43; foot length 26.2 cm gives UK 8 back', () => {
  const r = convert(10, 'us', false);
  assert.equal(r.uk, 9);
  assert.ok(Math.abs(r.eu - 43.18) < 1e-9);
  assert.ok(Math.abs(convert(31 / 3 * 2.54, 'cm', false).uk - 8) < 1e-9);
});

test('chart lists two sizes either side, and stops at the ends of the adult range', () => {
  const r = run({});
  assert.equal(r.table.rows.length, 5);
  assert.deepEqual(r.table.rows[0], ['6', '7', '39.5', '24.6']); // UK 6: EU 39.37, foot 29/3 in = 24.553 cm
  assert.equal(run({ size: '1' }).table.rows.length, 3);
});

test('refuses blank, zero, words, children\'s and giant sizes, unknown systems', () => {
  assert.throws(() => run({ size: '' }), /valid number/);
  assert.throws(() => run({ size: '0' }), /greater than 0/);
  assert.throws(() => run({ size: 'big' }), /valid number/);
  assert.throws(() => run({ size: '20', from: 'eu' }), /adult sizes/);
  assert.throws(() => run({ size: '60', from: 'uk' }), /adult sizes/);
  assert.throws(() => run({ from: 'jp' }), /valid size system/);
  assert.throws(() => run({ who: 'kids' }), /men or women/);
});
