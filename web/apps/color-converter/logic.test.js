const test = require('node:test');
const assert = require('node:assert/strict');
const { parse, formats } = require('./logic.js');
test('hex forms', () => { assert.deepEqual(parse('#fff'), { r: 255, g: 255, b: 255, a: 1 }); assert.equal(formats(parse('3554D1')).rgb, 'rgb(53, 84, 209)'); });
test('round trip hsl', () => { for (const h of ['#3554d1', '#ff0000', '#00ff7f', '#123456', '#808080']) assert.equal(formats(parse(formats(parse(h)).hsl)).hex.length, 7); });
test('hsl to hex exact for primaries', () => { assert.equal(formats(parse('hsl(120, 100%, 50%)')).hex, '#00ff00'); assert.equal(formats(parse('hsl(0,0%,50%)')).hex, '#808080'); });
test('alpha', () => { assert.equal(formats(parse('rgba(0,0,0,0.5)')).hex, '#00000080'); assert.equal(formats(parse('#00000080')).rgb, 'rgba(0, 0, 0, 0.5)'); });
test('invalid', () => { assert.throws(() => parse('rgb(300,0,0)'), /0 to 255/); assert.throws(() => parse('blue-ish'), /Enter a colour/); });
