const test = require('node:test');
const assert = require('node:assert/strict');
const { gpa, points, cgpa, spec } = require('./logic.js');
const courses = [{ name: 'Calculus', grade: 'A', credits: '3' }, { name: 'Physics', grade: 'B+', credits: '4' }, { name: 'English', grade: 'A-', credits: '2' }];

test('weighted by credits: A x3 + C x1 = 14/4 = 3.5', () => { assert.ok(Math.abs(gpa([{ grade: 'A', credits: 3 }, { grade: 'C', credits: 1 }]).gpa - 3.5) < 1e-9); });
test('numeric points and letter grades', () => { assert.equal(points('3.5'), 3.5); assert.equal(points('b+'), 3.33); assert.equal(points('5'), null); });
test('defaults by hand: (4x3 + 3.33x4 + 3.67x2) / 9 = 32.66 / 9 = 3.63', () => {
  const r = spec.compute({ courses, prevGpa: '', prevCredits: '' });
  assert.equal(r.items[0].value, '3.63'); assert.equal(r.items[1].value, '9'); assert.equal(r.items[2].value, '32.66');
});
test('new CGPA: 3.20 over 60 credits plus this semester = (192 + 32.66) / 69 = 3.26', () => {
  assert.ok(Math.abs(cgpa(3.2, 60, { points: 32.66, credits: 9 }) - 224.66 / 69) < 1e-12);
  const r = spec.compute({ courses, prevGpa: '3.2', prevCredits: '60' });
  assert.equal(r.items[1].value, '3.26'); assert.equal(r.items[2].value, '69');
});
test('bad grades, empty list and half-filled CGPA are refused', () => {
  assert.throws(() => gpa([{ grade: 'Z', credits: 3 }]), /not recognised/);
  assert.throws(() => gpa([]), /at least one/);
  assert.throws(() => spec.compute({ courses, prevGpa: '3.1', prevCredits: '' }), /both your previous CGPA/);
  assert.throws(() => spec.compute({ courses, prevGpa: '4.5', prevCredits: '30' }), /at most 4/);
});

test('re-audit: hex or exponent grades and credits are refused; errors name the row you see', () => {
  assert.equal(points('0x3'), null);
  assert.equal(points('1e0'), null);
  assert.equal(points('.5'), 0.5);
  const blank = { name: '', grade: '', credits: '' };
  assert.throws(() => spec.compute({ courses: [blank, courses[0], { name: 'Lab', grade: 'Q', credits: '1' }], prevGpa: '', prevCredits: '' }), /Row 3: grade "Q"/);
  assert.throws(() => spec.compute({ courses: [{ name: 'X', grade: 'A', credits: '0x3' }], prevGpa: '', prevCredits: '' }), /valid number for Row 1 credit hours/);
  assert.throws(() => spec.compute({ courses, prevGpa: '3.2', prevCredits: '0b11' }), /valid number for Credit hours completed/);
  // F counts with its credits: A x3 + F x3 = 12 / 6 = 2.00
  assert.equal(spec.compute({ courses: [{ grade: 'A', credits: '3' }, { grade: 'F', credits: '3' }], prevGpa: '', prevCredits: '' }).items[0].value, '2.00');
});
