const test = require('node:test');
const assert = require('node:assert/strict');
const { isPrime, primesIn, smallestFactor } = require('./logic.js');
test('small numbers agree with sieve', () => { const s = new Set(primesIn(0, 10000)); for (let i = 0; i <= 10000; i++) assert.equal(isPrime(i), s.has(i), String(i)); });
test('large primes and carmichael', () => { assert.equal(isPrime(9007199254740881), true); assert.equal(isPrime(561), false); assert.equal(isPrime(3215031751), false); });
test('range', () => { assert.deepEqual(primesIn(90, 110), [97, 101, 103, 107, 109]); assert.equal(primesIn(1, 100).length, 25); });
test('factor', () => { assert.equal(smallestFactor(91), 7); });
test('range limit', () => { assert.throws(() => primesIn(0, 2e6), /at most/); });
test('full factorisation, including two large factors (Project Euler 3 and 2^53 - 1)', () => {
  const { factorText } = require('./logic.js');
  assert.equal(factorText(600851475143n), '71 × 839 × 1471 × 6857');
  assert.equal(factorText(9007199254740991n), '6361 × 69431 × 20394401');
  assert.equal(factorText(360n), '2^3 × 3^2 × 5');
});
test('compute: 91 = 7 × 13, nearest primes 89 and 97', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ n: '91', from: '1', to: '100' });
  assert.equal(r.items[0].value, 'is not prime');
  assert.equal(r.items[2].value, '7 × 13');
  assert.equal(r.items[3].value, '89'); assert.equal(r.items[4].value, '97');
  assert.throws(() => spec.compute({ n: '7.5', from: '1', to: '10' }), /whole number/);
  assert.throws(() => spec.compute({ n: '7', from: '2000000000000', to: '2000000000010' }), /up to 1,000,000,000,000/);
});
test('re-audit: the listed (and downloaded) primes are complete, not cut at 20,000; empty ranges and 0/1 say why', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ n: '97', from: '1', to: '1000000' });
  assert.equal(r.items.at(-1).value, '78,498'); // π(10⁶) = 78,498
  assert.equal(r.text.split(', ').length, 78498);
  assert.ok(r.text.endsWith('999983')); // the largest prime below one million
  assert.equal(spec.compute({ n: '5', from: '24', to: '28' }).text, 'No primes from 24 to 28.');
  assert.equal(spec.compute({ n: '1', from: '1', to: '10' }).items[0].value, 'is not prime (primes are whole numbers above 1)');
  assert.equal(spec.compute({ n: '2', from: '1', to: '10' }).items[1].value, '3'); // next prime after 2, no previous
  assert.throws(() => spec.compute({ n: '-3', from: '1', to: '10' }), /at least 0/);
});
