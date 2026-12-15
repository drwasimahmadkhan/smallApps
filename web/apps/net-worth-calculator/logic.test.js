const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
test('net worth', () => { const r = spec.compute({ assets: [{ name: 'a', amount: '1,000' }, { name: 'b', amount: '' }], debts: [{ name: 'd', amount: '250' }] }); assert.equal(r.items[0].value, '750.00'); assert.equal(r.items[3].value, '25.0%'); assert.equal(r.table.rows.length, 2); });
test('negative net worth and errors', () => { assert.equal(spec.compute({ assets: [], debts: [{ name: 'x', amount: '5' }] }).items[0].value, '-5.00'); assert.throws(() => spec.compute({ assets: [], debts: [] })); assert.throws(() => spec.compute({ assets: [{ name: 'x', amount: '-3' }], debts: [] })); });
