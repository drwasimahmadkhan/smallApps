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
  assert.throws(() => run('right', 'deg', 'rad'), /plain number/);
  assert.throws(() => run('', 'deg', 'rad'), /valid number/);
  assert.throws(() => run('1e20', 'deg', 'rad'), /at most/);
  assert.throws(() => run('1', 'deg', 'mil'), /convert to/);
});

test('re-audit: hex, binary and comma-decimal input is refused instead of silently misread', () => {
  assert.throws(() => run('0x10', 'deg', 'rad'), /plain number/);   // was read as 16
  assert.throws(() => run('1,5', 'deg', 'rad'), /plain number/);    // was read as 15
  assert.equal(run('1,800', 'deg', 'turn').items[0].value, '5');     // 1800 / 360
  assert.equal(run('3.6e2', 'deg', 'turn').items[0].value, '1');
});
test('re-audit: 1 radian = 57° 17′ 44.81″ (180/π = 57.2957795°); 200 gradians = 180°', () => {
  const r = run('1', 'rad', 'deg');
  assert.equal(r.items[0].value, '57.29578');
  assert.equal(r.items[1].value, '57° 17′ 44.81″');
  assert.equal(run('200', 'grad', 'deg').items[0].value, '180');
  assert.equal(run('-90', 'deg', 'deg').items[2].value, '270°');
});
