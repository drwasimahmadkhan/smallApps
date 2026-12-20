const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, share, arrange, sessionsInDay } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));

test('sessions that fit in a day by hand: 2 h with 45-min sessions and 10-min breaks = 2 (45 + 10 + 45 = 100 min; 3 would need 155)', () => {
  assert.equal(sessionsInDay(120, 45, 10), 2);
  assert.equal(sessionsInDay(90, 45, 10), 1);
  assert.equal(sessionsInDay(180, 45, 10), 3);
  assert.equal(sessionsInDay(100, 45, 10), 2); // exactly fits
  assert.equal(sessionsInDay(30, 45, 10), 0);
});

test('priority shares by hand: 12 sessions at 5:4:4:3:2 (sum 18) = 3.33, 2.67, 2.67, 2, 1.33 -> 3, 3, 3, 2, 1', () => {
  assert.deepEqual(share(12, [5, 4, 4, 3, 2]), [3, 3, 3, 2, 1]);
  assert.deepEqual(share(10, [4, 2]), [7, 3]); // 6.67 and 3.33
  assert.deepEqual(share(3, [1, 1, 1]), [1, 1, 1]);
  assert.deepEqual(share(1, [1, 3]), [0, 1]);
});

test('defaults: 2+2+2+2+1+3+0 = 12 sessions (9 h) shared 3, 3, 3, 2, 1, each subject on different days', () => {
  const r = run({});
  assert.equal(r.items[0].value, '12 × 45 min = 9 h of study');
  assert.equal(r.items[1].value, 'Mathematics 3, Physics 3, Chemistry 3, English 2, Urdu 1');
  assert.equal(r.items[3].value, 'Mon 20 min, Tue 20 min, Wed 20 min, Thu 20 min, Fri 45 min, Sat 25 min');
  assert.equal(r.table.rows.length, 12);
  assert.deepEqual(r.table.rows[1], ['Monday', '16:55–17:40', 'Physics']);
  const byDay = {};
  for (const [day, , subj] of r.table.rows) { byDay[day] = byDay[day] || []; assert.ok(!byDay[day].includes(subj), `${subj} twice on ${day}`); byDay[day].push(subj); }
  assert.match(r.text, /Sunday +\(free\)/);
});

test('repeats on a day only when unavoidable, and never back to back if another subject is left', () => {
  const days = arrange([4], [3, 1], [5, 1]);
  assert.deepEqual(days, [[0, 1, 0, 0]]);
  const r = run({ subjects: [{ subject: 'Maths', priority: '5' }], hours: '1, 0, 0, 0, 0, 0, 0', len: '30', brk: '0' });
  assert.deepEqual(r.table.rows, [['Monday', '16:00–16:30', 'Maths'], ['Monday', '16:30–17:00', 'Maths']]);
});

test('warns when subjects get no session; refuses a day that would run past midnight', () => {
  const r = run({ hours: '1, 1, 0, 0, 0, 0, 0', len: '60', brk: '0' });
  assert.match(r.note, /Urdu got none/);
  assert.throws(() => run({ hours: '8, 0, 0, 0, 0, 0, 0', start: '20:00' }), /past midnight/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ hours: '2, 2, 2' }), /Give 7 numbers/);
  assert.throws(() => run({ hours: '2, 2, 2, 2, x, 2, 2' }), /valid number for hours on Friday/);
  assert.throws(() => run({ hours: '2, 2, 2, 2, 2, 2, 20' }), /at most 16/);
  assert.throws(() => run({ hours: '0, 0, 0, 0, 0, 0, 0' }), /No 45-minute session fits/);
  assert.throws(() => run({ subjects: [] }), /at least one subject/);
  assert.throws(() => run({ subjects: [{ subject: 'A', priority: '9' }] }), /at most 5/);
  assert.throws(() => run({ subjects: [{ subject: 'A', priority: '3' }, { subject: 'a', priority: '3' }] }), /listed twice/);
  assert.throws(() => run({ start: '25:00' }), /start time/);
  assert.throws(() => run({ len: '50' }), /Choose a valid session length/);
  assert.throws(() => run({ brk: '-5' }), /at least 0/);
});
