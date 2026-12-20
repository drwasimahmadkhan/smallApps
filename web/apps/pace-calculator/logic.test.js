const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseTime, hms } = require('./logic.js');
test('parse and format', () => { assert.equal(parseTime('1:02:03', 't'), 3723); assert.equal(parseTime('5:30', 't'), 330); assert.equal(hms(3723), '1:02:03'); assert.equal(hms(330), '5:30'); });
test('pace from 10k in 50 min', () => { assert.equal(spec.compute({ find: 'pace', dist: '10', unit: 'km', time: '50:00', pace: '' }).items[0].value, '5:00'); });
test('time from pace', () => { assert.equal(spec.compute({ find: 'time', dist: '5', unit: 'km', time: '', pace: '6:00' }).items[2].value, '30:00'); });
test('distance', () => { assert.match(spec.compute({ find: 'dist', dist: '', unit: 'km', time: '1:00:00', pace: '6:00' }).items[3].value, /^10.00 km/); });
test('bad time', () => { assert.throws(() => parseTime('5:75', 'pace'), /below 60/); assert.throws(() => parseTime('abc', 'pace'), /h:mm:ss/); });
test('defaults by hand: 10 km in 55:00 -> 5:30/km, 8:51/mile, 10.91 km/h; Riegel half 2:01:21', () => {
  const r = spec.compute({ find: 'pace', dist: '10', unit: 'km', time: '55:00', pace: '' });
  assert.equal(r.items[0].value, '5:30');
  assert.equal(r.items[1].value, '8:51'); // 330 s x 1.609344 = 531 s
  assert.equal(r.items[4].value, '10.91 km/h (6.78 mph)');
  assert.deepEqual(r.table.rows[2], ['Half marathon', '2:01:21']); // 3300 x 2.10975^1.06 = 7281 s
  assert.deepEqual(r.table.rows[3], ['Marathon', '4:13:01']); // 15181 s
});
test('miles: a 26.2 mile marathon at 9:00/mile takes 3:55:48', () => {
  assert.equal(spec.compute({ find: 'time', dist: '26.2', unit: 'mi', time: '', pace: '9:00' }).items[2].value, '3:55:48');
  assert.throws(() => spec.compute({ find: 'speed', dist: '1', unit: 'km', time: '1:00', pace: '' }), /what to find/);
});
test('re-audit by hand: 10 km in 55:00 is 10.91 km/h = 6.78 mph; a 1 km run warns that predictions are rough', () => {
  const r = spec.compute({ find: 'pace', dist: '10', unit: 'km', time: '55:00', pace: '' });
  assert.equal(r.items[4].value, '10.91 km/h (6.78 mph)'); // 10.909 / 1.609344 = 6.779
  assert.match(r.note, /train for the longer distance/);
  assert.match(spec.compute({ find: 'pace', dist: '1', unit: 'km', time: '4:00', pace: '' }).note, /very rough/);
});
test('re-audit: distance from time and pace in miles, fractional seconds, and refused inputs', () => {
  // 1:30:00 at 9:00 per mile = 10 miles = 16.09 km
  assert.equal(spec.compute({ find: 'dist', dist: '', unit: 'mi', time: '1:30:00', pace: '9:00' }).items[3].value, '16.09 km (10.00 mi)');
  assert.equal(parseTime('5:30.5', 'pace'), 330.5);
  assert.equal(hms(59.6), '1:00');
  assert.throws(() => spec.compute({ find: 'pace', dist: '-5', unit: 'km', time: '20:00', pace: '' }), /greater than 0/);
  assert.throws(() => spec.compute({ find: 'pace', dist: '5', unit: 'km', time: '0:00', pace: '' }), /more than zero/);
  assert.throws(() => spec.compute({ find: 'pace', dist: '5', unit: 'yards', time: '20:00', pace: '' }), /kilometres or miles/);
  assert.throws(() => spec.compute({ find: 'time', dist: '5', unit: 'km', time: '', pace: '5 min' }), /h:mm:ss/);
});
