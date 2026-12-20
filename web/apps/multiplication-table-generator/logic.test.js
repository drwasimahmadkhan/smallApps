const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseNumbers, times } = require('./logic.js');
const run = o => spec.compute(Object.assign({ numbers: '7', from: '1', to: '10', blanks: false }, o));

test('table of 7, 1 to 10: 7, 14 ... 70, lined up on the = sign', () => {
  const r = run({});
  const lines = r.text.split('\n');
  assert.equal(lines[0], 'Table of 7');
  assert.equal(lines[1], ' 7 × 1 = 7');
  assert.equal(lines[10], '7 × 10 = 70');
  assert.equal(lines[9], ' 7 × 9 = 63'); // padded so the = signs line up
  assert.equal(r.items[2].value, '7 × 10 = 70');
});
test('lists and ranges: "2-4, 9" gives four tables side by side in the grid', () => {
  assert.deepEqual(parseNumbers('2-4, 9'), [2, 3, 4, 9]);
  assert.deepEqual(parseNumbers('2 to 4'), [2, 3, 4]);
  const r = run({ numbers: '2-4, 9', to: '12' });
  assert.deepEqual(r.table.columns, ['×', '2', '3', '4', '9']);
  assert.deepEqual(r.table.rows[11], [12, '24', '36', '48', '108']);
});
test('decimals are exact: 1.5 × 3 = 4.5, 0.1 × 3 = 0.3, 2.125 × 8 = 17', () => {
  assert.equal(times(1.5, 3), 4.5);
  assert.equal(times(0.1, 3), 0.3);
  assert.equal(times(2.125, 8), 17);
  assert.match(run({ numbers: '0.1', to: '3' }).text, /0\.1 × 3 = 0\.3$/);
});
test('practice sheet leaves blanks; big numbers get thousands commas', () => {
  const r = run({ blanks: true, from: '11', to: '12' });
  assert.match(r.text, /7 × 12 = ______/);
  assert.equal(r.table.rows[0][1], '');
  assert.match(run({ numbers: '125000', to: '20' }).text, /125,000 × 20 = 2,500,000/);
  assert.match(run({ numbers: '-3', to: '2' }).text, /-3 × 2 = -6/);
});
test('refuses text, backwards ranges, too many tables or rows, and fractions of rows', () => {
  assert.throws(() => run({ numbers: 'seven' }), /valid number/);
  assert.throws(() => run({ numbers: '' }), /Enter a number/);
  assert.throws(() => run({ numbers: '9-2' }), /goes backwards/);
  assert.throws(() => run({ numbers: '1-30' }), /at most 20 numbers/);
  assert.throws(() => run({ numbers: '1.2345' }), /3 decimal places/);
  assert.throws(() => run({ from: '10', to: '1' }), /must be at least/);
  assert.throws(() => run({ to: '500' }), /at most 100 rows/);
  assert.throws(() => run({ to: '2.5' }), /whole number/);
});
test('"1,500" is not silently read as the tables of 1 and 500; lists with spaces still work; the practice sheet hides the last answer too', () => {
  assert.throws(() => parseNumbers('1,500'), /could be one number or a list/);
  assert.deepEqual(parseNumbers('1, 500'), [1, 500]);
  assert.deepEqual(parseNumbers('3,7,12'), [3, 7, 12]);
  assert.equal(run({ blanks: true }).items[2].value, '7 × 10 = ______');
});
