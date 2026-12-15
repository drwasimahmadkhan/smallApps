const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');
const close = (a, b) => assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), a + ' vs ' + b);
test('conversions', () => { const r = app.convert(100, 'c'); close(r.f, 212); close(r.k, 373.15); close(app.convert(-40, 'f').c, -40); });
test('absolute zero', () => { assert.throws(() => app.convert(-300, 'c'), /absolute zero/); close(app.convert(0, 'k').c, -273.15); });
