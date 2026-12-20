const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseFormula, parseEquation, balance } = require('./logic.js');
const run = o => spec.compute(Object.assign({ equation: 'H2 + O2 -> H2O', check: '', style: 'plain' }, o));
const coefs = e => balance(parseEquation(e));

test('textbook equations balance to the known smallest whole numbers', () => {
  assert.deepEqual(coefs('Fe + O2 -> Fe2O3'), [4, 3, 2]);
  assert.deepEqual(coefs('C3H8 + O2 -> CO2 + H2O'), [1, 5, 3, 4]);
  assert.deepEqual(coefs('Al + H2SO4 -> Al2(SO4)3 + H2'), [2, 3, 1, 3]);
  assert.deepEqual(coefs('KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2'), [2, 16, 2, 2, 8, 5]);
  assert.deepEqual(coefs('Cu + HNO3 = Cu(NO3)2 + NO + H2O'), [3, 8, 3, 2, 4]);
  // a famously hard one: 10, 122, 299, 162, 5, 122, 60, 60, 188
  assert.deepEqual(coefs('K4[Fe(CN)6] + KMnO4 + H2SO4 -> KHSO4 + Fe2(SO4)3 + MnSO4 + HNO3 + CO2 + H2O'), [10, 122, 299, 162, 5, 122, 60, 60, 188]);
});

test('formulas with brackets and hydrates are counted by hand', () => {
  assert.deepEqual(parseFormula('Ca(OH)2'), { Ca: 1, O: 2, H: 2 });
  assert.deepEqual(parseFormula('Al2(SO4)3'), { Al: 2, S: 3, O: 12 });
  assert.deepEqual(parseFormula('CuSO4·5H2O'), { Cu: 1, S: 1, O: 9, H: 10 });
  assert.deepEqual(parseFormula('Co'), { Co: 1 });
  assert.deepEqual(parseFormula('CO'), { C: 1, O: 1 });
  assert.deepEqual(coefs('CuSO4.5H2O -> CuSO4 + H2O'), [1, 1, 5]);
});

test('ionic equations balance charge too: MnO4^- + 5 Fe^2+ + 8 H^+ -> Mn^2+ + 5 Fe^3+ + 4 H2O', () => {
  assert.deepEqual(coefs('MnO4^- + Fe^2+ + H^+ -> Mn^2+ + Fe^3+ + H2O'), [1, 5, 8, 1, 5, 4]);
  assert.deepEqual(coefs('Fe^3+ + e^- -> Fe^2+'), [1, 1, 1]);
  const r = run({ equation: 'MnO4^- + Fe^2+ + H^+ -> Mn^2+ + Fe^3+ + H2O', style: 'pretty' });
  assert.equal(r.items[0].value, 'MnO₄⁻ + 5 Fe²⁺ + 8 H⁺ → Mn²⁺ + 5 Fe³⁺ + 4 H₂O');
  assert.deepEqual(r.table.rows.at(-1), ['Charge', 17, 17]); // -1 + 10 + 8 = 17; 2 + 15 = 17
});

test('defaults and output: 4 Fe + 3 O₂ → 2 Fe₂O₃ with 4 Fe and 6 O on each side', () => {
  const r = spec.compute({ equation: spec.inputs[0].value, check: '', style: 'pretty' });
  assert.equal(r.items[0].value, '4 Fe + 3 O₂ → 2 Fe₂O₃');
  assert.deepEqual(r.table.rows, [['Fe', 4, 4], ['O', 6, 6]]);
  assert.equal(run({}).items[0].value, '2 H2 + O2 -> 2 H2O');
});

test('checks your coefficients: 8 6 4 balances but halves; 2 3 1 leaves O 6 vs 3', () => {
  assert.equal(run({ equation: 'Fe + O2 -> Fe2O3', check: '4 3 2' }).items[3].value, 'Balanced, and in the smallest whole numbers');
  assert.equal(run({ equation: 'Fe + O2 -> Fe2O3', check: '8, 6, 4' }).items[3].value, 'Balanced, but every coefficient can be divided by 2');
  assert.equal(run({ equation: 'Fe + O2 -> Fe2O3', check: '2 3 1' }).items[3].value, 'Not balanced: O 6 on the left, 3 on the right');
  assert.match(run({ equation: '2H2 + O2 -> 2H2O' }).note, /ignored/);
  assert.throws(() => run({ check: '1 2' }), /Give 3 coefficients/);
  assert.throws(() => run({ check: '1 0 2' }), /at least 1/);
});

test('refuses equations that cannot balance, mix reactions or have typos', () => {
  assert.throws(() => run({ equation: 'H2O -> H2O2' }), /cannot be balanced/);
  assert.throws(() => run({ equation: 'H2 + O2 -> H2O2 + H2O' }), /more than one way/);
  assert.throws(() => run({ equation: 'Na + Cl2 -> NaBr' }), /Cl appears only on the left/);
  assert.throws(() => run({ equation: 'Xy + O2 -> XyO' }), /not an element/);
  assert.throws(() => run({ equation: 'h2 + o2 -> h2o' }), /capital letter/);
  assert.throws(() => run({ equation: 'Ca(OH2 -> CaO + H2O' }), /not closed/);
  assert.throws(() => run({ equation: 'H2 + O2' }), /one arrow/);
  assert.throws(() => run({ equation: '' }), /Type an equation/);
  assert.throws(() => run({ equation: 'H2 + -> H2' }), /nothing next to it/);
  assert.throws(() => run({ style: 'fancy' }), /Choose a valid display style/);
});
