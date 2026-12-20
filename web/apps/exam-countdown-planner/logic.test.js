const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, plan, defaultRows } = require('./logic.js');
const L = require('../../shared/lib.js');
const three = [{ subject: 'Maths', exam: '2027-01-05', hours: '20' }, { subject: 'Physics', exam: '2027-01-08', hours: '15' }, { subject: 'English', exam: '2027-01-12', hours: '10' }];
const run = o => spec.compute(Object.assign({ today: '2026-12-17', perDay: '3', off: 'sun', subjects: three }, o));

test('days left and study days by hand from Thu 17 Dec 2026 with Sundays off', () => {
  const r = run({});
  // Maths 5 Jan: 19 days; 17 Dec - 4 Jan is 19 days minus Sundays 20, 27 Dec and 3 Jan = 16 study days; 20 h / 16 = 1.25 h
  assert.deepEqual(r.table.rows[0], ['Maths', '2027-01-05', 19, 16, '20 h', '20 h', '1.3 h']);
  assert.deepEqual(r.table.rows[1].slice(2, 4), [22, 19]);
  assert.deepEqual(r.table.rows[2].slice(2, 4), [26, 22]); // also minus Sunday 10 Jan
  assert.equal(r.items[0].value, '19 days (Tuesday, 5 January 2027)');
  assert.equal(r.items[1].value, '45 h / 66 h over 22 study days'); // 22 x 3 h
  assert.equal(r.items[3].value, 'Yes, every subject is covered before its exam');
  assert.doesNotMatch(r.text, /Sun 20 Dec/); // the day off stays free
});

test('every day of the plan uses at most the daily hours and never studies a subject on or after its exam', () => {
  const p = plan(L.parseDate('2026-12-17'), 6, [0], three.map(s => ({ name: s.subject, exam: L.parseDate(s.exam), need: Number(s.hours) * 2 })));
  for (const d of p.days) {
    assert.ok(d.slots.reduce((a, b) => a + b, 0) <= 6);
    d.slots.forEach((x, i) => { if (x) assert.ok(d.date < L.parseDate(three[i].exam)); });
  }
  assert.deepEqual(p.left, [0, 0, 0]);
});

test('tight but possible plans are met: A needs 2 h before Sun 20 Dec, B 2 h before Mon 21 Dec at 1 h a day', () => {
  const r = run({ perDay: '1', off: 'none', subjects: [{ subject: 'A', exam: '2026-12-20', hours: '2' }, { subject: 'B', exam: '2026-12-21', hours: '2' }] });
  assert.deepEqual(r.table.rows.map(x => x[5]), ['2 h', '2 h']); // 4 h needed in exactly 4 study days
  assert.match(r.items[3].value, /^Yes/);
});

test('shortfall is reported with the hours missing and the exam it hits', () => {
  // A needs 5 h but only 17 and 18 Dec (2 x 2 h = 4 h) are before its exam on 19 Dec
  const r = run({ perDay: '2', off: 'none', subjects: [{ subject: 'A', exam: '2026-12-19', hours: '5' }, { subject: 'B', exam: '2026-12-30', hours: '4' }] });
  assert.match(r.items[3].value, /^No: 1 h short before the A exam/);
  assert.deepEqual(r.table.rows[0].slice(4, 6), ['5 h', '4 h']);
  const today = run({ subjects: [{ subject: 'A', exam: '2026-12-17', hours: '5' }] });
  assert.equal(today.items[0].value, 'Today');
  assert.match(today.items[3].value, /no study days left/);
});

test('past exams are left out with a note; all past gives a friendly result, not an error', () => {
  const r = run({ subjects: three.concat([{ subject: 'Urdu', exam: '2026-12-01', hours: '5' }]) });
  assert.match(r.note, /Left out .*Urdu/);
  const none = run({ today: '2027-02-01' });
  assert.match(none.items[0].value, /^None/);
});

test('default exams are dated from today, so the app never opens with every exam already past', () => {
  const rows = defaultRows();
  assert.equal(L.daysBetween(L.parseDate(L.todayISO()), L.parseDate(rows[0].exam)), 19);
  const r = spec.compute({ today: L.todayISO(), perDay: '3', off: 'sun', subjects: rows });
  assert.match(r.items[0].value, /^19 days/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ perDay: '0' }), /greater than 0/);
  assert.throws(() => run({ perDay: '2.3' }), /half-hour steps/);
  assert.throws(() => run({ perDay: '20' }), /at most 16/);
  assert.throws(() => run({ today: '2026-02-30' }), /not a real calendar date/);
  assert.throws(() => run({ subjects: [{ subject: 'A', exam: '', hours: '2' }] }), /choose the exam date/);
  assert.throws(() => run({ subjects: [{ subject: 'A', exam: '2027-01-01', hours: 'lots' }] }), /valid number/);
  assert.throws(() => run({ subjects: [{ subject: 'A', exam: '2027-01-01', hours: '2' }, { subject: 'a', exam: '2027-01-02', hours: '2' }] }), /listed twice/);
  assert.throws(() => run({ subjects: [{ subject: 'A', exam: '2028-06-01', hours: '2' }] }), /at most a year/);
  assert.throws(() => run({ subjects: [] }), /at least one exam/);
  assert.throws(() => run({ off: 'monday' }), /Choose a valid day off/);
});
