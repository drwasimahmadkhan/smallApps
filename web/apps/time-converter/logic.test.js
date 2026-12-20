const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, breakdown } = require('./logic.js');
const run = (value, from, to) => spec.compute({ value, from, to });

test('defaults: 1 hour = 60 minutes = 3,600 seconds', () => {
  const r = run('1', 'h', 'min');
  assert.deepEqual(r.items[0], { label: 'Minutes', value: '60' });
  assert.deepEqual(r.table.rows.find(x => x[0] === 'Seconds'), ['Seconds', '3,600']);
});
test('36 hours = 2,160 minutes = 1.5 days; 1 year = 365.2425 days', () => {
  assert.equal(run('36', 'h', 'min').items[0].value, '2,160');
  assert.equal(run('36', 'h', 'd').items[0].value, '1.5');
  assert.equal(run('1', 'yr', 'd').items[0].value, '365.2425');
  assert.equal(run('2', 'wk', 'h').items[0].value, '336');
});
test('breakdown: 100,000 s = 1 d 3 h 46 min 40 s', () => {
  assert.equal(breakdown(100000), '1 d 3 h 46 min 40 s');
  assert.equal(breakdown(3661.25), '1 h 1 min 1.25 s');
  assert.equal(run('90', 'min', 'h').items[1].value, '1 h 30 min 0 s');
});
test('rejects negative, text, overflow and unknown units', () => {
  assert.throws(() => run('-1', 'h', 'min'), /at least 0/);
  assert.throws(() => run('soon', 'h', 'min'), /valid number/);
  assert.throws(() => run('1e306', 'yr', 'ms'), /too large/);
  assert.throws(() => run('1', 'h', 'fortnight'), /convert to/);
});
test('hand-worked small and calendar-average values', () => {
  // 1 ms = 0.001 s / 31,556,952 s per year = 3.16887 x 10^-11 years
  assert.equal(run('1', 'ms', 'yr').items[0].value, '3.16887 × 10⁻¹¹');
  // average month = 365.2425 / 12 = 30.436875 days = 2,629,746 s
  assert.equal(run('1', 'mo', 's').items[0].value, '2,629,746');
  assert.equal(run('1', 'mo', 'd').items[0].value, '30.436875');
  // under a minute there is no days/hours breakdown that would round 1 nanosecond to "0 s"
  const tiny = run('1e-9', 's', 'ms');
  assert.equal(tiny.items[0].value, '0.000001');
  assert.equal(tiny.items.find(i => i.label === 'Days, hours, minutes, seconds'), undefined);
  assert.throws(() => run('1', 'fortnight', 'min'), /convert from/);
  assert.throws(() => run('', 'h', 'min'), /valid number/);
});
