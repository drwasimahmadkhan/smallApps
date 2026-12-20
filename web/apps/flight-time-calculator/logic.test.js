const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, toInstant } = require('./logic.js');
const base = { from: 'Asia/Karachi', depDate: '2026-12-20', depTime: '10:00', to: 'Europe/London', mode: 'arrival', arrDate: '2026-12-20', arrTime: '14:45', duration: '' };
const run = o => spec.compute(Object.assign({}, base, o));

test('Karachi 10:00 (UTC+5) to London 14:45 (UTC+0) in December: 05:00 to 14:45 UTC = 9 h 45 min', () => {
  const r = run({});
  assert.deepEqual(r.items.map(i => i.value), ['9 h 45 min', '2026-12-20 14:45 (same day)', 'Destination is 5 h behind', '2026-12-20 19:45',
    '2026-12-20 05:00 UTC / 2026-12-20 14:45 UTC']);
});

test('from the flight length: Lahore 03:30 on 1 July + 14:30 lands in Toronto (summer time, UTC-4) at 09:00', () => {
  const r = run({ to: 'America/Toronto', depDate: '2026-07-01', depTime: '03:30', mode: 'duration', duration: '14:30' });
  assert.equal(r.items[1].value, '2026-07-01 09:00 (same day)');
  assert.equal(r.items[2].value, 'Destination is 9 h behind');
  // In December Toronto is UTC-5, so the same flight lands an hour earlier on the local clock.
  assert.equal(run({ to: 'America/Toronto', depDate: '2026-12-01', depTime: '03:30', mode: 'duration', duration: '14:30' }).items[1].value, '2026-12-01 08:00 (same day)');
  assert.equal(run({ mode: 'duration', duration: '7:15', to: 'Asia/Dubai', depTime: '23:00' }).items[1].value, '2026-12-21 05:15 (+1 day)');
});

test('across the date line: Auckland 19:30 (UTC+13) + 12 h lands in Los Angeles at 10:30 the same date', () => {
  const r = run({ from: 'Pacific/Auckland', to: 'America/Los_Angeles', depTime: '19:30', mode: 'duration', duration: '12:00' });
  assert.equal(r.items[1].value, '2026-12-20 10:30 (same day)');
  assert.equal(r.items[3].value, '2026-12-21 07:30');
  assert.match(r.note, /earlier local clock time/);
  assert.equal(run({ from: 'Asia/Kathmandu', to: 'Asia/Kolkata', mode: 'duration', duration: '1:30' }).items[2].value, 'Destination is 15 min behind');
});

test('daylight saving: a skipped time is refused; a repeated time uses the earlier one and says so', () => {
  assert.throws(() => toInstant('2026-03-08', '02:30', 'America/New_York', 'departure'), /does not exist in US East .* clocks jump forward/);
  const t = toInstant('2026-11-01', '01:30', 'America/New_York', 'departure');
  assert.equal(new Date(t.ms).toISOString(), '2026-11-01T05:30:00.000Z'); // 01:30 EDT (UTC-4), the first of the two
  assert.equal(t.twice, true);
  assert.match(run({ from: 'America/New_York', depDate: '2026-11-01', depTime: '01:30', mode: 'duration', duration: '2:00' }).note, /happens twice/);
});

test('refuses impossible flights and unreadable times with a clear message', () => {
  assert.throws(() => run({ arrTime: '04:00' }), /not after the departure/);
  assert.throws(() => run({ depTime: '25:00' }), /at most 23/);
  assert.throws(() => run({ depTime: '10.00' }), /24-hour time like 09:05/);
  assert.throws(() => run({ mode: 'duration', duration: '0:00' }), /more than zero/);
  assert.throws(() => run({ arrDate: '2026-12-25' }), /more than 72 hours/);
  assert.throws(() => run({ to: 'Mars/Olympus' }), /valid arrival city/);
  assert.throws(() => run({ depDate: '2026-02-30' }), /not a real calendar date/);
});
