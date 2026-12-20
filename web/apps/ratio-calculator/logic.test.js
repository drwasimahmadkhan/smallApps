const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseRatio, share } = require('./logic.js');
const run = o => spec.compute(Object.assign({ ratio: '12 : 18 : 30', mode: 'simplify', value: '50000', part: '1' }, o));

test('12 : 18 : 30 simplifies (gcd 6) to 2 : 3 : 5, 1 : 1.5 : 2.5, 20% / 30% / 50%', () => {
  const r = run({});
  assert.equal(r.items[0].value, '2 : 3 : 5');
  assert.equal(r.items[1].value, '1 : 1.5 : 2.5');
  assert.equal(r.items[2].value, '20.00% / 30.00% / 50.00%');
  assert.deepEqual(parseRatio('1.5 : 2.25').simple, [2n, 3n]); // 150 : 225, gcd 75
  assert.deepEqual(parseRatio('4 to 6').simple, [2n, 3n]);
});

test('share Rs 50,000 in 12 : 18 : 30 = 10,000 / 15,000 / 25,000', () => {
  const r = run({ mode: 'share' });
  assert.equal(r.items[0].value, '10,000.00 / 15,000.00 / 25,000.00');
  assert.deepEqual(r.table.rows[2], ['Part 3', '30', '5', '50.00%', '25,000.00']);
});

test('shares always add up: 100 in 1:1:1 = 33.34 + 33.33 + 33.33; 10 in 1:2 = 3.33 + 6.67', () => {
  assert.deepEqual(share(100, [1n, 1n, 1n]), [33.34, 33.33, 33.33]);
  assert.deepEqual(share(10, [1n, 2n]), [3.33, 6.67]); // 6.666 has the bigger remainder
  assert.deepEqual(share(0, [1n, 2n]), [0, 0]);
});

test('scale so part 1 = 6 gives 6 : 9 : 15; zero parts are handled', () => {
  assert.equal(run({ mode: 'scale', value: '6', part: '1' }).items[0].value, '6 : 9 : 15');
  assert.equal(run({ mode: 'scale', value: '1', part: '3' }).items[0].value, '0.4 : 0.6 : 1');
  const z = run({ ratio: '0 : 5' });
  assert.equal(z.items[0].value, '0 : 1');
  assert.equal(z.items[1].value, 'Not possible: the first part is 0');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ ratio: '5' }), /at least two parts/);
  assert.throws(() => run({ ratio: '2 : -3' }), /Part 2 .* not negative/);
  assert.throws(() => run({ ratio: '2 : x' }), /Part 2/);
  assert.throws(() => run({ ratio: '0 : 0' }), /more than 0/);
  assert.throws(() => run({ ratio: '' }), /Enter a ratio/);
  assert.throws(() => run({ mode: 'share', value: 'lots' }), /valid number/);
  assert.throws(() => run({ mode: 'scale', part: '4' }), /at most 3/);
  assert.throws(() => run({ ratio: '0 : 5', mode: 'scale', part: '1' }), /Part 1 is 0/);
  assert.throws(() => run({ mode: 'toString' }), /Choose what to do/);
});
