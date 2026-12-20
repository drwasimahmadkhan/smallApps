const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, covered, readBlocks, clock } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = typeof i.value === 'function' ? i.value() : i.value;
base.date = '2026-12-17';
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;
clock.now = () => new Date(2030, 0, 1, 12, 0); // not the planned day

test('example day by hand: 10 h 30 min planned in a 16 h day, 5 h 30 min free, longest gap 17:00–19:30', () => {
  const r = run({});
  assert.equal(item(r, 'Planned time in your day'), '10 h 30 min of 16 h'); // 60 + 240 + 60 + 180 + 90 min
  assert.equal(item(r, 'Free time'), '5 h 30 min');
  assert.equal(item(r, 'Longest free gap'), '2 h 30 min (17:00–19:30)');
  assert.equal(item(r, 'Clashes'), 'None');
  assert.equal(r.items[0].label, 'Thursday, 17 December 2026');
  assert.deepEqual(r.bars.map(b => [b.label, b.display]), [['Work', '7 h'], ['Health and exercise', '1 h'], ['Meals and breaks', '1 h'], ['Family and friends', '1 h 30 min']]);
});

test('hour grid: 16 rows from 06:00, partial blocks show their own times', () => {
  const r = run({});
  assert.equal(r.table.rows.length, 16);
  assert.deepEqual(r.table.rows[0], ['06:00–07:00', 'Fajr and morning walk', 'Health and exercise']);
  assert.deepEqual(r.table.rows[1], ['07:00–08:00', '·', '']);
  assert.equal(r.table.rows[13][1], 'Family time (19:30–21:00)');
  assert.equal(run({ slot: '30' }).table.rows.length, 32);
});

test('clashes are named and overlapping time is counted once', () => {
  const blocks = base.blocks.concat([{ start: '12:30', end: '13:30', what: 'Client call', category: 'work' }]);
  const r = run({ blocks });
  assert.equal(item(r, 'Clashes'), 'Office work and Client call (12:30–13:00); Client call and Lunch and Zuhr (13:00–13:30)');
  assert.equal(item(r, 'Planned time in your day'), '10 h 30 min of 16 h (overlaps counted once)');
  assert.deepEqual(covered(readBlocks([{ start: '09:00', end: '10:00', what: 'a' }, { start: '09:30', end: '11:00', what: 'b' }, { start: '05:00', end: '06:30', what: 'c' }]), 360, 600), [[360, 390], [540, 600]]);
});

test('right now, blocks outside the day, an empty day', () => {
  clock.now = () => new Date(2026, 11, 17, 10, 15);
  assert.equal(item(run({}), 'Right now (10:15)'), 'Office work until 13:00');
  clock.now = () => new Date(2026, 11, 17, 7, 30);
  assert.equal(item(run({}), 'Right now (07:30)'), 'Free until 09:00 (Office work)');
  clock.now = () => new Date(2030, 0, 1, 12, 0);
  const late = run({ blocks: [{ start: '22:30', end: '24:00', what: 'Reading', category: 'rest' }] });
  assert.match(item(late, 'Outside your day'), /1 block start/);
  assert.equal(late.table.rows.at(-1)[0], '23:00–24:00');
  const empty = run({ blocks: [] });
  assert.equal(item(empty, 'Free time'), '16 h');
  assert.equal(item(empty, 'Longest free gap'), '16 h (06:00–22:00)');
});

test('refuses bad times and blocks with a friendly message', () => {
  const one = b => run({ blocks: [Object.assign({ start: '09:00', end: '10:00', what: 'X', category: 'work' }, b)] });
  assert.throws(() => one({ end: '08:00' }), /Row 1: the end \(08:00\) must be after the start/);
  assert.throws(() => one({ start: '9am' }), /24-hour time/);
  assert.throws(() => one({ start: '24:00', end: '24:00' }), /from 00:00 to 23:59/);
  assert.throws(() => one({ what: '' }), /Row 1: write what you will do/);
  assert.throws(() => one({ category: 'sleep' }), /valid category on row 1/);
  assert.throws(() => run({ dayStart: '22:00', dayEnd: '06:00' }), /end after it starts/);
  assert.throws(() => run({ date: '2026-13-01' }), /not a real calendar date/);
});
