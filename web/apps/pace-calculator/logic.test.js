const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseTime, hms } = require('./logic.js');
test('parse and format', () => { assert.equal(parseTime('1:02:03', 't'), 3723); assert.equal(parseTime('5:30', 't'), 330); assert.equal(hms(3723), '1:02:03'); assert.equal(hms(330), '5:30'); });
test('pace from 10k in 50 min', () => { assert.equal(spec.compute({ find: 'pace', dist: '10', unit: 'km', time: '50:00', pace: '' }).items[0].value, '5:00'); });
test('time from pace', () => { assert.equal(spec.compute({ find: 'time', dist: '5', unit: 'km', time: '', pace: '6:00' }).items[2].value, '30:00'); });
test('distance', () => { assert.match(spec.compute({ find: 'dist', dist: '', unit: 'km', time: '1:00:00', pace: '6:00' }).items[3].value, /^10.00 km/); });
test('bad time', () => { assert.throws(() => parseTime('5:75', 'pace'), /below 60/); assert.throws(() => parseTime('abc', 'pace'), /h:mm:ss/); });
