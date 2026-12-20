const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('ACC/AHA bands: the higher of the two numbers decides', () => {
  assert.equal(app.category('acc', 118, 76), 'Normal');
  assert.equal(app.category('acc', 125, 78), 'Elevated');
  assert.equal(app.category('acc', 128, 85), 'Stage 1 hypertension'); // diastolic 80-89
  assert.equal(app.category('acc', 139, 70), 'Stage 1 hypertension');
  assert.equal(app.category('acc', 150, 95), 'Stage 2 hypertension');
  assert.equal(app.category('acc', 185, 100), 'Hypertensive crisis');
  assert.equal(app.category('acc', 180, 120), 'Stage 2 hypertension'); // crisis is above 180 and/or above 120
});
test('ESC/ESH bands', () => {
  assert.equal(app.category('esh', 135, 82), 'High normal');
  assert.equal(app.category('esh', 125, 84), 'Normal');
  assert.equal(app.category('esh', 165, 92), 'Grade 2 hypertension');
  assert.equal(app.category('esh', 150, 112), 'Grade 3 hypertension');
});
test('default log: average (128+135+122)/3 = 128.3 over (82+86+78)/3 = 82 -> Stage 1; pulse 72.3', () => {
  const rows = [{ date: '2026-12-01', time: '08:00', sys: '128', dia: '82', pulse: '72' }, { date: '2026-12-02', time: '08:10', sys: '135', dia: '86', pulse: '75' },
    { date: '2026-12-03', time: '20:30', sys: '122', dia: '78', pulse: '70' }];
  const r = app.spec.compute({ rows, guide: 'acc', period: 'all' });
  assert.equal(r.items[0].value, '128/82 mmHg: Stage 1 hypertension');
  assert.equal(r.items[1].value, '72 bpm');
  assert.equal(r.items[2].value, '135/86 on 2026-12-02 08:10: Stage 1 hypertension');
  assert.equal(r.items[3].value, '122 mmHg');
});
test('last 7 days counts back from the newest reading, and rows are sorted by date', () => {
  const rows = [{ date: '2026-12-20', sys: '120', dia: '70' }, { date: '2026-12-01', sys: '160', dia: '100' }, { date: '2026-12-14', sys: '130', dia: '80', pulse: '' }];
  const r = app.spec.compute({ rows, guide: 'acc', period: '7' });
  // 14 Dec to 20 Dec is within 7 days (6 days back); 1 Dec is not
  assert.equal(r.items[0].label, 'Average (2 readings)');
  assert.equal(r.items[0].value, '125/75 mmHg: Elevated');
  assert.equal(r.table.rows[0][0], '2026-12-01');
  assert.equal(r.items[1].value, 'not recorded');
});
test('a crisis reading is flagged in the note', () => {
  const r = app.spec.compute({ rows: [{ date: '2026-12-01', sys: '190', dia: '110' }], guide: 'acc', period: 'all' });
  assert.equal(r.items[4].value, '1');
  assert.match(r.note, /emergency care/);
});
test('refuses bad readings with friendly messages', () => {
  const one = o => app.spec.compute({ rows: [Object.assign({ date: '2026-12-01', sys: '120', dia: '80' }, o)], guide: 'acc', period: 'all' });
  assert.throws(() => one({ sys: '12o' }), /valid number for row 1 systolic/);
  assert.throws(() => one({ sys: '80', dia: '120' }), /swap them/);
  assert.throws(() => one({ date: '01/12/2026' }), /valid date for the date on row 1/);
  assert.throws(() => one({ time: '25:00' }), /Row 1: enter the time/);
  assert.throws(() => one({ dia: '500' }), /at most 200/);
  assert.throws(() => app.spec.compute({ rows: [], guide: 'acc', period: 'all' }), /at least one reading/);
  assert.throws(() => app.spec.compute({ rows: [{ date: '2026-12-01', sys: '120', dia: '80' }], guide: 'who', period: 'all' }), /Choose a valid guideline/);
});
