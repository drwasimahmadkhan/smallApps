const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseLocal, dur, clock } = require('./logic.js');
const base = { plan: '16', hours: '15', start: '2026-12-16T20:00', live: false };
const run = (o, nowText) => { clock.now = () => parseLocal(nowText, 'now'); return spec.compute(Object.assign({}, base, o)); };

test('16:8 started Wed 16 Dec 2026 at 20:00, checked at 06:30 next morning (by hand)', () => {
  const r = run({}, '2026-12-17 06:30');
  // 10.5 h done of 16 h = 65.6%, 5.5 h to go, fast ends Thu 12:00, eating until 20:00
  assert.deepEqual(r.items.map(i => i.value), ['5:30:00 to go', 'Thu 17 Dec, 12:00', 'Thu 17 Dec, 20:00', 'Wed 16 Dec, 20:00']);
  assert.equal(r.items[0].label, 'FASTING · 10:30:00 done');
  assert.equal(r.items[2].label, 'Eating window (8 h) closes');
  assert.equal(r.bars[0].display, '65.6%');
  assert.deepEqual(r.table.rows[1], ['Thu 17 Dec, 20:00', 'Fri 18 Dec, 12:00', 'Fri 18 Dec, 20:00']);
});

test('eating window, finished, not started, and month/year boundaries', () => {
  const e = run({}, '2026-12-17 13:15');
  assert.deepEqual([e.items[0].label, e.items[0].value], ['FAST COMPLETE · eating window open', 'closes in 6:45:00 (at 20:00)']);
  assert.equal(e.bars[0].display, '100.0%');
  assert.equal(run({}, '2026-12-17 21:00').items[0].value, 'the eating window closed at Thu 17 Dec, 20:00');
  assert.equal(run({}, '2026-12-16 19:00').items[0].value, '1:00:00');
  // 18:6 from 31 Dec 2026 22:00 ends 1 Jan 2027 16:00 (a Friday)
  assert.equal(run({ plan: '18', start: '2026-12-31T22:00' }, '2027-01-01 08:00').items[1].value, 'Fri 1 Jan, 16:00');
});

test('own hours: a 36-hour fast has no daily eating window', () => {
  const r = run({ plan: 'custom', hours: '36' }, '2026-12-17 20:00');
  assert.deepEqual([r.items[0].label, r.items[0].value], ['FASTING · 24:00:00 done', '12:00:00 to go']);
  assert.equal(r.items[2].value, 'none: this fast is 24 hours or longer');
  assert.equal(r.table, undefined);
  assert.equal(run({ plan: 'custom', hours: '13.5' }, '2026-12-17 06:30').items[1].value, 'Thu 17 Dec, 09:30');
  assert.equal(dur(90061000), '25:01:01');
  assert.equal(parseLocal('2026-12-16T20:00:30', 'x'), parseLocal('2026-12-16 20:00', 'x'));
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ start: '' }, '2026-12-17 06:30'), /date and time/);
  assert.throws(() => run({ start: '2026-02-30T20:00' }, '2026-12-17 06:30'), /not a real calendar date/);
  assert.throws(() => run({ start: '2026-12-16T24:30' }, '2026-12-17 06:30'), /impossible time of day/);
  assert.throws(() => run({ plan: 'keto' }, '2026-12-17 06:30'), /Choose a valid plan/);
  assert.throws(() => run({ plan: 'custom', hours: 'sixteen' }, '2026-12-17 06:30'), /valid number/);
  assert.throws(() => run({ plan: 'custom', hours: '100' }, '2026-12-17 06:30'), /at most 72/);
  assert.throws(() => run({ plan: 'custom', hours: '0' }, '2026-12-17 06:30'), /at least 1/);
  assert.throws(() => run({ start: '2026-10-01T20:00' }, '2026-12-17 06:30'), /more than 30 days ago/);
  assert.throws(() => run({ start: '2027-01-01T20:00' }, '2026-12-17 06:30'), /more than 7 days from now/);
});
