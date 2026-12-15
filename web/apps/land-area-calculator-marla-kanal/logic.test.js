const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
test('10 marla is half a kanal', () => { const r = spec.compute({ mode: 'area', value: '10', from: 'marla', marla: '225' }); assert.equal(r.items[1].value, '0.5'); assert.equal(r.items[2].value, '2,250'); });
test('plot 30x75 at 225', () => { const r = spec.compute({ mode: 'plot', len: '30', wid: '75', marla: '225' }); assert.equal(r.items[0].value, '10'); });
test('kanal to revenue acre', () => { const r = spec.compute({ mode: 'area', value: '8', from: 'kanal', marla: '272.25' }); assert.ok(r.table.rows.some(x => x[0].startsWith('Acre (8') && x[1] === '1')); });
