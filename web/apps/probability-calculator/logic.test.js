const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, nCr, nPr, chances } = require('./logic.js');
const run = o => spec.compute(Object.assign({ n: '49', r: '6', fav: '1', total: '6', trials: '4' }, o));

test('lottery 6 from 49: 13,983,816 combinations, 10,068,347,520 permutations', () => {
  const r = run({});
  assert.equal(r.items[0].value, '13,983,816');
  assert.equal(r.items[1].value, '10,068,347,520'); // 49 x 48 x 47 x 46 x 45 x 44
  assert.match(r.items[2].value, /^1 in 13,983,816 \(7\.151e-6%\)$/);
  assert.equal(r.table.rows[2][1], '13,841,287,201'); // 49^6
  assert.equal(r.table.rows[3][1], '25,827,165'); // 54C6
});

test('small cases and a card hand: 5C2 = 10, 5P2 = 20, 52C5 = 2,598,960', () => {
  assert.equal(nCr(5, 2), 10n);
  assert.equal(nPr(5, 2), 20n);
  assert.equal(nCr(52, 5), 2598960n);
  assert.equal(nCr(10, 0), 1n);
  assert.equal(nCr(3, 5), 0n);
  assert.match(run({ n: '1000', r: '500' }).items[0].value, /^≈ 2\.7029 × 10\^299 \(300 digits\)$/); // 2.70288... rounded
});

test('a six on a die in 4 rolls: at least once = 1 - (5/6)^4 = 671/1296 = 51.7747%', () => {
  const r = run({});
  assert.equal(r.items[3].value, '1/6 = 16.6667%');
  assert.equal(r.items[4].value, '1 : 5');
  assert.equal(r.items[5].value, '51.7747%');
  assert.equal(r.items[6].value, '0.0772%'); // 1/1296
  assert.equal(r.items[7].value, '48.2253%'); // 625/1296
  assert.ok(Math.abs(chances(1, 2, 3).atLeastOnce - 0.875) < 1e-12);
});

test('choosing more than there are, and probability without counting', () => {
  const r = run({ n: '3', r: '5', fav: '2', total: '4', trials: '1' });
  assert.match(r.items[0].value, /^0: you cannot choose 5 different items from 3/);
  assert.equal(r.items[1].value, '1/2 = 50%');
  assert.equal(r.table.rows[2][1], '243'); // 3^5 with repetition is still possible
  assert.equal(run({ fav: '', total: '' }).items.length, 3);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ n: '4.5' }), /whole number/);
  assert.throws(() => run({ n: '-3' }), /whole number/);
  assert.throws(() => run({ n: '1001' }), /at most 1000/);
  assert.throws(() => run({ fav: '7' }), /cannot be more than the total/);
  assert.throws(() => run({ total: '0' }), /at least 1/);
  assert.throws(() => run({ total: '' }), /Enter Total outcomes/);
  assert.throws(() => run({ trials: '0x4' }), /whole number/);
});
