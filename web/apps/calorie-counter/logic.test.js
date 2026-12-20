const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const rows = [{ date: '2026-12-10', food: 'Paratha', qty: '1', kcal: '' }, { date: '2026-12-10', food: 'Egg', qty: '2', kcal: '' },
  { date: '2026-12-10', food: 'Chicken karahi', qty: '1', kcal: '450' }, { date: '2026-12-10', food: 'Roti', qty: '2', kcal: '' },
  { date: '2026-12-11', food: 'Rice', qty: '1.5', kcal: '' }, { date: '2026-12-11', food: 'Daal', qty: '1', kcal: '' }];
const run = o => app.spec.compute(Object.assign({ rows, goal: '2000', day: '' }, o));

test('latest day: 1.5 x 205 rice + 230 daal = 537.5 kcal, 1,462.5 left of 2,000', () => {
  const r = run({});
  assert.equal(r.items[0].label, 'Eaten on 2026-12-11');
  assert.equal(r.items[0].value, '538 kcal');
  assert.equal(r.items[1].value, '1,463 kcal');
  assert.equal(r.items[2].value, '27%');
});
test('a chosen day: 260 paratha + 2 x 78 eggs + 450 karahi + 2 x 120 roti = 1,106 kcal; average of both days', () => {
  const r = run({ day: '2026-12-10' });
  assert.equal(r.items[0].value, '1,106 kcal');
  assert.deepEqual(r.table.rows[1], ['Egg (typical: 1 large, boiled)', '2', '78', '156']);
  assert.equal(r.items[3].value, '822 kcal'); // (1106 + 537.5) / 2 = 821.75
  assert.equal(r.items[4].value, '2 of 2');
});
test('going over the goal is shown as over; a day with nothing logged shows zero', () => {
  const r = run({ goal: '1000', day: '2026-12-10' });
  assert.equal(r.items[1].label, 'Over the goal by');
  assert.equal(r.items[1].value, '106 kcal');
  assert.match(r.text, /2026-12-10 +1,106 kcal {2}over/);
  assert.equal(run({ day: '2026-12-25' }).items[0].value, '0 kcal');
});
test('plural food names match the built-in list ("bananas")', () => {
  const r = run({ rows: [{ date: '2026-12-12', food: 'Bananas', qty: '2', kcal: '' }] });
  assert.equal(r.items[0].value, '210 kcal');
});
test('refuses unknown foods without calories and unreadable numbers', () => {
  assert.throws(() => run({ rows: [{ date: '2026-12-10', food: 'Biryani', qty: '1', kcal: '' }] }), /enter the calories for "Biryani"/);
  assert.throws(() => run({ rows: [{ date: '2026-12-10', food: 'Roti', qty: 'two', kcal: '' }] }), /valid number for the servings on row 1/);
  assert.throws(() => run({ rows: [{ date: '2026-12-10', food: 'Roti', qty: '1', kcal: '-50' }] }), /at least 0/);
  assert.throws(() => run({ goal: '0' }), /at least 500/);
  assert.throws(() => run({ rows: [{ date: '', food: 'Roti' }] }), /valid date/);
  assert.throws(() => run({ rows: [{ date: '2026-12-10', food: 'constructor', qty: '1', kcal: '' }] }), /enter the calories/);
});
