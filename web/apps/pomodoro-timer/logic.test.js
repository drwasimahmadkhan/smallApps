const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, plan, clock } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
base.today = '2026-12-17';
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;
let now = 0;
clock.now = () => now;

test('defaults by hand: 4 × 25 min focus + 3 × 5 min short breaks (none after the last) = 115 min = 1:55:00', () => {
  const r = run({});
  assert.equal(item(r, 'Plan length'), '1:55:00');
  assert.equal(item(r, 'Focus time'), '1 h 40 min in 4 sessions');
  assert.equal(item(r, 'Break time'), '15 min');
  assert.equal(r.table.rows.length, 7);
  assert.deepEqual(r.table.rows[1], [2, 'Short break', '+25:00', '5 min']);
});

test('a long break after every 4th session, and clock times from a start time', () => {
  // 8 sessions: 8 × 25 + 6 × 5 + 1 × 15 = 245 min = 4:05:00; the long break starts after 4 × 25 + 3 × 5 = 115 min
  const r = run({ sessions: '8' });
  assert.equal(item(r, 'Plan length'), '4:05:00');
  assert.deepEqual(r.table.rows[7], [8, 'Long break', '+1:55:00', '15 min']);
  assert.equal(r.table.rows.filter(x => x[1] === 'Long break').length, 1);
  const s = run({ startAt: '09:00' });
  assert.equal(item(s, 'Plan length'), '1:55:00 (09:00 to 10:55)');
  assert.equal(s.table.rows[6][2], '10:30'); // 4th focus: 9:00 + 3 × (25 + 5) min
  assert.equal(item(run({ startAt: '23:00' }), 'Plan length'), '1:55:00 (23:00 to 00:55 (next day))');
  // breaks of 0 minutes are left out of the plan
  assert.deepEqual(plan({ focus: 50, shortBreak: 0, longBreak: 0, longEvery: 2, sessions: 3 }).map(x => [x.kind, x.start]), [['focus', 0], ['focus', 3000], ['focus', 6000]]);
});

test('live timer with a test clock: focus, short break, focused time so far, finish', () => {
  now = 1000000;
  const at = s => { now = 1000000 + s * 1000; return run({ running: true }); };
  assert.equal(at(0).items[0].label, 'FOCUS · session 1 of 4');
  assert.equal(at(10).items[0].value, '24:50');
  const brk = at(1500);
  assert.deepEqual([brk.items[0].label, brk.items[0].value], ['SHORT BREAK', '5:00']);
  assert.equal(item(brk, 'Focus sessions finished'), '1 of 4');
  assert.equal(item(brk, 'Focused so far'), '25:00');
  assert.equal(item(at(1860), 'Focused so far'), '26:00'); // 60 s into focus 2
  assert.equal(item(at(6800), 'Next'), 'Finish');
  assert.equal(at(6900).items[0].label, 'Plan complete');
  run({ running: false }); // unticking resets
  now = 9000000;
  assert.equal(run({ running: true }).items[0].value, '25:00');
  run({ running: false });
});

test('log stats by hand: last 7 days, average, best day and streak', () => {
  const log = [{ date: '2026-12-17', sessions: '6' }, { date: '2026-12-16', sessions: '8' }, { date: '2026-12-15', sessions: '4' }, { date: '2026-12-10', sessions: '6' }, { date: '', sessions: '' }];
  const r = run({ log });
  assert.equal(item(r, 'Last 7 days'), '18 sessions (7 h 30 min at 25 min each)'); // 6 + 8 + 4; 10 Dec is 7 days back
  assert.equal(item(r, 'Daily average (days logged)'), '6 sessions over 4 days');
  assert.equal(item(r, 'Best day'), '8 sessions on 2026-12-16');
  assert.equal(item(r, 'Current streak'), '3 days in a row');
  assert.equal(item(r, 'All logged'), '24 sessions (10 h)');
  assert.equal(item(run({ log, today: '2026-12-18' }), 'Current streak'), '3 days in a row'); // today not logged yet
  assert.equal(item(run({ log, today: '2026-12-19' }), 'Current streak'), '0 days in a row');
  assert.match(item(run({ log: [] }), 'Stats'), /Add a row/);
});

test('refuses bad settings and log rows with a friendly message', () => {
  assert.throws(() => run({ focus: '0' }), /at least 1/);
  assert.throws(() => run({ focus: 'twenty' }), /valid number/);
  assert.throws(() => run({ sessions: '2.5' }), /whole number/);
  assert.throws(() => run({ startAt: '25:00' }), /24-hour time/);
  assert.throws(() => run({ focus: '180', sessions: '10' }), /over 16 hours/); // 10 × 3 h + 9 breaks
  assert.throws(() => run({ log: [{ date: '2026-12-16', sessions: '3' }, { date: '2026-12-16', sessions: '2' }] }), /already on row 1/);
  assert.throws(() => run({ log: [{ date: '2026-12-20', sessions: '3' }] }), /after today/);
  assert.throws(() => run({ log: [{ date: '2026-12-16', sessions: '-1' }] }), /at least 0/);
});
