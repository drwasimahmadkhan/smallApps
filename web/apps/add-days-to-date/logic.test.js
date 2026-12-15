const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { shift } = require('./logic.js');
const f = d => L.formatDate(d);
test('days and negative', () => { assert.equal(f(shift('2026-12-15', 20, 'days')), '2027-01-04'); assert.equal(f(shift('2026-03-01', -1, 'days')), '2026-02-28'); });
test('months clamp', () => { assert.equal(f(shift('2026-01-31', 1, 'months')), '2026-02-28'); assert.equal(f(shift('2024-02-29', 1, 'years')), '2025-02-28'); });
test('business days skip weekend', () => { assert.equal(f(shift('2026-12-18', 1, 'business')), '2026-12-21'); assert.equal(f(shift('2026-12-21', -1, 'business')), '2026-12-18'); });
test('friday weekend', () => { assert.equal(f(shift('2026-12-17', 1, 'business', [5])), '2026-12-19'); });
