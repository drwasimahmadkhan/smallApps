const test = require('node:test');
const assert = require('node:assert/strict');
const { ratio, rgb, suggest } = require('./logic.js');
test('black on white is 21', () => { assert.ok(Math.abs(ratio(rgb('#000', 'a'), rgb('#fff', 'b')) - 21) < 1e-9); });
test('known value', () => { assert.ok(Math.abs(ratio(rgb('#777777', 'a'), rgb('#ffffff', 'b')) - 4.48) < 0.01); });
test('suggestion passes', () => { const s = suggest(rgb('#999999', 'a'), rgb('#ffffff', 'b'), 4.5); assert.ok(ratio(rgb(s, 'x'), rgb('#ffffff', 'b')) >= 4.5); });
test('invalid', () => { assert.throws(() => rgb('red', 'Text colour'), /hex colour/); });
