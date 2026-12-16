const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, dms, normalise } = require('./logic.js');
const run = (value, from, to) => spec.compute({ value, from, to });

test('defaults: 90° = 1.5707963 rad (π/2) = 100 gradians = 0.25 turn', () => {
  const r = run('90', 'deg', 'rad');
  assert.deepEqual(r.items[0], { label: 'Radians', value: '1.5707963' });
  assert.deepEqual(r.table.rows.find(x => x[0] === 'Gradians'), ['Gradians', '100']);
  assert.deepEqual(r.table.rows.find(x => x[0] === 'Turns'), ['Turns', '0.25']);
});
test('π radians = 180°; 1 turn = 400 gradians', () => {
  assert.equal(run(String(Math.PI), 'rad', 'deg').items[0].value, '180');
  assert.equal(run('1', 'turn', 'grad').items[0].value, '400');
});
test('negative angles: -30.5125° = -30° 30′ 45″, same direction as 329.4875°', () => {
  const r = run('-30.5125', 'deg', 'rad');
  assert.equal(r.items[1].value, '-30° 30′ 45″');
  assert.equal(r.items[2].value, '329.4875°');
  assert.equal(normalise(720), 0);
  assert.equal(dms(12.5), '12° 30′ 0″');
});
test('rejects text, huge values and unknown units', () => {
  assert.throws(() => run('right', 'deg', 'rad'), /valid number/);
  assert.throws(() => run('1e20', 'deg', 'rad'), /at most/);
  assert.throws(() => run('1', 'deg', 'mil'), /convert to/);
});
