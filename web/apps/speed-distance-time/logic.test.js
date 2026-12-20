const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ what: 'speed', dist: '120', distUnit: 'km', speed: '', speedUnit: 'kmh', time: '1:30' }, o));
const cell = (r, q, u) => r.table.rows.find(x => x[0] === q && x[1] === u)[2];

test('speed: 120 km in 1 h 30 min = 80 km/h = 22.22 m/s = 49.71 mph = 43.2 knots', () => {
  const r = run({});
  assert.equal(r.items[0].value, '80 km/h');
  assert.equal(cell(r, 'Speed', 'm/s'), '22.22');
  assert.equal(cell(r, 'Speed', 'mph'), '49.71'); // 80 / 1.609344
  assert.equal(cell(r, 'Speed', 'knots'), '43.2'); // 80 / 1.852 = 43.196
  assert.equal(r.items[2].value, '0:45 min'); // 60 / 80 km/h = 0.75 min per km
});
test('distance: 60 km/h for 2:15 = 135 km = 83.885 miles', () => {
  const r = run({ what: 'distance', speed: '60', time: '2:15' });
  assert.equal(r.items[0].value, '135 km');
  assert.equal(cell(r, 'Distance', 'miles'), '83.885');
});
test('time: 100 km at 80 km/h = 1:15:00; a marathon at 12 km/h = 3:30:58', () => {
  assert.equal(run({ what: 'time', dist: '100', speed: '80' }).items[0].value, '1:15:00 (h:mm:ss)');
  // 42.195 / 12 = 3.51625 h = 3 h 30 min 58.5 s -> rounds to 59 s
  const m = run({ what: 'time', dist: '42.195', speed: '12' });
  assert.equal(m.items[0].value, '3:30:59 (h:mm:ss)');
  assert.equal(m.items[2].value, '5:00 min');
});
test('decimal hours and mixed units: 10 miles in 0.5 h = 20 mph = 32.19 km/h; 1500 m in 0:04:00 = 6.25 m/s', () => {
  const r = run({ dist: '10', distUnit: 'mi', speedUnit: 'mph', time: '0.5' });
  assert.equal(r.items[0].value, '20 mph');
  assert.equal(cell(r, 'Speed', 'km/h'), '32.19');
  assert.equal(run({ dist: '1500', distUnit: 'm', speedUnit: 'ms', time: '0:04:00' }).items[0].value, '6.25 m/s');
});
test('refuses missing, zero and unreadable values with friendly messages', () => {
  assert.throws(() => run({ time: '' }), /Enter the time/);
  assert.throws(() => run({ time: '1:75' }), /below 60/);
  assert.throws(() => run({ time: 'one hour' }), /valid number for Time/);
  assert.throws(() => run({ time: '0' }), /greater than 0/);
  assert.throws(() => run({ dist: '-5' }), /greater than 0/);
  assert.throws(() => run({ what: 'time', speed: 'fast' }), /valid number for Speed/);
  assert.throws(() => run({ distUnit: 'yard' }), /Choose a valid distance unit/);
  assert.throws(() => run({ dist: '1e9', time: '0:00:01' }), /faster than light/);
});
