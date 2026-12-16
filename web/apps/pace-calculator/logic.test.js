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
  assert.equal(r.items[4].value, '10.91 km/h');
  assert.deepEqual(r.table.rows[2], ['Half marathon', '2:01:21']); // 3300 x 2.10975^1.06 = 7281 s
  assert.deepEqual(r.table.rows[3], ['Marathon', '4:13:01']); // 15181 s
});
test('miles: a 26.2 mile marathon at 9:00/mile takes 3:55:48', () => {
  assert.equal(spec.compute({ find: 'time', dist: '26.2', unit: 'mi', time: '', pace: '9:00' }).items[2].value, '3:55:48');
  assert.throws(() => spec.compute({ find: 'speed', dist: '1', unit: 'km', time: '1:00', pace: '' }), /what to find/);
});
