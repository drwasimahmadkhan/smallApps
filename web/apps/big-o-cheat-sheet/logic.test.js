const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ section: 'all', search: '', n: '1000', speed: '100000000' }, o));
const val = (r, prefix) => r.items.find(i => i.label.startsWith(prefix + ' ')).value;

test('n = 1,000 at 10^8 steps a second, worked by hand', () => {
  const r = run({});
  assert.equal(val(r, 'O(1)'), '1 step · under a microsecond');
  assert.equal(val(r, 'O(n)'), '1,000 steps · 10 µs');
  assert.equal(val(r, 'O(n log n)'), '9,966 steps · 99.7 µs'); // 1000 × log2(1000) = 9,965.8
  assert.equal(val(r, 'O(n²)'), '1,000,000 steps · 10 ms');
  assert.equal(val(r, 'O(n³)'), '1,000,000,000 steps · 10 s');
  assert.equal(val(r, 'O(2ⁿ)'), 'about 10^301 steps · about 10^285 years'); // 2^1000 = 1.07 × 10^301
  assert.equal(val(r, 'O(n!)'), 'about 10^2567 steps · about 10^2552 years'); // 1000! = 4.02 × 10^2567
});

test('n = 1,000,000: n² takes 2.8 hours, n³ 317 years at 10^8 steps a second', () => {
  const r = run({ n: '1,000,000' });
  assert.equal(val(r, 'O(n²)'), '1,000,000,000,000 steps · 2.8 hours'); // 10^12 / 10^8 = 10,000 s
  assert.equal(val(r, 'O(n³)'), 'about 10^18 steps · 316.9 years'); // 10^10 s / 31,557,600
  assert.equal(val(r, 'O(log n)'), '19.9 steps · under a microsecond');
  assert.ok(Math.abs(app.log10Factorial(171) - app.log10Factorial(170) - Math.log10(171)) < 1e-9, 'Stirling joins the exact sum smoothly');
});

test('the tables hold the standard results and search finds them', () => {
  const q = run({ search: 'quicksort' }).table.rows;
  assert.deepEqual(q[0].slice(0, 6), ['Quicksort', 'sort', 'O(n log n)', 'O(n log n)', 'O(n²)', 'O(log n)']);
  assert.deepEqual(run({ search: 'merge' }).table.rows[0].slice(2, 6), ['O(n log n)', 'O(n log n)', 'O(n log n)', 'O(n)']);
  assert.deepEqual(run({ search: 'binary search' }).table.rows.map(r => r[0]), ['Binary search', 'Array', 'Binary search tree (unbalanced)'], 'notes are searched too');
  assert.equal(run({ section: 'structures', search: 'hash' }).table.rows[0][4], 'O(n)');
  const sq = run({ section: 'sorting', search: 'n^2' }).table.rows.map(r => r[0]);
  assert.deepEqual(sq, ['Quicksort', 'Insertion sort', 'Selection sort', 'Bubble sort', 'Bucket sort']);
  assert.equal(run({ section: 'structures', search: 'heap' }).table.rows.length, 3);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ n: '0' }), /at least 1/);
  assert.throws(() => run({ n: '2.5' }), /whole number/);
  assert.throws(() => run({ n: '1e13' }), /at most/);
  assert.throws(() => run({ speed: 'fast' }), /valid number/);
  assert.throws(() => run({ search: 'spaghetti sort' }), /Nothing matches/);
  assert.throws(() => run({ section: 'misc' }), /Choose a valid section/);
});
