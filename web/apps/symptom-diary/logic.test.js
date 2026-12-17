const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
const row = (date, symptom, severity, time, note) => ({ date, symptom, severity: String(severity), time: time || '', note: note || '' });

test('sample diary by hand: 6 entries on 6 of 12 days; headache 4 times averaging (6+5+3+2)/4 = 4.0', () => {
  const r = run({});
  assert.equal(r.items[0].value, '6 on 6 of 12 days');
  assert.equal(r.items[1].value, 'Headache (4 times)'); // "headache" in small letters is the same symptom
  assert.equal(r.items[2].value, 'Headache 6/10 on Tuesday, 1 December 2026 at 09:00');
  assert.deepEqual(r.table.rows[0], ['Headache', 4, 4, '4.0', 6, '2026-12-01', '2026-12-12', 'better (5.5 → 2.5)']);
  assert.deepEqual(r.table.rows[1], ['Acidity', 2, 2, '5.0', 6, '2026-12-04', '2026-12-10', 'worse (4.0 → 6.0)']);
});

test('doctor list is in date and time order with notes; two entries on one day count as one day', () => {
  const r = run({ rows: [row('2026-12-02', 'Fever', 7, '20:00', 'took Panadol'), row('2026-12-02', 'Fever', 8, '08:00'), row('2026-12-01', 'Cough', 3)] });
  assert.equal(r.text.split('\n').slice(2).join('\n'), '2026-12-01  Cough  3/10\n2026-12-02 08:00  Fever  8/10\n2026-12-02 20:00  Fever  7/10  – took Panadol');
  assert.equal(r.items[0].value, '3 on 2 of 2 days');
  assert.deepEqual(r.bars.map(b => b.value), [3, 8]); // worst of each day
  assert.match(r.note, /^1 entry was 8\/10 or worse/);
});

test('period and symptom filters', () => {
  const r = run({ from: '2026-12-05', to: '2026-12-09' });
  assert.equal(r.items[0].value, '1 on 1 of 5 days');
  assert.equal(r.table.rows[0][7], 'not enough entries');
  assert.equal(run({ only: ' ACIDITY ' }).items[1].value, 'Acidity (2 times)');
  const none = run({ from: '2026-11-01', to: '2026-11-30' });
  assert.equal(none.items[0].value, '0');
});

test('refuses bad entries and filters with a friendly message', () => {
  assert.throws(() => run({ rows: [] }), /Add a diary entry/);
  assert.throws(() => run({ rows: [row('2026-13-01', 'Cough', 3)] }), /valid date|real calendar date/);
  assert.throws(() => run({ rows: [row('2026-12-01', '', 3)] }), /which symptom/);
  assert.throws(() => run({ rows: [row('2026-12-01', 'Cough', 11)] }), /at most 10/);
  assert.throws(() => run({ rows: [row('2026-12-01', 'Cough', 3, '25:00')] }), /like 08:30/);
  assert.throws(() => run({ from: '2026-12-10', to: '2026-12-01' }), /on or after the From date/);
  assert.throws(() => run({ only: 'Migraine' }), /not in the diary. Symptoms logged: Headache, Acidity/);
});
