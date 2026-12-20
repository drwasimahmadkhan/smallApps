const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, toRoman, fromRoman } = require('./logic.js');

test('numbers to Roman by hand: 2026, 1994, 49, 3999, 4, 444', () => {
  assert.equal(toRoman(2026), 'MMXXVI');
  assert.equal(toRoman(1994), 'MCMXCIV');
  assert.equal(toRoman(49), 'XLIX');
  assert.equal(toRoman(3999), 'MMMCMXCIX');
  assert.equal(toRoman(4), 'IV');
  assert.equal(toRoman(444), 'CDXLIV');
});

test('Roman to numbers, any case', () => {
  assert.equal(fromRoman('MCMXCIV'), 1994);
  assert.equal(fromRoman('xlix'), 49);
  assert.equal(fromRoman('MMMCMXCIX'), 3999);
  assert.equal(fromRoman('CDXLIV'), 444);
  // every number survives the round trip
  for (let n = 1; n <= 3999; n++) assert.equal(fromRoman(toRoman(n)), n);
});

test('several lines with breakdown, auto-detected', () => {
  const r = spec.compute({ values: '2026\nMCMXCIV\n1,000', mode: 'auto', breakdown: true });
  assert.deepEqual(r.table.rows[0], ['2026', 'MMXXVI', 'M (1000) + M (1000) + X (10) + X (10) + V (5) + I (1)']);
  assert.deepEqual(r.table.rows[1], ['MCMXCIV', '1,994', 'M (1000) + CM (900) + XC (90) + IV (4)']);
  assert.equal(r.table.rows[2][1], 'M');
  assert.equal(r.items[1].value, '3');
  assert.equal(spec.compute({ values: '7', mode: 'toRoman', breakdown: false }).table.columns.length, 2);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => fromRoman('IIII'), /not a standard Roman numeral\. Read loosely it would be 4, which is written IV\./);
  assert.throws(() => fromRoman('IC'), /written XCIX/);
  assert.throws(() => fromRoman('MMMM'), /not a standard/);
  assert.throws(() => fromRoman('ABC'), /not Roman numerals/);
  assert.throws(() => spec.compute({ values: '0', mode: 'auto' }), /1 to 3,999 \(there is no zero\)/);
  assert.throws(() => spec.compute({ values: '4000', mode: 'auto' }), /1 to 3,999/);
  assert.throws(() => spec.compute({ values: '12\n3.5', mode: 'toRoman' }), /Line 2: "3\.5" is not a whole number/);
  assert.throws(() => spec.compute({ values: '', mode: 'auto' }), /Enter a number/);
  assert.throws(() => spec.compute({ values: 'X', mode: 'constructor' }), /Choose how to convert/);
});
