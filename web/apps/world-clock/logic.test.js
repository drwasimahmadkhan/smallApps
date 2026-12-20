const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, offset, diffText, clock } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = JSON.parse(JSON.stringify(i.value));
const run = o => spec.compute(Object.assign({}, base, o));
const WINTER = Date.UTC(2026, 11, 17, 10, 0, 5); // Thu 17 Dec 2026, 10:00:05 UTC
const SUMMER = Date.UTC(2026, 6, 1, 10, 0, 0); //  Wed 1 Jul 2026, 10:00 UTC

test('December by hand: Karachi UTC+5 is 15:00; Dubai 1 h, Riyadh 2 h, London 5 h, New York 10 h behind', () => {
  clock.now = () => WINTER;
  const r = run({});
  assert.equal(r.items[0].value, '15:00:05, Thu 17 Dec');
  assert.deepEqual(r.table.rows.map(x => [x[1], x[3]]), [['14:00:05', '1 h behind'], ['13:00:05', '2 h behind'], ['10:00:05', '5 h behind'], ['05:00:05', '10 h behind']]);
  assert.equal(r.table.rows[3][4], 'Night');
  assert.equal(r.items.at(-1).value, 'UTC+05:00');
});

test('July: daylight saving moves London to 4 h and New York to 9 h behind Karachi', () => {
  clock.now = () => SUMMER;
  const r = run({ seconds: false });
  assert.deepEqual(r.table.rows.slice(2).map(x => [x[1], x[3]]), [['11:00', '4 h behind'], ['06:00', '9 h behind']]);
});

test('half-hour zones, the next day, 12-hour clock and your own names', () => {
  clock.now = () => WINTER;
  const r = run({ format: '12', seconds: false, clocks: [{ zone: 'Asia/Kathmandu', name: '' }, { zone: 'Pacific/Auckland', name: 'Cousin' }, { zone: 'Asia/Tehran', name: '' }] });
  assert.deepEqual(r.table.rows[0].slice(1, 4), ['3:45 pm', 'Thu 17 Dec', '45 min ahead']); // UTC+5:45
  assert.deepEqual(r.table.rows[1].slice(0, 4), ['Cousin (New Zealand (Auckland))', '11:00 pm', 'Thu 17 Dec', '8 h ahead']); // NZDT UTC+13
  assert.deepEqual(r.table.rows[2].slice(1, 4), ['1:30 pm', 'Thu 17 Dec', '1 h 30 min behind']); // Iran UTC+3:30
  clock.now = () => Date.UTC(2026, 11, 17, 12, 0, 0);
  assert.equal(run({ clocks: [{ zone: 'Pacific/Auckland', name: '' }] }).table.rows[0][2], 'Fri 18 Dec (tomorrow)');
  assert.equal(offset(WINTER, 'Australia/Adelaide'), 630); // ACDT UTC+10:30
  assert.equal(diffText(0), 'same time');
});

test('an empty list still shows the home time', () => {
  clock.now = () => WINTER;
  const r = run({ clocks: [{ zone: '', name: '' }] });
  assert.equal(r.table, undefined);
  assert.match(r.items[1].value, /Add city/);
});

test('refuses unknown cities and settings with a friendly message', () => {
  clock.now = () => WINTER;
  assert.throws(() => run({ home: 'Mars/Base' }), /valid home city/);
  assert.throws(() => run({ clocks: [{ zone: 'Asia/Lahore', name: '' }] }), /valid city on row 1/);
  assert.throws(() => run({ clocks: [{ zone: 'Asia/Dubai', name: 'x'.repeat(41) }] }), /under 40 characters/);
  assert.throws(() => run({ format: '36' }), /valid clock format/);
});
