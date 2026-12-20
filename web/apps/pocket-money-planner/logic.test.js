const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const base = { allowance: '500', save: '40', give: '10', saved: '0', start: '2026-01-05', goals: [{ name: 'Cycle', cost: '3000' }, { name: 'Cricket bat', cost: '2000' }] };

test('hand-checked: 500 a week, save 40% (200): cycle in 15 weeks, bat 10 weeks later', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '200');
  assert.equal(r.items[2].value, '50');
  assert.equal(r.items[3].value, '250');
  // 3,000 / 200 = 15th allowance: 5 Jan + 14 weeks = 13 Apr; 5,000 / 200 = 25th: 22 Jun
  assert.deepEqual(r.table.rows[0], ['Cycle', '3,000', '15', '2026-04-13', '0']);
  assert.deepEqual(r.table.rows[1], ['Cricket bat', '2,000', '25', '2026-06-22', '0']);
  assert.equal(r.items[1].value, 'Monday, 22 June 2026 (week 25)');
});

test('money already saved counts first; leftovers carry over', () => {
  // 300 a week, save 50% = 150. Have 1,000: first goal (1,000) is already covered.
  // second goal needs 500 more: ceil(500/150) = 4 weeks -> 5 Jan + 21 days = 26 Jan; left 1,000 + 600 - 1,500 = 100
  const r = app.spec.compute({ ...base, allowance: '300', save: '50', give: '0', saved: '1,000', goals: [{ name: 'Book', cost: '1000' }, { name: 'Shoes', cost: '500' }] });
  assert.deepEqual(r.table.rows[0], ['Book', '1,000', 'Already saved', '2026-01-05', '0']);
  assert.deepEqual(r.table.rows[1], ['Shoes', '500', '4', '2026-01-26', '100']);
});

test('uneven percentages are worked in paisa', () => {
  // 333 x 33% = 109.89 saved, 223.11 spent; a year of saving = 52 x 109.89 = 5,714.28
  const r = app.spec.compute({ ...base, allowance: '333', save: '33', give: '0', goals: [] });
  assert.equal(r.items[0].value, '109.89');
  assert.equal(r.items[2].value, '223.11');
  assert.match(r.items[3].value, /^save 5,714\.28/);
  assert.equal(r.table, undefined);
});

test('saving nothing never reaches a goal, without crashing', () => {
  const r = app.spec.compute({ ...base, save: '0' });
  assert.equal(r.items[1].value, 'Never: saving is 0%');
  assert.equal(r.table.rows[0][3], 'never at 0% saving');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, allowance: 'five hundred' }), /valid number for Weekly allowance/);
  assert.throws(() => app.spec.compute({ ...base, save: '80', give: '30' }), /cannot be more than 100%/);
  assert.throws(() => app.spec.compute({ ...base, goals: [{ name: 'Toy', cost: '-5' }] }), /Toy cost must be greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, start: '05/01/2026' }), /YYYY-MM-DD/);
  assert.throws(() => app.spec.compute({ ...base, allowance: '0' }), /greater than 0/);
});
