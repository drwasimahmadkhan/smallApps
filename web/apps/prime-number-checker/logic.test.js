const test = require('node:test');
const assert = require('node:assert/strict');
const { isPrime, primesIn, smallestFactor } = require('./logic.js');
test('small numbers agree with sieve', () => { const s = new Set(primesIn(0, 10000)); for (let i = 0; i <= 10000; i++) assert.equal(isPrime(i), s.has(i), String(i)); });
test('large primes and carmichael', () => { assert.equal(isPrime(9007199254740881), true); assert.equal(isPrime(561), false); assert.equal(isPrime(3215031751), false); });
test('range', () => { assert.deepEqual(primesIn(90, 110), [97, 101, 103, 107, 109]); assert.equal(primesIn(1, 100).length, 25); });
test('factor', () => { assert.equal(smallestFactor(91), 7); });
test('range limit', () => { assert.throws(() => primesIn(0, 2e6), /at most/); });
