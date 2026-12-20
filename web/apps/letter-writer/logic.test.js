const test = require('node:test');
const assert = require('node:assert/strict');
const { write, leaveDays, spec } = require('./logic.js');
const d = {}; spec.inputs.forEach(i => { d[i.id] = typeof i.value === 'function' ? '2026-12-16' : i.value; });
// Paragraphs with the 80-column wrapping undone, so the wording can be checked whole.
const paras = r => r.letter.split('\n\n').map(p => p);
const flat = p => p.replace(/\n/g, ' ');

test('school leave: layout, days counted on the calendar, closing', () => {
  const r = write(d);
  const p = paras(r);
  assert.equal(p[0], 'To\nThe Principal,\nGovernment Girls High School,\nMultan.');
  assert.equal(p[1], 'Date: 16 December 2026');
  // 18 Dec (Fri) to 21 Dec (Mon) 2026 = 18, 19, 20, 21 = 4 days, of which Fri and Mon are weekdays
  assert.equal(p[2], "Subject: Application for 4 days' leave");
  assert.equal(p[3], 'Respected Sir/Madam,');
  assert.equal(flat(p[4]), 'With due respect, I state that I will not be able to attend classes from 18 December 2026 to 21 December 2026 (4 days) because of high fever. The doctor has advised me to rest at home.');
  assert.equal(p[6], 'Yours obediently,\nAyesha Khan\nClass 9-B, Roll No. 23');
  assert.deepEqual(r.days, { total: 4, weekdays: 2 });
  assert.ok(r.letter.split('\n').every(l => l.length <= 80));
});

test('leave days: one day, a full week, across a month end', () => {
  const P = s => new Date(s + 'T00:00:00Z');
  assert.deepEqual(leaveDays(P('2026-12-18'), P('2026-12-18')), { total: 1, weekdays: 1 });
  assert.deepEqual(leaveDays(P('2026-12-14'), P('2026-12-20')), { total: 7, weekdays: 5 });
  assert.deepEqual(leaveDays(P('2027-02-26'), P('2027-03-02')), { total: 5, weekdays: 3 }); // 2027 is not a leap year: Feb 26, 27, 28, Mar 1, 2
  const one = write({ ...d, leaveTo: '2026-12-18' });
  assert.equal(one.subject, 'Application for leave on 18 December 2026');
  assert.match(flat(one.letter), /attend classes on 18 December 2026 because of high fever/);
  assert.match(flat(one.letter), /leave for this day\./);
});

test('office leave, complaint and request letters', () => {
  const office = write({ ...d, kind: 'officeLeave', to: 'The HR Manager\nAcme Textiles\nFaisalabad', fromDetails: 'Accounts Officer', reason: "my brother's wedding", details: '', contact: '0300-1234567' });
  assert.equal(office.subject, 'Leave request for 4 days');
  assert.equal(office.closing, 'Yours faithfully,');
  assert.match(flat(office.letter), /I am writing to request leave from 18 December 2026 to 21 December 2026 \(4 days\) because of my brother's wedding\./);
  assert.match(flat(office.letter), /I can be reached at 0300-1234567\./);
  const c = write({ ...d, kind: 'complaint', to: 'The Executive Engineer\nMEPCO\nMultan', toName: 'Mr. Ahmed', reason: 'the broken street light outside house 12.', details: 'It has been off for two weeks' });
  assert.equal(c.subject, 'Complaint about the broken street light outside house 12');
  assert.equal(c.salutation, 'Dear Mr. Ahmed,');
  assert.equal(c.closing, 'Yours sincerely,');
  assert.match(flat(c.letter), /I am writing to complain about the broken street light outside house 12\. It has been off for two weeks\./);
  const q = write({ ...d, kind: 'request', reason: 'a character certificate', details: '', salutation: 'dear' });
  assert.equal(q.subject, 'Request for a character certificate');
  assert.equal(q.salutation, 'Dear Sir/Madam,');
});

test('compute shows subject, days and word count', () => {
  const r = spec.compute(d);
  assert.equal(r.items[1].value, '4 (2 of them Monday to Friday)');
  assert.equal(r.items[2].value, 'Respected Sir/Madam, … Yours obediently,');
  assert.equal(r.filename, 'letter.txt');
});

test('refuses missing or impossible details with friendly messages', () => {
  assert.throws(() => write({ ...d, fromName: ' ' }), /your name/);
  assert.throws(() => write({ ...d, to: '' }), /who the letter is to/);
  assert.throws(() => write({ ...d, reason: 'a' }), /reason for the leave/);
  assert.throws(() => write({ ...d, leaveFrom: '2026-12-21', leaveTo: '2026-12-18' }), /on or after the first day/);
  assert.throws(() => write({ ...d, leaveFrom: '2026-02-30' }), /not a real calendar date/);
  assert.throws(() => write({ ...d, kind: 'poem' }), /kind of letter/);
});
