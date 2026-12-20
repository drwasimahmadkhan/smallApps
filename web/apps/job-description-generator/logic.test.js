const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { title: 'Accounts Officer', company: 'Sunrise Textiles', city: 'Faisalabad', type: 'full', mode: 'onsite', salaryMin: '80,000', salaryMax: '1,20,000',
  experience: '2', about: '', duties: 'Record daily sales\nReconcile bank accounts', needs: 'B.Com', nice: '', perks: '', email: 'careers@sunrise.example',
  posted: '2026-12-17', deadline: '2027-01-05' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('salary by hand: 80,000 to 1,20,000 a month is 9,60,000 to 14,40,000 a year; open 14 + 5 = 19 days', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'Rs 80,000 to Rs 1,20,000 a month');
  assert.equal(r.items[1].value, 'Rs 9,60,000 to Rs 14,40,000');
  assert.equal(r.items[2].value, '19 days (closes Tuesday, 5 January 2027)');
  assert.equal(r.items[4].value, 'Nothing flagged');
});
test('one salary figure, or none', () => {
  assert.equal(run({ salaryMax: '' }).items[0].value, 'From Rs 80,000 a month');
  assert.equal(run({ salaryMin: '', salaryMax: '45000' }).items[1].value, 'Rs 5,40,000');
  assert.equal(run({ salaryMin: '50000', salaryMax: '50,000' }).items[0].value, 'Rs 50,000 a month');
  const none = run({ salaryMin: '', salaryMax: '' });
  assert.equal(none.items[0].value, 'Not stated');
  assert.equal(none.items[1].value, 'Not stated');
});
test('the post has every section in order, with experience first under "What you need"', () => {
  const r = run({ perks: 'EOBI', deadline: '' });
  assert.equal(r.text, 'ACCOUNTS OFFICER\nSunrise Textiles | Faisalabad | Full-time | On-site\n\nWhat you will do\n- Record daily sales\n- Reconcile bank accounts\n\n' +
    'What you need\n- 2+ years of relevant experience\n- B.Com\n\nSalary: Rs 80,000 to Rs 1,20,000 a month\n\nWhat we offer\n- EOBI\n\n' +
    'How to apply: email your CV to careers@sunrise.example with "Accounts Officer" in the subject line.');
  assert.equal(r.items[2].value, 'No closing date');
});
test('wording check flags biased or narrowing phrases', () => {
  const flags = app.wordingCheck('We want a young salesman. He must be male only, age limit 30.');
  assert.deepEqual(flags.map(f => f.phrase), ['salesman', 'He', 'young', 'age limit', 'male only']);
  const r = run({ needs: 'Energetic young graduate' });
  assert.equal(r.items[4].value, '1 phrase to rethink (see table)');
  assert.deepEqual(r.table.rows, [['young', 'leave age out; describe the skill instead']]);
  assert.equal(app.wordingCheck('The theme of the shepherd').length, 0); // "he" inside words is not flagged
});
test('refuses wrong salaries, dates and missing parts with a friendly message', () => {
  assert.throws(() => run({ salaryMin: '1,50,000' }), /lowest salary is more than the highest/);
  assert.throws(() => run({ salaryMin: '80k' }), /valid number for Lowest monthly salary/);
  assert.throws(() => run({ salaryMax: '-5' }), /at least 0/);
  assert.throws(() => run({ deadline: '2026-12-01' }), /closing date is before/);
  assert.throws(() => run({ posted: '17/12/2026' }), /valid date/);
  assert.throws(() => run({ duties: '' }), /What you will do/);
  assert.throws(() => run({ needs: ' ' }), /What you need/);
  assert.throws(() => run({ email: 'careers' }), /email address does not look right/);
  assert.throws(() => run({ title: '' }), /job title/);
  assert.throws(() => run({ type: 'valueOf' }), /valid job type/);
  assert.throws(() => run({ experience: '50' }), /at most 40/);
});
