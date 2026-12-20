const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const defaults = {};
for (const i of spec.inputs) defaults[i.id] = typeof i.value === 'function' ? '' : JSON.parse(JSON.stringify(i.value));
const run = v => spec.compute(Object.assign({}, defaults, { today: '2026-12-17' }, v));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('defaults by hand: 24 days to 10 Jan 2027; 5 coming, 4 maybe, 3 no reply, 1 not coming', () => {
  const r = run({});
  assert.equal(r.items[0].value, '24 days to go (Sunday, 10 January 2027)'); // 14 days left in December + 10
  assert.equal(item(r, 'Guests'), '5 coming, 4 maybe, 3 no reply, 1 not coming');
  assert.equal(item(r, 'Plan food for'), '9 to 12 people');
  assert.equal(item(r, 'Tasks'), '1 of 4 done, 1 overdue');
});

test('budget: paid amounts replace estimates: 28,000 + 5,500 + 8,000 + 4,000 = 45,500 of 50,000', () => {
  const r = run({});
  assert.equal(item(r, 'Budget planned / paid so far'), 'Rs 45,500 / Rs 33,500');
  assert.equal(item(r, 'Left in the budget'), 'Rs 4,500 (budget Rs 50,000)');
  assert.equal(item(r, 'Cost per expected guest'), 'Rs 5,056'); // 45,500 / 9 = 5,055.56
  const over = run({ budget: '40000' });
  assert.equal(item(over, 'Over the budget'), 'Rs 5,500 (budget Rs 40,000)');
});

test('tasks are sorted by date with overdue, upcoming and after-the-event flags', () => {
  const tasks = defaults.tasks.concat([{ task: 'Confirm headcount', due: '2027-01-12', done: 'no' }, { task: 'Pick a dress', due: '', done: 'no' }]);
  const r = run({ tasks });
  assert.deepEqual(r.table.rows.map(x => x[2]), ['Done', 'overdue by 2 days', 'in 19 days', 'in 22 days', 'After the event!', 'No date']);
  assert.equal(item(r, 'Check these dates'), 'Confirm headcount is due after the event');
  assert.match(r.text, /\[x\] Book the hall by 2026-12-10/);
});

test('empty lists, a blank budget and a past event still give a plan', () => {
  const r = run({ guests: [], tasks: [], costs: [], budget: '', date: '2026-12-01' });
  assert.equal(r.items[0].value, 'was 16 days ago');
  assert.equal(item(r, 'Tasks'), 'none added');
  assert.equal(item(r, 'Left in the budget'), undefined);
  assert.equal(r.table.rows.length, 0);
});

test('refuses bad dates, headcounts and amounts with a friendly message', () => {
  assert.throws(() => run({ date: '2027-02-30' }), /not a real calendar date/);
  assert.throws(() => run({ guests: [{ who: 'Ali', count: '2.5', rsvp: 'yes' }] }), /Ali: people must be a whole number/);
  assert.throws(() => run({ guests: [{ who: 'Ali', count: '2', rsvp: 'perhaps' }] }), /Choose a valid RSVP for Ali/);
  assert.throws(() => run({ costs: [{ item: 'Food', est: 'lots' }] }), /valid number for Food estimate/);
  assert.throws(() => run({ tasks: [{ task: 'Cake', due: '10/01/2027' }] }), /Enter a valid date/);
  assert.throws(() => run({ budget: '-100' }), /at least 0/);
});
