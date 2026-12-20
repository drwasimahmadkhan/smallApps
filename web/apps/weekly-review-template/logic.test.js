const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, isoWeek, linesOf } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = typeof i.value === 'function' ? i.value() : i.value;
base.weekOf = '2026-12-17';
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('the week of Thu 17 Dec 2026 is Mon 14 to Sun 20 Dec, ISO week 51', () => {
  const r = run({});
  assert.equal(item(r, 'Week 51 of 2026'), 'Mon 14 Dec 2026 to Sun 20 Dec 2026');
  assert.equal(item(r, 'Questions answered'), '0 of 6');
  assert.equal(item(r, 'Average rating'), 'Not rated yet');
  assert.equal(r.filename, 'weekly-review-2026-12-14.md');
  assert.equal(item(run({ weekOf: '2026-12-20' }), 'Week 51 of 2026'), 'Mon 14 Dec 2026 to Sun 20 Dec 2026'); // Sunday belongs to the same week
});

test('ISO week numbers at year ends (reference: ISO 8601 calendars)', () => {
  assert.deepEqual(isoWeek(L.parseDate('2021-01-03')), { week: 53, year: 2020 });
  assert.deepEqual(isoWeek(L.parseDate('2024-12-30')), { week: 1, year: 2025 });
  assert.deepEqual(isoWeek(L.parseDate('2026-01-01')), { week: 1, year: 2026 });
});

test('answers and ratings by hand: average (7 + 5 + 8 + 6) / 4 = 6.5, health lowest', () => {
  const r = run({ wins: '- Finished the tax return\n\n2. Walked 4 days', next: 'Client proposal\nDentist\nCall Ami', rWork: '7', rHealth: '5', rFamily: '8', rMoney: '6' });
  assert.equal(item(r, 'Questions answered'), '2 of 6');
  assert.equal(item(r, 'Average rating'), '6.5 / 10 over 4 areas');
  assert.equal(item(r, 'Needs the most care'), 'Health (5/10)');
  assert.equal(item(r, 'Priorities for next week'), 'Client proposal; Dentist; Call Ami');
  assert.match(r.text, /^# Weekly review: week 51, Mon 14 Dec 2026 to Sun 20 Dec 2026\n\n## What went well this week\?\n\n- Finished the tax return\n- Walked 4 days\n/);
  assert.match(r.text, /## Top three priorities for next week\n\n1\. Client proposal\n2\. Dentist\n3\. Call Ami\n/);
  assert.match(r.text, /- Growth and faith: not rated\n$/);
  assert.deepEqual(r.bars.map(b => b.display), ['7/10', '5/10', '8/10', '6/10']);
});

test('more than three priorities is pointed out; list markers are cleaned', () => {
  assert.equal(item(run({ next: 'a\nb\nc\nd' }), 'Priorities for next week'), '4 listed: choose the top three');
  assert.deepEqual(linesOf('* one\n1) two\n•three\n  \n'), ['one', 'two', 'three']);
});

test('refuses ratings outside 1 to 10 and a bad date, with a friendly message', () => {
  assert.throws(() => run({ rWork: '11' }), /at most 10/);
  assert.throws(() => run({ rHealth: '0' }), /at least 1/);
  assert.throws(() => run({ rMoney: 'good' }), /valid number for the money rating/);
  assert.throws(() => run({ rFamily: '7.5' }), /whole number/);
  assert.throws(() => run({ weekOf: '17-12-2026' }), /valid date/);
});
