const test = require('node:test');
const assert = require('node:assert/strict');
const { parse, format, spec } = require('./logic.js');
test('prefixes and bases', () => { assert.equal(parse('0xff', 0), 255n); assert.equal(parse('0b1010', 0), 10n); assert.equal(parse('777', 8), 511n); assert.equal(parse('ZZ', 36), 1295n); });
test('big numbers exact', () => { const n = parse('123456789012345678901234567890', 10); assert.equal(format(n, 10), '123456789012345678901234567890'); assert.equal(parse(format(n, 16), 16), n); });
test('negative and zero', () => { assert.equal(format(parse('-255', 10), 16), '-ff'); assert.equal(format(0n, 2), '0'); });
test('invalid digit', () => { assert.throws(() => parse('102', 2), /not a digit/); assert.throws(() => parse('', 10)); assert.throws(() => parse('0x', 0)); });
test('compute output', () => { const r = spec.compute({ value: '255', from: '0', custom: '3' }); assert.equal(r.items[2].value, '1111 1111'); assert.equal(r.items[4].value, '100110'); assert.match(r.note, /8 bits/); });
test("two's complement: -1 is FF at 8 bits, -128 is 80, 255 at 16 bits", () => {
  const { twos } = require('./logic.js');
  assert.equal(format(twos(-1n, 8), 16), 'ff');
  assert.equal(format(twos(-128n, 8), 16), '80');
  const r = spec.compute({ value: '-2', from: '10', custom: '', width: '16' });
  assert.equal(r.items[4].value, 'FFFE');
  assert.equal(r.items[5].value, '1111 1111 1111 1110');
  assert.throws(() => twos(-129n, 8), /does not fit in 8 bits/);
});
