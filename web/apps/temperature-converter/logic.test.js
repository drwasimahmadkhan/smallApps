const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const close = (a, b) => assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), a + ' vs ' + b);
const run = (value, from, change, decimals) => app.spec.compute({ value, from, change: !!change, decimals: decimals || '2' });

test('conversions by hand: 100 °C = 212 °F = 373.15 K; -40 °F = -40 °C', () => {
  const r = app.convert(100, 'c'); close(r.f, 212); close(r.k, 373.15);
  close(app.convert(-40, 'f').c, -40);
  close(app.convert(98.6, 'f').c, 37);
});
test('300 K = 26.85 °C = 80.33 °F; 39.5 °C is 2.5 °C above body temperature', () => {
  const r = run('300', 'k');
  assert.equal(r.items[0].value, '26.85 °C'); assert.equal(r.items[1].value, '80.33 °F');
  assert.equal(run('39.5', 'c').items[3].value, '2.5 °C warmer');
  assert.equal(run('37', 'c').items[3].value, 'Same');
});
test('a change has no offset: +10 °C = +18 °F, -9 °F = -5 °C', () => {
  assert.equal(run('10', 'c', true).items[1].value, '18 °F');
  assert.equal(run('-9', 'f', true, '1').items[0].value, '-5 °C');
});
test('absolute zero and reference table', () => {
  assert.throws(() => app.convert(-300, 'c'), /absolute zero/);
  close(app.convert(0, 'k').c, -273.15);
  assert.deepEqual(run('0', 'c').table.rows[0], ['Absolute zero', '-273.15', '-459.67', '0']);
});
test('rejects text, huge values, bad decimals and unknown units', () => {
  assert.throws(() => run('warm', 'c'), /valid number/);
  assert.throws(() => run('1e12', 'c'), /at most/);
  assert.throws(() => run('1', 'c', false, '9'), /at most 4/);
  assert.throws(() => run('1', 'x'), /Choose a unit/);
});
