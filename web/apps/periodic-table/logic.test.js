const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, ELEMENTS, configuration, shells, place, formulaMass } = require('./logic.js');
const run = o => spec.compute(Object.assign({ q: 'Fe', filter: 'all', formula: '' }, o));

test('iron: the key facts checked against a school data book', () => {
  const r = run({});
  assert.deepEqual(r.items.map(i => i.value), ['Iron', '55.845 u', 'group 8, period 4, d-block', 'Transition metal', 'Solid', '[Ar] 3d6 4s2', '2, 8, 14, 2', 'varies (d- or f-block)']);
  assert.equal(r.items[0].label, '26 · Fe');
  const cl = run({ q: 'chlorine' }).items;
  assert.deepEqual(cl.slice(1).map(i => i.value), ['35.45 u', 'group 17, period 3, p-block', 'Halogen', 'Gas', '[Ne] 3s2 3p5', '2, 8, 7', '7']);
});

test('electron configurations, including the well-known exceptions (NIST ground states)', () => {
  const c = z => configuration(z);
  assert.deepEqual([c(1), c(2), c(10), c(11)], ['1s1', '1s2', '[He] 2s2 2p6', '[Ne] 3s1']);
  assert.deepEqual([c(24), c(29), c(46), c(47)], ['[Ar] 3d5 4s1', '[Ar] 3d10 4s1', '[Kr] 4d10', '[Kr] 4d10 5s1']);
  assert.deepEqual([c(57), c(64), c(79), c(92), c(103)], ['[Xe] 5d1 6s2', '[Xe] 4f7 5d1 6s2', '[Xe] 4f14 5d10 6s1', '[Rn] 5f3 6d1 7s2', '[Rn] 5f14 7s2 7p1']);
  assert.deepEqual(shells(118), [2, 8, 18, 32, 32, 18, 8]);
  assert.deepEqual(shells(79), [2, 8, 18, 32, 18, 1]);
  // every element's configuration adds up to its atomic number
  for (const e of ELEMENTS) assert.equal(shells(e.z).reduce((a, b) => a + b, 0), e.z);
});

test('places on the table (IUPAC layout, Lu and Lr in group 3) and the data itself', () => {
  assert.deepEqual(place(2), { period: 1, group: 18, block: 's' });
  assert.deepEqual(place(13), { period: 3, group: 13, block: 'p' });
  assert.deepEqual(place(57), { period: 6, group: null, block: 'f' });
  assert.deepEqual(place(71), { period: 6, group: 3, block: 'd' });
  assert.deepEqual(place(72), { period: 6, group: 4, block: 'd' });
  assert.deepEqual(place(118), { period: 7, group: 18, block: 'p' });
  assert.equal(ELEMENTS.length, 118);
  assert.equal(new Set(ELEMENTS.map(e => e.sym)).size, 118);
  // the only places mass goes down with atomic number (stable elements): Ar-K, Co-Ni, Te-I, Th-Pa
  const drops = [];
  for (let i = 1; i < 118; i++) if (!ELEMENTS[i].synthetic && !ELEMENTS[i - 1].synthetic && ELEMENTS[i].mass < ELEMENTS[i - 1].mass) drops.push(ELEMENTS[i - 1].sym + '-' + ELEMENTS[i].sym);
  assert.deepEqual(drops, ['Ar-K', 'Co-Ni', 'Te-I', 'Th-Pa']);
});

test('search and filters', () => {
  assert.deepEqual(run({ q: 'halogen' }).table.rows.map(r => r[1]), ['F', 'Cl', 'Br', 'I', 'At']);
  assert.deepEqual(run({ q: 'noble gas' }).table.rows.map(r => r[1]), ['He', 'Ne', 'Ar', 'Kr', 'Xe', 'Rn']);
  assert.equal(run({ q: 'aluminum' }).items[0].value, 'Aluminium');
  assert.equal(run({ q: '79' }).items[0].value, 'Gold');
  assert.deepEqual(run({ q: 'tin' }).table.rows.map(r => r[2]), ['Tin', 'Platinum', 'Astatine', 'Actinium', 'Protactinium']); // exact name first, then names containing "tin" in Z order
  assert.equal(run({ q: '', filter: 'gas' }).table.rows.length, 11);
  assert.deepEqual(run({ q: '', filter: 'liquid' }).table.rows.map(r => r[1]), ['Br', 'Hg']);
  assert.equal(run({ q: '', filter: 'radioactive' }).table.rows.length, 37); // Tc, Pm and 84-118
  assert.match(run({ q: 'Og' }).items[1].value, /^\[294\] \(mass number/);
});

test('molar masses worked by hand', () => {
  // H2O = 2 x 1.008 + 15.999 = 18.015; NaCl = 22.990 + 35.45 = 58.440; Ca(OH)2 = 40.078 + 2 x 17.007 = 74.092
  assert.equal(run({ formula: 'H2O' }).items[0].value, '18.015 g/mol');
  assert.equal(run({ formula: 'NaCl' }).items[0].value, '58.440 g/mol');
  assert.equal(run({ formula: 'Ca(OH)2' }).items[0].value, '74.092 g/mol');
  // CuSO4·5H2O = 63.546 + 32.06 + 63.996 + 5 x 18.015 = 249.677; glucose = 72.066 + 12.096 + 95.994 = 180.156
  assert.equal(run({ formula: 'CuSO4·5H2O' }).items[0].value, '249.677 g/mol');
  assert.equal(run({ formula: 'C6H12O6' }).items[0].value, '180.156 g/mol');
  assert.equal(L_round(formulaMass('Al2(SO4)3').total), 342.132);
  const r = run({ formula: 'H2O' });
  assert.deepEqual(r.table.rows[0], ['Hydrogen (H)', 2, '1.008', '2.016', '11.19%']);
  assert.equal(r.items[1].value, '3');
});
function L_round(x) { return Math.round(x * 1000) / 1000; }

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ q: 'zzz' }), /No element matches "zzz"/);
  assert.throws(() => run({ q: '119' }), /No element matches/);
  assert.throws(() => run({ filter: 'metals' }), /Choose a valid filter/);
  assert.throws(() => run({ formula: 'Xy2' }), /"Xy" is not an element symbol/);
  assert.throws(() => run({ formula: 'h2o' }), /capital letter/);
  assert.throws(() => run({ formula: 'Ca(OH2' }), /not closed/);
  assert.throws(() => run({ formula: 'Ca(OH]2' }), /do not match/);
  assert.throws(() => run({ formula: 'H0' }), /from 1 to 10,000/);
  assert.throws(() => run({ formula: 'CuSO4·' }), /dot with nothing/);
});
