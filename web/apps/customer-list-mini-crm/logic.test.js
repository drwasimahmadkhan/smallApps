const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const contacts = [
  { name: 'Ahmed Raza', phone: '0300-1234567', city: 'Lahore', status: 'lead', last: '2026-12-01', next: '2026-12-14', notes: 'cartons' },
  { name: 'Fatima Traders', phone: '042-35761234', city: 'Lahore', status: 'customer', last: '2026-11-20', next: '2026-12-17', notes: '' },
  { name: 'Usman Ali', phone: '0333 7654321', city: 'Multan', status: 'lead', last: '', next: '2026-12-22', notes: 'expo' },
  { name: 'Nadia Khan', phone: '', city: 'Karachi', status: 'customer', last: '2026-12-17', next: '2027-01-15', notes: '' },
  { name: 'Kamran', phone: '', city: '', status: 'inactive', last: '', next: '', notes: '' }];
const base = { contacts, today: '2026-12-17', within: '7', search: '', show: 'all' };

test('hand example on 17 Dec 2026: Ahmed 3 days overdue, Fatima today, Usman in 5 days', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '1: Ahmed Raza');
  assert.equal(r.items[1].value, '1: Fatima Traders');
  assert.equal(r.items[2].value, '1: Usman Ali');
  assert.equal(r.items[3].value, '5 (2 leads, 2 customers, 1 inactive); 1 with no follow-up date');
});
test('table is sorted by follow-up with days overdue, days to go and days since last contact', () => {
  const r = app.spec.compute(base);
  assert.deepEqual(r.table.rows.map(x => [x[0], x[5], x[6]]), [
    ['Ahmed Raza', 'Overdue 3 days', '16 days ago'], ['Fatima Traders', 'Today', '27 days ago'],
    ['Usman Ali', 'In 5 days', '—'], ['Nadia Khan', 'In 29 days', 'Today'], ['Kamran', '—', '—']]);
});
test('search matches names, cities and phone digits; due view keeps only due follow-ups', () => {
  assert.deepEqual(app.spec.compute({ ...base, search: 'lahore' }).table.rows.map(x => x[0]), ['Ahmed Raza', 'Fatima Traders']);
  assert.deepEqual(app.spec.compute({ ...base, search: '03337654321' }).table.rows.map(x => x[0]), ['Usman Ali']);
  assert.deepEqual(app.spec.compute({ ...base, show: 'due' }).table.rows.map(x => x[0]), ['Ahmed Raza', 'Fatima Traders', 'Usman Ali']);
  assert.equal(app.spec.compute({ ...base, search: 'zzz' }).table.rows[0][0], 'No contacts match');
});
test('the same phone written two ways is pointed out', () => {
  const r = app.spec.compute({ ...base, contacts: [contacts[0], { name: 'Ahmed office', phone: '+92 300 1234567' }] });
  assert.equal(r.note, 'The same phone number is used by: Ahmed Raza and Ahmed office.');
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, contacts: [] }), /at least one contact/);
  assert.throws(() => app.spec.compute({ ...base, contacts: [{ name: 'A', phone: '12ab' }] }), /does not look like a phone number/);
  assert.throws(() => app.spec.compute({ ...base, contacts: [{ name: 'A', next: '2026-02-30' }] }), /not a real calendar date/);
  assert.throws(() => app.spec.compute({ ...base, contacts: [{ name: 'A', last: '2027-01-01' }] }), /after today/);
  assert.throws(() => app.spec.compute({ ...base, contacts: [{ name: '', city: 'Lahore' }] }), /contact's name/);
  assert.throws(() => app.spec.compute({ ...base, within: '-1' }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...base, contacts: [{ name: 'A', status: 'vip' }] }), /valid status/);
});
