const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, build } = require('./logic.js');
const base = {};
spec.inputs.forEach(i => { base[i.id] = JSON.parse(JSON.stringify(i.value)); });

test('header: date, time with length, people', () => {
  const t = build(base).text.split('\n');
  assert.equal(t[3], 'Date: Wednesday, 16 December 2026');
  assert.equal(t[4], 'Time: 10:00 to 11:15 (1 h 15 min)');
  assert.equal(t[8], 'Present (4): Imran Ali, Sana Tariq, Bilal Ahmed, Fatima Noor');
  assert.equal(t[9], 'Apologies: Usman Raza');
});

test('actions are sorted by due date and numbered', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.table.rows.map(x => x[1]), ['Share November sales report', 'Circulate new office timings', 'Book venue for the dinner']);
  assert.ok(r.text.includes('ACTION ITEMS\n1. Share November sales report | Owner: Fatima Noor | Due: 2026-12-17\n2. Circulate'));
  assert.ok(r.text.includes('DECISIONS\n1. Office opens at 9:30 from 1 January\n2. Annual dinner on 20 January'));
  assert.deepEqual(r.items.slice(0, 4).map(i => i.value), ['3', '4 / 1', '3 / 2', '1 h 15 min']);
});

test('owners missing from the meeting are flagged; typed numbering is not doubled', () => {
  const r = spec.compute({ ...base, agenda: '1. Budget\n2) 3.5% raise\n- Holidays', actions: [{ action: 'Call the bank', owner: 'usman raza', due: '' }, { action: 'Draft budget', owner: 'bilal ahmed', due: '2026-12-20' }] });
  assert.equal(r.items[5].label, 'Owners who were not at the meeting');
  assert.equal(r.items[5].value, 'usman raza');
  assert.ok(r.text.includes('AGENDA\n1. Budget\n2. 3.5% raise\n3. Holidays'));
  assert.deepEqual(r.table.rows.map(x => x[3]), ['2026-12-20', '—']); // undated actions last
});

test('blank optional parts say so instead of breaking', () => {
  const r = build({ ...base, end: '', apologies: '', decisions: '', actions: [], next: '', place: '' });
  assert.ok(r.text.includes('Time: 10:00\n'));
  assert.ok(r.text.includes('Apologies: none'));
  assert.ok(r.text.includes('DECISIONS\nNone recorded.'));
  assert.ok(!r.text.includes('NEXT MEETING'));
});

test('refuses missing title, bad times and actions without owners', () => {
  assert.throws(() => build({ ...base, title: '' }), /Give the meeting a title/);
  assert.throws(() => build({ ...base, date: '2026-02-29' }), /not a real calendar date/);
  assert.throws(() => build({ ...base, end: '09:00' }), /end time must be after/);
  assert.throws(() => build({ ...base, start: '25:00' }), /24-hour time/);
  assert.throws(() => build({ ...base, attendees: ' , ' }), /who attended/);
  assert.throws(() => build({ ...base, actions: [{ action: 'Send report', owner: '', due: '' }] }), /Action 1: say who owns/);
  assert.throws(() => build({ ...base, actions: [{ action: 'Send report', owner: 'Sana Tariq', due: '2026-12-01' }] }), /due before the meeting/);
  assert.throws(() => build({ ...base, apologies: 'bilal ahmed' }), /both present and absent/);
});
