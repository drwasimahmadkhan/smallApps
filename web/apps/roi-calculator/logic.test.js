const test = require('node:test');
const assert = require('node:assert/strict');
const { roi, spec } = require('./logic.js');
test('roi with income and costs', () => { const r = roi(100, 120, 10, 10); assert.equal(r.gain, 20); assert.ok(Math.abs(r.roi - 20 / 110) < 1e-12); });
test('annualized over 2 years', () => { const r = spec.compute({ invested: '100', returned: '121', income: '', costs: '', from: '2021-01-01', to: '2023-01-01' }); assert.match(r.items[2].value, /^10\.0/); });
test('total loss', () => { const r = spec.compute({ invested: '100', returned: '0', income: '', costs: '', from: '2020-01-01', to: '2021-01-01' }); assert.equal(r.items[1].label, 'Loss'); assert.equal(r.items.length, 3); });
