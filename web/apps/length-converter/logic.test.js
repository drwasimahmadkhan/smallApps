const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, feetInches, show } = require('./logic.js');
const run = (value, from, to) => spec.compute({ value, from, to });

test('defaults: 1 m = 3.2808399 ft (1 / 0.3048) = 3 ft 3.4 in', () => {
  const r = run('1', 'm', 'ft');
  assert.deepEqual(r.items[0], { label: 'Feet', value: '3.2808399' });
  assert.equal(r.items[1].value, '3 ft 3.4 in');
  assert.deepEqual(r.table.rows.find(x => x[0] === 'Inches'), ['Inches', '39.370079']);
});
test('exact definitions: 1 mile = 1.609344 km, 1 gaz = 3 ft, 5 ft = 152.4 cm', () => {
  assert.equal(run('1', 'mi', 'km').items[0].value, '1.609344');
  assert.equal(run('1', 'yd', 'ft').items[0].value, '3');
  assert.equal(run('5', 'ft', 'cm').items[0].value, '152.4');
  assert.equal(run('1', 'nmi', 'm').items[0].value, '1,852');
});
test('height in feet and inches: 1.75 m is 5 ft 8.9 in (68.9 in)', () => {
  assert.equal(feetInches(1.75), '5 ft 8.9 in');
  assert.equal(feetInches(1.8288), '6 ft 0 in');
});
test('tiny and huge values keep their digits', () => {
  assert.equal(run('1', 'um', 'mi').items[0].value, '6.21371 × 10⁻¹⁰'); // 1e-6 / 1609.344
  assert.equal(show(0), '0');
});
test('rejects negative, text, overflow and unknown units', () => {
  assert.throws(() => run('-1', 'm', 'ft'), /at least 0/);
  assert.throws(() => run('ten', 'm', 'ft'), /valid number/);
  assert.throws(() => run('1e307', 'km', 'um'), /too large/);
  assert.throws(() => run('1', 'm', 'furlong'), /convert to/);
  assert.throws(() => run('1', 'cubit', 'm'), /convert from/);
});
test('re-audit: 6 ft = 1.8288 m = 182.88 cm; 100 gaz = 91.44 m; a value too small to show is refused, not shown as 0', () => {
  assert.equal(run('6', 'ft', 'm').items[0].value, '1.8288');
  assert.equal(run('6', 'ft', 'cm').items[0].value, '182.88');
  assert.equal(run('100', 'yd', 'm').items[0].value, '91.44');
  assert.equal(run('0', 'm', 'ft').items[0].value, '0');
  assert.throws(() => run('1e-320', 'um', 'km'), /too small/);
});
