const test = require('node:test');
const assert = require('node:assert/strict');
const { wallArea, tins, spec } = require('./logic.js');
test('wall area', () => { assert.ok(Math.abs(wallArea(4, 3.5, 2.7, 1, 1) - (40.5 - 3.4)) < 1e-9); });
test('tins least waste', () => { assert.deepEqual(tins(8.2, [1, 4, 10]), [[4, 2], [1, 1]]); assert.deepEqual(tins(9.5, [1, 4, 10]), [[10, 1]]); assert.deepEqual(tins(0.3, [4]), [[4, 1]]); });
test('compute', () => { const r = spec.compute({ l: '4', w: '3.5', h: '2.7', doors: '1', windows: '1', ceiling: false, coats: '2', cover: '10', sizes: '1, 4, 10' }); assert.equal(r.items[0].value, '8.2 litres'); assert.equal(r.items[1].value, '2 × 4 L + 1 × 1 L'); });
