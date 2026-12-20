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
  assert.throws(() => run('1', 'x'), /Choose a valid unit/);
  assert.throws(() => run('1', '__proto__'), /Choose a valid unit/);
  assert.throws(() => run('1', 'constructor', true), /Choose a valid unit/);
  assert.throws(() => run('', 'c'), /valid number/);
});
test('lowest possible reading and whole-degree rounding (hand-worked)', () => {
  // -459.67 °F is absolute zero: (-459.67 - 32) x 5/9 = -273.15 °C = 0 K
  const z = run('-459.67', 'f');
  assert.equal(z.items[0].value, '-273.15 °C'); assert.equal(z.items[2].value, '0 K');
  assert.throws(() => run('-459.7', 'f'), /absolute zero/);
  // 36.6 °C = 97.88 °F = 309.75 K; shown to 0 places as 37 / 98 / 310, but still 0.4 °C below 37
  const r = run('36.6', 'c', false, '0');
  assert.deepEqual(r.items.slice(0, 3).map(i => i.value), ['37 °C', '98 °F', '310 K']);
  assert.equal(r.items[3].value, '0.4 °C cooler');
  // a change of 5 K is 5 °C and 9 °F
  assert.deepEqual(run('5', 'k', true).items.slice(0, 3).map(i => i.value), ['5 °C', '9 °F', '5 K']);
});
