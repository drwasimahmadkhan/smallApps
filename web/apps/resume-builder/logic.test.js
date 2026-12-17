const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const jobs = 'Accounts Officer | Sunrise Textiles | 2022-07 - present | Lahore\n- Cut month-end closing from 10 days to 6\nAccounts Assistant | Indus Garments | Aug 2019 to 12/2021\n- Reconciled 4 bank accounts';
const base = { name: 'Ayesha Khan', headline: 'Accountant', email: 'ayesha@example.com', phone: '0300-1234567', city: 'Lahore', link: '', summary: '', jobs,
  education: 'B.Com | University of the Punjab | 2019 | CGPA 3.4', skills: 'Excel, QuickBooks', languages: 'English, Urdu', certs: '', asOf: '2026-12-17', format: 'text' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('months read in four ways', () => {
  const m = 2021 * 12 + 2;
  assert.equal(app.parseMonth('2021-03', 'x'), m);
  assert.equal(app.parseMonth('03/2021', 'x'), m);
  assert.equal(app.parseMonth('March 2021', 'x'), m);
  assert.equal(app.parseMonth('Mar. 2021', 'x'), m);
  assert.equal(app.parseMonth('Sept 2021', 'x'), 2021 * 12 + 8);
});
test('experience by hand: Jul 2022 to Dec 2026 is 54 months, Aug 2019 to Dec 2021 is 29: 6 years 11 months, gap Jan to Jun 2022', () => {
  const r = run({});
  assert.equal(r.items[0].value, '6 years 11 months (overlapping jobs counted once)');
  assert.equal(r.items[1].value, 'Jan 2022 to Jun 2022 (6 months): be ready to explain');
  // overlapping jobs count once; back-to-back jobs leave no gap
  const p = (a, b) => ({ start: app.parseMonth(a, 'x'), end: app.parseMonth(b, 'x') });
  assert.deepEqual(app.experience([p('2020-01', '2020-12'), p('2020-06', '2021-05')]), { months: 17, gaps: [] });
  assert.deepEqual(app.experience([p('2020-01', '2020-12'), p('2021-01', '2021-01')]), { months: 13, gaps: [] });
  assert.deepEqual(app.experience([p('2020-01', '2020-01'), p('2020-07', '2020-07')]).gaps, []); // Feb-Jun: 5 months, not flagged
  assert.equal(app.experience([p('2020-01', '2020-01'), p('2020-08', '2020-08')]).gaps[0].months, 6); // Feb-Jul
});
test('the text resume: newest job first, dates right-aligned to 78 characters', () => {
  const r = run({ jobs: 'Assistant | Indus | 2019-08 - 2021-12\nOfficer | Sunrise | 2022-07 - present' });
  const lines = r.text.split('\n');
  const officer = lines.find(l => l.startsWith('Officer, Sunrise'));
  assert.equal(officer, 'Officer, Sunrise' + ' '.repeat(78 - 16 - 18) + 'Jul 2022 - Present');
  assert.ok(lines.indexOf(officer) < lines.findIndex(l => l.startsWith('Assistant, Indus')));
  assert.equal(lines.find(l => l.startsWith('B.Com')), 'B.Com, University of the Punjab (CGPA 3.4)'.padEnd(74) + '2019');
  assert.match(r.items[2].value, /^\d+ lines: fits on one page$/);
});
test('HTML page escapes every value and carries print settings', () => {
  const r = run({ format: 'html', name: 'Ali <script>alert(1)</script>', summary: 'Tea & biscuits' });
  assert.ok(r.text.includes('<h1>Ali &lt;script&gt;alert(1)&lt;/script&gt;</h1>'));
  assert.ok(!r.text.includes('<script>'));
  assert.ok(r.text.includes('<p>Tea &amp; biscuits</p>'));
  assert.ok(r.text.includes('@page{size:A4'));
  assert.equal(r.filename, 'resume.html');
});
test('refuses impossible dates and malformed lines with a friendly message', () => {
  assert.throws(() => run({ jobs: 'A | B | 2023-05 - 2022-01' }), /end is before the start/);
  assert.throws(() => run({ jobs: 'A | B | 2027-05 - present' }), /start is in the future/);
  assert.throws(() => run({ jobs: 'A | B | 2023-05 - 2027-01' }), /end is in the future/);
  assert.throws(() => run({ jobs: 'A | B | 2023-13 - present' }), /month must be 1 to 12/);
  assert.throws(() => run({ jobs: 'A | B | Smarch 2023 - present' }), /not a month name/);
  assert.throws(() => run({ jobs: 'A | B | 2023' }), /start - end/);
  assert.throws(() => run({ jobs: '- a point with no job' }), /needs a job line above/);
  assert.throws(() => run({ jobs: 'Just a role' }), /Role \| Company/);
  assert.throws(() => run({ education: 'BSc | LUMS | last year' }), /year should be like 2019/);
  assert.throws(() => run({ email: 'ayesha@', phone: '' }), /email address does not look right/);
  assert.throws(() => run({ email: '', phone: '' }), /email address or a phone/);
  assert.throws(() => run({ name: '' }), /Write your name/);
  assert.throws(() => run({ asOf: '2026-02-30' }), /not a real calendar date/);
});
