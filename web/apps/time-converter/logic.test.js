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
