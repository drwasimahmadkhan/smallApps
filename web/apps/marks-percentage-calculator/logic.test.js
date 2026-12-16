const test = require('node:test');
const assert = require('node:assert/strict');
const { calc, grade, spec } = require('./logic.js');

test('935 / 1100 = 85%, grade A, 55 more for 90% (990)', () => { const r = calc(935, 1100, 90); assert.equal(r.pct, 85); assert.equal(r.grade, 'A'); assert.equal(r.needForTarget, 55); });
test('grade edges', () => { assert.equal(grade(90), 'A+'); assert.equal(grade(39.99), 'F'); assert.equal(grade(40), 'E'); });
test('subject-wise marks add up: 78/100 + 45/50 + 60/75 = 183/225 = 81.33%', () => {
  const r = spec.compute({ obtained: '', total: '', target: '', subjects: [{ name: 'Maths', got: '78', of: '100' }, { name: 'Urdu', got: '45', of: '50' }, { name: 'Science', got: '60', of: '75' }] });
  assert.equal(r.items[0].value, '81.33%');
  assert.equal(r.items[2].value, '183 / 225');
  assert.deepEqual(r.table.rows[1], ['Urdu', '45 / 50', '90.00%', 'A+']);
});
test('target already reached', () => {
  const r = spec.compute({ obtained: '935', total: '1100', target: '80', subjects: [] });
  assert.equal(r.items[3].value, 'None, already reached');
});
test('obtained over total and bad input refused', () => {
  assert.throws(() => calc(11, 10, 0), /cannot be more/);
  assert.throws(() => spec.compute({ obtained: '50', total: '0', target: '', subjects: [] }), /greater than 0/);
  assert.throws(() => spec.compute({ subjects: [{ name: 'Maths', got: '110', of: '100' }], target: '' }), /Maths: obtained/);
});
