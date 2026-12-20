const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const items = [
  { topic: 'Welcome', owner: 'Hina', minutes: '10', kind: 'inform' },
  { topic: 'Sales figures', owner: 'Omar', minutes: '25', kind: 'discuss' },
  { topic: 'New distributor', owner: 'Hina', minutes: '20', kind: 'decide' },
  { topic: 'Next steps', owner: '', minutes: '5', kind: 'discuss' }];
const base = { title: 'Sales review', date: '2026-12-21', start: '10:00', endBy: '11:00', location: 'Room 2', gap: '5', clock: 'h12', items };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('times: 14:30, 2:30 pm, 12 am and 12 pm read correctly; clock text both ways', () => {
  assert.equal(app.parseTime('14:30', 't'), 870);
  assert.equal(app.parseTime('2:30 PM', 't'), 870);
  assert.equal(app.parseTime('12:00 am', 't'), 0);
  assert.equal(app.parseTime('12 pm', 't'), 720);
  assert.equal(app.clock(870, 'h12'), '2:30 pm');
  assert.equal(app.clock(0, 'h12'), '12:00 am');
  assert.equal(app.clock(1470, 'h24'), '00:30 (next day)');
});
test('by hand: 10:00 start, items 10/25/20/5 min with 5 min gaps end at 11:15, 15 min past 11:00', () => {
  const r = run({});
  assert.deepEqual(r.table.rows.map(x => [x[1], x[2]]), [['10:00 am', '10:10 am'], ['10:15 am', '10:40 am'], ['10:45 am', '11:05 am'], ['11:10 am', '11:15 am']]);
  assert.equal(r.items[0].value, '10:00 am to 11:15 am');
  assert.equal(r.items[1].value, '1 h 15 min (4 items, 15 min of gaps)');
  assert.equal(r.items[2].value, '15 min over: cut or move items');
  assert.equal(r.items[3].value, 'Discuss 30, Decide 20, Inform 10');
  assert.match(r.text, /^SALES REVIEW\nMonday, 21 December 2026 \| 10:00 am to 11:15 am \| Room 2\n/);
  assert.match(r.text, / 4\. 11:10 am  Next steps \(discuss, 5 min\)$/);
});
test('defaults fit an hour exactly; blank rows are skipped', () => {
  const r = run({ gap: '0', items: items.concat([{ topic: '', owner: '', minutes: '' }]) });
  assert.equal(r.items[0].value, '10:00 am to 11:00 am');
  assert.equal(r.items[2].value, 'ends exactly on time');
});
test('an evening meeting past midnight, with a 24-hour clock', () => {
  const r = run({ start: '23:30', endBy: '00:30', gap: '0', clock: 'h24', items: [{ topic: 'Night shift handover', minutes: '45', kind: 'inform' }] });
  assert.equal(r.items[0].value, '23:30 to 00:15 (next day)');
  assert.equal(r.items[2].value, '15 min to spare');
  assert.equal(app.duration(135), '2 h 15 min');
});
test('refuses bad times, minutes and empty agendas with a friendly message', () => {
  assert.throws(() => run({ start: '25:00' }), /hour must be 0 to 23/);
  assert.throws(() => run({ start: '13:00 pm' }), /1 to 12/);
  assert.throws(() => run({ start: 'ten' }), /time like 14:30/);
  assert.throws(() => run({ endBy: '10:00' }), /same as the start/);
  assert.throws(() => run({ items: [{ topic: 'A', minutes: 'ten' }] }), /valid number for the minutes for item 1/);
  assert.throws(() => run({ items: [{ topic: 'A', minutes: '0' }] }), /at least 1/);
  assert.throws(() => run({ items: [{ topic: '', minutes: '10' }] }), /write the topic/);
  assert.throws(() => run({ items: [{ topic: 'A', minutes: '' }] }), /number of minutes/);
  assert.throws(() => run({ items: [] }), /at least one agenda item/);
  assert.throws(() => run({ gap: '-5' }), /at least 0/);
  assert.throws(() => run({ title: '' }), /title/);
  assert.throws(() => run({ date: '2026-02-30' }), /not a real calendar date/);
  assert.throws(() => run({ items: [{ topic: 'A', minutes: '480' }, { topic: 'B', minutes: '480' }, { topic: 'C', minutes: '480' }, { topic: 'D', minutes: '1' }] }), /longer than 24 hours/);
});
