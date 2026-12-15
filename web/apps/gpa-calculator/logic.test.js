const test = require('node:test');
const assert = require('node:assert/strict');
const { gpa, points } = require('./logic.js');
test('weighted by credits', () => { assert.ok(Math.abs(gpa([{ grade: 'A', credits: 3 }, { grade: 'C', credits: 1 }]).gpa - 3.5) < 1e-9); });
test('numeric points accepted', () => { assert.equal(points('3.5'), 3.5); assert.equal(points('b+'), 3.33); assert.equal(points('5'), null); });
test('bad grade', () => { assert.throws(() => gpa([{ grade: 'Z', credits: 3 }]), /not recognised/); });
test('empty', () => { assert.throws(() => gpa([]), /at least one/); });
