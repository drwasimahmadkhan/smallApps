const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, kcal } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
const one = (activity, minutes, met) => [{ activity, minutes, met: met || '' }];

test('formula by hand: MET × 3.5 × kg ÷ 200 × minutes; 70 kg brisk walk (4.3) for 30 min = 158 kcal', () => {
  assert.ok(Math.abs(kcal(4.3, 70, 30) - 158.025) < 1e-9);
  assert.ok(Math.abs(kcal(1, 60, 60) - 63) < 1e-9); // resting: 1 MET for an hour at 60 kg
});

test('defaults by hand: brisk walk 30 min (158.0) + cricket 60 min (4.8 × 1.225 × 60 = 352.8) = 511 kcal, 401 above resting', () => {
  const r = run({});
  assert.equal(r.items[0].value, '511 kcal');
  assert.equal(r.items[1].value, '401 kcal'); // 3.3 × 1.225 × 30 + 3.8 × 1.225 × 60 = 121.3 + 279.3
  assert.equal(r.items[3].value, '2,554 kcal, of which 2,003 extra'); // × 5 days
  assert.equal(r.items[4].value, '0.26 kg (at about 7,700 kcal per kg)');
  assert.deepEqual(r.table.rows[1], ['Cricket (batting, bowling, fielding)', '4.8', '60', '353', '279']);
});

test('pounds are converted (154 lb = 69.85 kg) and a custom MET works', () => {
  const r = run({ weight: '154', unit: 'lb', rows: one('jog', '20'), days: '1' });
  assert.equal(r.items[0].value, '171 kcal'); // 7 × 3.5 × 69.853 ÷ 200 × 20 = 171.1
  assert.equal(r.table.caption, 'For 69.9 kg');
  const c = run({ rows: one('custom', '45', '5.5') });
  assert.equal(c.items[0].value, '303 kcal'); // 5.5 × 3.5 × 70 ÷ 200 = 6.7375 kcal a minute × 45 = 303.2
});

test('zero minutes give zero, and blank rows are skipped', () => {
  const r = run({ rows: [{ activity: 'yoga', minutes: '0', met: '' }, { activity: 'walk', minutes: '', met: '' }] });
  assert.equal(r.items[0].value, '0 kcal');
  assert.equal(r.table.rows.length, 1);
});

test('refuses impossible or unclear input with a friendly message', () => {
  assert.throws(() => run({ weight: '5' }), /at least 20/);
  assert.throws(() => run({ weight: 'seventy' }), /valid number/);
  assert.throws(() => run({ unit: 'stone' }), /Choose a valid weight unit/);
  assert.throws(() => run({ rows: [] }), /Add an activity/);
  assert.throws(() => run({ rows: one('walk', '-10') }), /at least 0/);
  assert.throws(() => run({ rows: one('custom', '30') }), /enter the MET/);
  assert.throws(() => run({ rows: one('walk', '30', '9') }), /leave MET empty/);
  assert.throws(() => run({ rows: one('flying', '30') }), /Choose a valid activity on row 1/);
  assert.throws(() => run({ rows: [{ activity: 'walk', minutes: '1000', met: '' }, { activity: 'jog', minutes: '600', met: '' }] }), /more than a whole day/);
  assert.throws(() => run({ days: '8' }), /at most 7/);
});
