const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, stats } = require('./logic.js');
const run = o => spec.compute(Object.assign({ data: '2, 4, 4, 4, 5, 5, 7, 9', kind: 'sample', decimals: '4' }, o));

test('textbook set 2,4,4,4,5,5,7,9: mean 5, median 4.5, mode 4, population SD 2', () => {
  const r = run({ kind: 'population' });
  assert.equal(r.items[0].value, '5');
  assert.equal(r.items[1].value, '4.5');
  assert.equal(r.items[2].value, '4 (3 times)');
  assert.equal(r.items[3].value, '4'); // sum of squared deviations 32 / 8
  assert.equal(r.items[4].value, '2');
  assert.equal(r.items[6].value, '7 (from 2 to 9)');
});

test('sample variance divides by n - 1: 32 / 7 = 4.5714, SD 2.1381', () => {
  const r = run({});
  assert.equal(r.items[3].value, '4.5714');
  assert.equal(r.items[4].value, '2.1381');
  assert.deepEqual(r.table.rows[1], ['Sum', '40']);
});

test('modes: none, several, and odd-length median', () => {
  assert.equal(run({ data: '3 1 2' }).items[2].value, 'No mode (every value appears once)');
  assert.equal(run({ data: '3 1 2' }).items[1].value, '2');
  assert.equal(run({ data: '1\n1\n2\n2\n3' }).items[2].value, '1, 2 (2 times each)');
  assert.deepEqual(stats([7]).modes, [7]);
});

test('large and tiny values stay accurate', () => {
  // 1e9 + 4, 1e9 + 7, 1e9 + 13, 1e9 + 16: deviations -6, -3, 3, 6 -> sample variance 90 / 3 = 30
  const s = stats([1e9 + 4, 1e9 + 7, 1e9 + 13, 1e9 + 16]);
  assert.ok(Math.abs(s.sampleVar - 30) < 1e-6);
  assert.equal(run({ data: '0.00001 0.00003', decimals: '2' }).items[0].value, '2.000e-5');
  assert.equal(run({ data: '5' }).items[3].value, 'Needs at least 2 values for a sample');
  assert.equal(run({ data: '-3 3' }).items[0].value, '0');
  // A thousands separator would silently split a number, so the note warns about it.
  assert.match(run({ data: '1,234 5' }).note, /read as two numbers/);
  assert.doesNotMatch(run({ data: '1, 234, 5' }).note, /read as two numbers/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ data: '1, 2, abc' }), /Value 3 \("abc"\) is not a number/);
  assert.throws(() => run({ data: '0x10 5' }), /is not a number/);
  assert.throws(() => run({ data: '' }), /Enter some numbers/);
  assert.throws(() => run({ data: '1e13' }), /too large/);
  assert.throws(() => run({ decimals: '2.5' }), /whole number from 0 to 10/);
  assert.throws(() => run({ decimals: '11' }), /at most 10/);
  assert.throws(() => run({ kind: 'both' }), /sample or population/);
});
