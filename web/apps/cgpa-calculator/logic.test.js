const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, cgpa } = require('./logic.js');
const semesters = [{ name: 'Semester 1', gpa: '3.20', credits: '18' }, { name: 'Semester 2', gpa: '3.50', credits: '17' }, { name: 'Semester 3', gpa: '2.80', credits: '15' }];
const run = o => spec.compute(Object.assign({ semesters, scale: '4', target: '', remaining: '' }, o));

test('by hand: (3.2x18 + 3.5x17 + 2.8x15) / 50 = (57.6 + 59.5 + 42) / 50 = 159.1 / 50 = 3.18', () => {
  const r = run({});
  assert.equal(r.items[0].value, '3.18 / 4.0');
  assert.equal(r.items[1].value, '50');
  assert.equal(r.items[2].value, '159.1');
  assert.equal(r.items[3].value, '3.17'); // plain average 9.5 / 3 = 3.1667 differs from the CGPA
  assert.equal(r.table.rows[1][4], '3.35'); // after two semesters: 117.1 / 35 = 3.3457
});

test('needed GPA: (3.3 x 70 - 159.1) / 20 = 71.9 / 20 = 3.595 -> 3.60', () => {
  const r = run({ target: '3.3', remaining: '20' });
  assert.equal(r.items[4].value, '3.60 average over the next 20 credit hours');
  assert.ok(Math.abs(cgpa([{ gpa: 3, credits: 3 }, { gpa: 4, credits: 1 }]).cgpa - 3.25) < 1e-12);
});

test('unreachable and already secured targets are explained', () => {
  // 3.9 over 60 credits needs 7.49 in the last 10: best is (159.1 + 40) / 60 = 3.32
  assert.match(run({ target: '3.9', remaining: '10' }).items[4].value, /^Not reachable: you would need 7\.49, above 4\.0\. The best possible final CGPA is 3\.32\./);
  // 2.5 needs (150 - 159.1) / 10 < 0: already secured, worst case 159.1 / 60 = 2.65
  assert.match(run({ target: '2.5', remaining: '10' }).items[4].value, /^Already secured.*2\.65\.$/);
});

test('10-point scale accepts GPAs up to 10', () => {
  const r = spec.compute({ semesters: [{ gpa: '8.5', credits: '20' }, { gpa: '9', credits: '20' }], scale: '10', target: '', remaining: '' });
  assert.equal(r.items[0].value, '8.75 / 10.0');
  assert.equal(r.table.rows[0][0], 'Semester 1');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ semesters: [{ gpa: '4.2', credits: '18' }] }), /at most 4/);
  assert.throws(() => run({ semesters: [{ gpa: '3.1', credits: '0' }] }), /greater than 0/);
  assert.throws(() => run({ semesters: [{ gpa: 'A', credits: '3' }] }), /valid number for Row 1 GPA/);
  assert.throws(() => run({ semesters: [{ gpa: '0x3', credits: '3' }] }), /valid number/);
  assert.throws(() => run({ semesters: [] }), /at least one semester/);
  assert.throws(() => run({ target: '3.5', remaining: '' }), /both a target CGPA/);
  assert.throws(() => run({ target: '3.5', remaining: '0' }), /greater than 0/);
  assert.throws(() => run({ scale: '7' }), /grading scale/);
});
