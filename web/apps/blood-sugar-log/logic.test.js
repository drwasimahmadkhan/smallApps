const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const rows = [{ date: '2026-12-01', time: '07:00', when: 'fasting', value: '110' }, { date: '2026-12-01', time: '14:00', when: 'after', value: '160' },
  { date: '2026-12-02', time: '11:00', when: 'random', value: '65' }, { date: '2026-12-02', time: '21:00', when: 'after', value: '200' }];
const run = o => app.spec.compute(Object.assign({ rows, unit: 'mgdl', targets: 'ada', period: 'all' }, o));

test('four readings by hand: mean 133.75 mg/dL = 7.4 mmol/L, eA1c (133.75+46.7)/28.7 = 6.3%', () => {
  const r = run({});
  assert.equal(r.items[0].value, '134 mg/dL (7.4 mmol/L)');
  assert.equal(r.items[1].value, '110 mg/dL');
  assert.equal(r.items[2].value, '180 mg/dL'); // (160 + 200) / 2
  assert.equal(r.items[3].value, '2 of 4 (50%)'); // 110 fasting and 160 after are in target
  assert.equal(r.items[4].value, '1');
  assert.equal(r.items[5].value, '1');
  assert.equal(r.items[7].value, '6.3%');
});
test('known eA1c points from the ADAG table: 154 mg/dL is 7%, 126 mg/dL is 6%', () => {
  assert.equal(Math.round(app.eA1c(154) * 10) / 10, 7);
  assert.equal(Math.round(app.eA1c(126) * 10) / 10, 6);
});
test('mmol/L readings: 7.0 mmol/L fasting is 126 mg/dL, in the ADA range but high without diabetes', () => {
  const one = [{ date: '2026-12-01', when: 'fasting', value: '7.0' }];
  assert.equal(run({ rows: one, unit: 'mmol' }).table.rows[0][4], 'In target');
  assert.equal(run({ rows: one, unit: 'mmol', targets: 'normal' }).table.rows[0][4], 'High');
  assert.equal(run({ rows: one, unit: 'mmol' }).items[0].value, '7.0 mmol/L (126 mg/dL)');
});
test('exactly 180 after a meal counts as high (target is below 180); fasting 75 is below the ADA target', () => {
  assert.equal(app.status(180, 'after', { fastLo: 80, fastHi: 130, highFrom: 180 }), 'High');
  assert.equal(app.status(179, 'after', { fastLo: 80, fastHi: 130, highFrom: 180 }), 'In target');
  assert.equal(app.status(75, 'fasting', { fastLo: 80, fastHi: 130, highFrom: 180 }), 'Below target');
  assert.equal(app.status(69, 'fasting', { fastLo: 80, fastHi: 130, highFrom: 180 }), 'Low');
});
test('refuses unreadable readings and a wrong unit with friendly messages', () => {
  assert.throws(() => run({ rows: [{ date: '2026-12-01', when: 'fasting', value: 'high' }] }), /valid number for the reading on row 1/);
  assert.throws(() => run({ rows: [{ date: '2026-12-01', when: 'fasting', value: '6.5' }] }), /Is your meter in mmol\/L/);
  assert.throws(() => run({ rows: [{ date: '2026-12-01', when: 'fasting', value: '120' }], unit: 'mmol' }), /Is your meter in mg\/dL/);
  assert.throws(() => run({ rows: [{ date: '', when: 'fasting', value: '120' }] }), /valid date/);
  assert.throws(() => run({ rows: [] }), /at least one reading/);
  assert.throws(() => run({ rows: [{ date: '2026-12-01', time: '7pm', when: 'fasting', value: '120' }] }), /Row 1: enter the time/);
  assert.throws(() => run({ rows: [{ date: '2026-12-01', when: 'lunch', value: '120' }] }), /Choose a valid reading type/);
});
