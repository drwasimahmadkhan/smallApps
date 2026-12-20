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
test('re-audit by hand: 200 at 8 bits is C8, which read as signed is 200 - 256 = -56', () => {
  const r = spec.compute({ value: '200', from: '10', custom: '', width: '8' });
  assert.equal(r.items[4].value, 'C8');
  assert.equal(r.items[6].value, '-56 / 200');
  const m = spec.compute({ value: '-1', from: '0', custom: '', width: '32' });
  assert.equal(m.items[4].value, 'FFFFFFFF');
  assert.equal(m.items[6].value, '-1 / 4,294,967,295');
  // 0x7FFF = 32,767 is the largest positive 16-bit value: same both ways
  assert.equal(spec.compute({ value: '0x7fff', from: '0', custom: '', width: '16' }).items[6].value, '32,767 / 32,767');
});
test('re-audit: a plus sign is accepted; decimals, garbage choices and huge inputs are refused', () => {
  assert.equal(parse('+1010', 2), 10n);
  assert.throws(() => parse('10.5', 10), /Only whole numbers/);
  assert.throws(() => parse('1,000', 10), /Only whole numbers/);
  assert.throws(() => parse('1'.repeat(2001), 2), /at most 2,000 digits/);
  assert.throws(() => spec.compute({ value: '5', from: 'abc', custom: '', width: '' }), /valid base to read from/);
  assert.throws(() => spec.compute({ value: '5', from: '10', custom: '', width: '12' }), /valid width/);
  assert.throws(() => spec.compute({ value: '5', from: '10', custom: '37', width: '' }), /at most 36/);
  assert.throws(() => spec.compute({ value: '256', from: '10', custom: '', width: '8' }), /does not fit in 8 bits/);
});
