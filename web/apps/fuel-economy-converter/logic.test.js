const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, convert } = require('./logic.js');
const base = { value: '15', from: 'kmpl', distance: '370', price: '265' };
const run = o => spec.compute(Object.assign({}, base, o));

test('15 km/l = 6.67 l/100km = 35.28 mpg US = 42.37 mpg UK (235.215 / 6.667 and 282.481 / 6.667)', () => {
  const r = run({});
  assert.equal(r.items[0].value, '15.00 km/l');
  assert.equal(r.items[1].value, '6.67 l/100km');
  assert.equal(r.items[2].value, '35.28 mpg');
  assert.equal(r.items[3].value, '42.37 mpg');
});

test('trip: 370 km at 15 km/l = 24.67 L; at Rs 265 that is Rs 6,537 and Rs 17.67 per km', () => {
  const r = run({});
  assert.equal(r.items[4].value, '24.67 litres');
  assert.equal(r.items[5].value, 'Rs 6,537');
  assert.equal(r.items[6].value, 'Rs 17.67');
});

test('l/100km is inverted, and 30 mpg US is 7.84 l/100km (reference 235.215 / 30)', () => {
  assert.ok(Math.abs(convert(8, 'l100').kmpl - 12.5) < 1e-12);
  assert.ok(Math.abs(convert(30, 'mpgus').l100 - 7.8405) < 0.0001);
  assert.ok(Math.abs(convert(40, 'mpguk').mpgus - 33.307) < 0.001); // 40 x 3.7854 / 4.5461 = 33.307
});

test('distance 0 skips the trip lines; price 0 shows no cost', () => {
  assert.equal(run({ distance: '0' }).items.length, 4);
  assert.equal(run({ distance: '' }).items.length, 4); // blank also skips
  assert.throws(() => run({ price: 'cheap' }), /valid number for Fuel price/);
  const r = run({ price: '0' });
  assert.equal(r.items.length, 6);
  assert.equal(r.items[5].value, '—');
});

test('refuses zero, negative, text, unknown units and impossible figures', () => {
  assert.throws(() => run({ value: '0' }), /greater than 0/);
  assert.throws(() => run({ value: '-5' }), /greater than 0/);
  assert.throws(() => run({ value: 'fast' }), /valid number/);
  assert.throws(() => run({ from: 'toString' }), /Choose a valid unit/);
  assert.throws(() => run({ value: '0.001', from: 'kmpl' }), /0.01 to 1,000/);
  assert.throws(() => run({ distance: '-1' }), /at least 0/);
});
