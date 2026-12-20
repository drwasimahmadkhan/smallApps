const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const employees = [{ name: 'Ali', annual: '14', casual: '10', sick: '8', carried: '2' }, { name: 'Sara', annual: '14', casual: '10', sick: '8', carried: '' }];
const leaves = [
  { employee: 'Ali', type: 'annual', from: '2026-03-19', to: '2026-03-25', part: 'full' }, // Thu-Wed: Thu, Fri, Tue, Wed (Mon 23 Mar holiday) = 4
  { employee: 'ali', type: 'casual', from: '2026-05-04', to: '', part: 'half' },
  { employee: 'Sara', type: 'sick', from: '2026-12-30', to: '2027-01-02', part: 'full' }, // only 30 and 31 Dec fall in 2026
  { employee: 'Sara', type: 'annual', from: '2026-06-01', to: '2026-06-19', part: 'full' }]; // three working weeks = 15
const base = { year: '2026', week: 'monfri', holidays: '2026-03-23', employees, leaves };

test('hand example: Ali 4 annual of 16 and half a casual day; Sara 15 annual of 14 and 2 sick', () => {
  const r = app.spec.compute(base);
  assert.deepEqual(r.table.rows, [
    ['Ali', '4 used, 12 left', '0.5 used, 9.5 left', '0 used, 8 left', '0'],
    ['Sara', '15 used, -1 left', '0 used, 10 left', '2 used, 6 left', '0']]);
  assert.equal(r.items[0].value, 'Sara (annual, 1 over)');
  assert.equal(r.items[1].value, '21.5 (Monday to Friday, holidays skipped)');
});
test('Monday to Saturday counts the Saturday; every day counts weekends and holidays are still skipped', () => {
  const one = [{ employee: 'Ali', type: 'unpaid', from: '2026-03-19', to: '2026-03-25', part: 'full' }];
  assert.equal(app.spec.compute({ ...base, week: 'monsat', leaves: one }).items[2].value, '5');
  assert.equal(app.spec.compute({ ...base, week: 'all', leaves: one }).items[2].value, '6');
  assert.equal(app.spec.compute({ ...base, week: 'all', holidays: '', leaves: one }).items[2].value, '7');
});
test('leave on a weekend or a holiday counts nothing', () => {
  const r = app.spec.compute({ ...base, leaves: [{ employee: 'Ali', type: 'annual', from: '2026-03-21', to: '2026-03-23', part: 'full' }] });
  assert.equal(r.table.rows[0][1], '0 used, 16 left');
});
test('two half days on the same date make one day; a third overlaps', () => {
  const half = { employee: 'Ali', type: 'casual', from: '2026-05-04', to: '', part: 'half' };
  const r = app.spec.compute({ ...base, leaves: [half, { ...half, type: 'sick' }] });
  assert.equal(r.table.rows[0][2], '0.5 used, 9.5 left');
  assert.equal(r.table.rows[0][3], '0.5 used, 7.5 left');
  assert.throws(() => app.spec.compute({ ...base, leaves: [half, half, half] }), /more than one leave record on 2026-05-04/);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, leaves: [{ employee: 'Zara', type: 'annual', from: '2026-01-05' }] }), /not in the employee list/);
  assert.throws(() => app.spec.compute({ ...base, leaves: [{ employee: 'Ali', type: 'annual', from: '2026-01-09', to: '2026-01-05' }] }), /before the start date/);
  assert.throws(() => app.spec.compute({ ...base, leaves: [{ employee: 'Ali', type: 'annual', from: '2026-01-05', to: '2026-01-06', part: 'half' }] }), /half day must start and end/);
  assert.throws(() => app.spec.compute({ ...base, holidays: '23 March' }), /valid date for holiday/);
  assert.throws(() => app.spec.compute({ ...base, employees: [{ name: 'Ali', annual: 'many' }] }), /valid number/);
  assert.throws(() => app.spec.compute({ ...base, employees: [{ name: 'Ali', annual: '1.3' }] }), /whole or half days/);
  assert.throws(() => app.spec.compute({ ...base, year: '1999' }), /at least 2000/);
});
