const test = require('node:test');
const assert = require('node:assert/strict');
const { cagr, spec } = require('./logic.js');
test('doubling in 5 years ~ 14.87%', () => { assert.ok(Math.abs(cagr(100, 200, 5) - 0.148698) < 1e-5); });
test('loss', () => { assert.ok(cagr(100, 50, 2) < 0); });
test('dates', () => { const r = spec.compute({ start: '100', end: '121', years: '', from: '2021-01-01', to: '2023-01-01' }); assert.match(r.items[0].value, /^10\.0/); });
test('errors', () => { assert.throws(() => cagr(0, 1, 1)); assert.throws(() => spec.compute({ start: '1', end: '2', years: '', from: '2022-01-01', to: '2021-01-01' }), /after/); });
