const test = require('node:test');
const assert = require('node:assert/strict');
const { calc, grade, spec } = require('./logic.js');

test('935 / 1100 = 85%: A+ on the board scale (80%+), A on the 10-point scale; 55 more for 90% (990)', () => { const r = calc(935, 1100, 90); assert.equal(r.pct, 85); assert.equal(r.grade, 'A+'); assert.equal(calc(935, 1100, 90, 'ten').grade, 'A'); assert.equal(r.needForTarget, 55); });
test('grade edges on both scales', () => { assert.equal(grade(90, 'ten'), 'A+'); assert.equal(grade(39.99, 'ten'), 'F'); assert.equal(grade(40, 'ten'), 'E'); assert.equal(grade(33), 'E'); assert.equal(grade(32.99), 'F'); assert.equal(grade(79.99), 'A'); assert.equal(grade(80), 'A+'); });
test('subject-wise marks add up: 78/100 + 45/50 + 60/75 = 183/225 = 81.33%', () => {
  const r = spec.compute({ obtained: '', total: '', target: '', subjects: [{ name: 'Maths', got: '78', of: '100' }, { name: 'Urdu', got: '45', of: '50' }, { name: 'Science', got: '60', of: '75' }] });
  assert.equal(r.items[0].value, '81.33%');
  assert.equal(r.items[2].value, '183 / 225');
  assert.deepEqual(r.table.rows[1], ['Urdu', '45 / 50', '90.00%', 'A+']);
  assert.equal(r.items[1].value, 'A+'); // 81.33% is A+ on the board scale
  assert.equal(r.items[3].value, 'None');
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

test('re-audit: a subject below 33% is flagged even when the overall percentage passes; 16.5 / 50 is exactly 33%', () => {
  const r = spec.compute({ obtained: '', total: '', target: '', subjects: [{ name: 'Maths', got: '30', of: '100' }, { name: 'English', got: '90', of: '100' }, { name: 'Islamiat', got: '16.5', of: '50' }] });
  assert.equal(r.items[0].value, '54.60%'); // 136.5 / 250
  assert.equal(r.items[1].value, 'C');
  assert.equal(r.items[3].value, 'Maths (a board needs a pass in every subject)');
  assert.deepEqual(r.table.rows.map(x => x[3]), ['F', 'A+', 'E']);
  assert.throws(() => spec.compute({ obtained: '10', total: '20', target: '', subjects: [], scale: 'toString' }), /Choose a valid grading scale/);
  assert.throws(() => spec.compute({ obtained: '10', total: '20', target: '120', subjects: [] }), /at most 100/);
});
