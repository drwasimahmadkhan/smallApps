const test = require('node:test');
const assert = require('node:assert/strict');
const { tilesNeeded, spec } = require('./logic.js');
test('tiles', () => { assert.equal(tilesNeeded(12, 0.36, 10), 37); assert.equal(tilesNeeded(1, 0.25, 0), 4); });
test('boxes and cost', () => { const r = spec.compute({ unit: 'm', l: '4', w: '3', tunit: 'cm', tl: '60', tw: '60', waste: '10', box: '4', price: '2500' }); assert.equal(r.items[2].value, '10 (40 tiles)'); assert.equal(r.items[3].value, '25,000'); });
test('feet and inches', () => { const r = spec.compute({ unit: 'ft', l: '10', w: '10', tunit: 'in', tl: '12', tw: '12', waste: '5', box: '', price: '' }); assert.equal(r.items[0].value, '105'); });
