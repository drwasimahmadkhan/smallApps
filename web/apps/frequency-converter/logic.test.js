const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, toHz, si } = require('./logic.js');
const run = o => spec.compute(Object.assign({ value: '100', unit: 'mhz', wave: 'radio' }, o));

test('100 MHz (FM radio) = 100,000 kHz = 0.1 GHz, period 10 ns, wavelength 299,792,458 / 1e8 = 2.998 m, quarter 74.95 cm', () => {
  const r = run({});
  assert.equal(r.items[0].value, '100,000,000 Hz');
  assert.equal(r.items[1].value, '100,000 kHz');
  assert.equal(r.items[3].value, '0.1 GHz');
  assert.equal(r.items[4].value, '10 ns');
  assert.equal(r.items[5].value, '2.998 m');
  assert.equal(r.items[6].value, '74.95 cm');
});

test('sound: 343 m/s at 1 kHz is 34.3 cm; 50 Hz mains has a 20 ms period', () => {
  const r = run({ value: '1', unit: 'khz', wave: 'sound' });
  assert.equal(r.items[5].value, '34.3 cm');
  assert.equal(r.items.length, 6); // no antenna line for sound
  assert.equal(run({ value: '50', unit: 'hz' }).items[4].value, '20 ms');
});

test('period and rpm units: 20 ms = 50 Hz, 3000 rpm = 50 Hz, 2.4 GHz = 2.4e9 Hz', () => {
  assert.equal(toHz(20, 'ms'), 50);
  assert.equal(toHz(3000, 'rpm'), 50);
  assert.equal(toHz(2.4, 'ghz'), 2.4e9);
  assert.equal(si(0.000001, 's'), '1 µs');
  assert.equal(si(1500, 's'), '1,500 s');
  assert.equal(require('./logic.js').len(1500), '1.5 km');
});

test('refuses zero, negative, text, unknown units and absurd values', () => {
  assert.throws(() => run({ value: '0' }), /greater than 0/);
  assert.throws(() => run({ value: '-3' }), /greater than 0/);
  assert.throws(() => run({ value: '1e400' }), /valid number/);
  assert.throws(() => run({ value: 'loud' }), /valid number/);
  assert.throws(() => run({ unit: 'valueOf' }), /valid unit/);
  assert.throws(() => run({ value: '1e9', unit: 'thz' }), /beyond/);
});
