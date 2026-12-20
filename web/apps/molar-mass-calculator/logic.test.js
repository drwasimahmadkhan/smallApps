const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, molarMass, parse, ELEMENTS } = require('./logic.js');
const mm = f => Math.round(molarMass(f).total * 1000) / 1000;

test('textbook molar masses by hand', () => {
  assert.equal(mm('H2O'), 18.015); // 2 x 1.008 + 15.999
  assert.equal(mm('NaCl'), 58.44); // 22.990 + 35.45
  assert.equal(mm('CO2'), 44.009); // 12.011 + 2 x 15.999
  assert.equal(mm('C6H12O6'), 180.156); // 72.066 + 12.096 + 95.994
});

test('brackets and hydrates: Ca(OH)2 = 74.092, K4[Fe(CN)6] = 368.345, CuSO4·5H2O = 249.677', () => {
  assert.equal(mm('Ca(OH)2'), 74.092);
  assert.equal(mm('K4[Fe(CN)6]'), 368.345); // 156.392 + 55.845 + 72.066 + 84.042
  assert.equal(mm('CuSO4·5H2O'), 249.677); // 63.546 + 32.06 + 9 x 15.999 + 10 x 1.008
  assert.equal(mm('CuSO4.5H2O'), 249.677);
  assert.deepEqual([...parse('Al2(SO4)3')], [['Al', 2], ['S', 3], ['O', 12]]);
  assert.equal(ELEMENTS.size, 118);
});

test('grams to moles, moles to grams and mass percent', () => {
  const r = spec.compute({ formula: 'H2O', amount: '36.03', unit: 'g' });
  assert.equal(r.items[0].value, '18.015 g/mol');
  assert.equal(r.items[1].value, '2 mol');
  assert.equal(r.items[2].value, '1.2044 × 10^24'); // 2 x 6.02214076e23
  assert.equal(r.table.rows[0][4], '11.19%'); // H: 2.016 / 18.015
  assert.equal(spec.compute({ formula: 'NaCl', amount: '0.5', unit: 'mol' }).items[1].value, '29.22 g');
  assert.equal(spec.compute({ formula: 'NaCl', amount: '', unit: 'g' }).items.length, 2);
});

test('synthetic elements are flagged in the note', () => {
  const r = spec.compute({ formula: 'TcO4', amount: '', unit: 'g' });
  assert.match(r.note, /Tc has no stable isotope/);
  assert.equal(r.table.rows[0][2], '98*');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => parse('co2'), /start with a capital letter/);
  assert.throws(() => parse('Xy2'), /"Xy" is not an element symbol/);
  assert.throws(() => parse('Ca(OH2'), /never closed/);
  assert.throws(() => parse('CaOH)2'), /does not match an opening bracket/);
  assert.throws(() => parse('SO4^2-'), /Leave out charges/);
  assert.throws(() => parse('H0'), /not a sensible count/);
  assert.throws(() => parse('()'), /Empty brackets/);
  assert.throws(() => parse(''), /Enter a chemical formula/);
  assert.throws(() => spec.compute({ formula: 'H2O', amount: 'ten', unit: 'g' }), /valid number for the amount/);
  assert.throws(() => spec.compute({ formula: 'H2O', amount: '-5', unit: 'g' }), /valid number|at least 0/);
});
