const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parse, toSigFigs, scientific, eNotation, engineering, standard } = require('./logic.js');
const run = o => spec.compute(Object.assign({ numbers: '0.000045', sf: '', style: 'sup' }, o));

test('0.000045: the 4 sits 5 places after the point, so 4.5 × 10⁻⁵', () => {
  const r = run({});
  assert.equal(r.items[0].value, '4.5 × 10⁻⁵');
  assert.equal(r.items[1].value, '4.5e-5');
  assert.equal(r.items[2].value, '0.000045');
  assert.equal(r.items[3].value, '45 × 10⁻⁶');
  assert.equal(r.items[4].value, '2');
});
test('times-ten and E forms back to standard form, exactly', () => {
  assert.equal(standard(parse('6.022 × 10^23')), '602,200,000,000,000,000,000,000');
  assert.equal(standard(parse('1.5e-3')), '0.0015');
  assert.equal(standard(parse('3.0x10⁸')), '300,000,000');
  assert.equal(standard(parse('-2.5E2')), '-250');
  assert.equal(scientific(parse('1,250.5'), 'caret'), '1.2505 × 10^3');
  assert.equal(eNotation(parse('10^-7')), '1e-7');
});
test('engineering notation keeps the power a multiple of 3', () => {
  assert.equal(engineering(parse('299792458'), 'caret'), '299.792458 × 10^6');
  assert.equal(engineering(parse('0.0047'), 'caret'), '4.7 × 10^-3');
  assert.equal(engineering(parse('12000.0'), 'caret'), '12.0000 × 10^3');
});
test('significant figures: round half up, carry, and pad', () => {
  assert.equal(scientific(toSigFigs(parse('299792458'), 3), 'caret'), '3.00 × 10^8');
  assert.equal(scientific(toSigFigs(parse('9.996'), 3), 'caret'), '1.00 × 10^1'); // 9.996 -> 10.0
  assert.equal(scientific(toSigFigs(parse('0.012345'), 3), 'caret'), '1.23 × 10^-2');
  assert.equal(scientific(toSigFigs(parse('-0.012355'), 3), 'caret'), '-1.24 × 10^-2');
  assert.equal(standard(toSigFigs(parse('5'), 3)), '5.00');
});
test('trailing zeros: 1200 is 1.2 × 10³ (2 s.f.), 1200. keeps all 4', () => {
  const a = run({ numbers: '1200' });
  assert.equal(a.items[0].value, '1.2 × 10³');
  assert.match(a.items[4].value, /^2 \(trailing zeros/);
  assert.equal(run({ numbers: '1200.' }).items[0].value, '1.200 × 10³');
  assert.equal(run({ numbers: '1200', sf: '4' }).items[0].value, '1.200 × 10³');
});
test('a list converts line by line; zero and huge powers are handled', () => {
  const r = run({ numbers: '0\n6.022e23\n1e-200' });
  assert.equal(r.table.rows.length, 3);
  assert.equal(r.items[0].value, '0');
  assert.deepEqual(r.table.rows[1].slice(1, 2), ['6.022 × 10²³']);
  assert.equal(r.table.rows[2][2], 'too long');
  assert.equal(parse('0.000').zero, true);
});
test('refuses text, bad commas, fractional powers and absurd sizes with a clear message', () => {
  assert.throws(() => run({ numbers: 'abc' }), /is not a number/);
  assert.throws(() => run({ numbers: '1,2.5' }), /group thousands/);
  assert.throws(() => run({ numbers: '2 × 10^1.5' }), /not a number|whole number/);
  assert.throws(() => run({ numbers: '1e5000' }), /between -1000 and 1000/);
  assert.throws(() => run({ numbers: '' }), /at least one number/);
  assert.throws(() => run({ numbers: '5\nfive' }), /Line 2/);
  assert.throws(() => run({ sf: '0' }), /at least 1/);
  assert.throws(() => run({ sf: '2.5' }), /whole number/);
  assert.throws(() => run({ style: 'roman' }), /Choose a valid/);
});
test('"2x105" is not guessed as 2 × 10^5: a caret or superscript is needed for the power', () => {
  assert.throws(() => run({ numbers: '2x105' }), /write the power with \^/);
  assert.equal(scientific(parse('2x10^5'), 'caret'), '2 × 10^5');
  assert.equal(scientific(parse('2×10⁵'), 'caret'), '2 × 10^5');
});
