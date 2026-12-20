const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const parts = [{ name: 'Quizzes', score: '18', max: '20', weight: '10' }, { name: 'Mid-term', score: '32', max: '40', weight: '30' },
  { name: 'Assignments', score: '45', max: '50', weight: '20' }, { name: 'Final exam', score: '', max: '50', weight: '40' }];
const run = o => app.spec.compute(Object.assign({ parts, target: '80', scale: 'hec' }, o));

test('so far: 9 + 24 + 18 = 51 of 60 = 85% (A); 80% needs 29/40 = 72.5% on the final', () => {
  const r = run({});
  assert.equal(r.items[0].value, '85.0%: A (4.0)');
  assert.equal(r.items[1].label, 'Needed on the remaining 40% for 80%');
  assert.equal(r.items[1].value, '72.5% average on what is left');
  assert.equal(r.items[2].value, '51.00 points');
  assert.equal(r.items[3].value, '91.0%');
  assert.deepEqual(r.table.rows[1], ['Mid-term', '32 / 40', '80.0%', '30%', '24.00']);
});
test('all graded: final 30/50 adds 24 -> 75% = B+ on the HEC-style scale, C on the simple one', () => {
  const done = parts.map(p => p.name === 'Final exam' ? Object.assign({}, p, { score: '30' }) : p);
  const r = run({ parts: done });
  assert.equal(r.items[0].value, '75.0%: B+ (3.3)');
  assert.equal(r.items[1].value, 'missed by 5.0 points');
  assert.equal(run({ parts: done, scale: 'simple' }).items[0].value, '75.0%: C (2.0)');
});
test('targets out of reach or already secured; band edges (84.9 is A-, 85 is A)', () => {
  assert.equal(run({ target: '95' }).items[1].value, 'not reachable (would need 110.0%)');
  assert.equal(run({ target: '50' }).items[1].value, 'already secured, even with zero on the rest');
  assert.equal(app.letter('hec', 84.9), 'A- (3.7)');
  assert.equal(app.letter('hec', 85), 'A (4.0)');
  assert.equal(app.letter('hec', 49.99), 'F (0.0)');
});
test('refuses weights that do not add to 100, impossible marks and unreadable numbers', () => {
  assert.throws(() => run({ parts: parts.slice(0, 3) }), /add up to 60%/);
  assert.throws(() => run({ parts: [{ name: 'Mid', score: '45', max: '40', weight: '100' }] }), /more than the total marks/);
  assert.throws(() => run({ parts: [{ name: 'Mid', score: 'A', max: '40', weight: '100' }] }), /valid number for marks obtained for Mid/);
  assert.throws(() => run({ parts: [{ name: 'Mid', score: '', max: '40', weight: '100' }] }), /at least one part/);
  assert.throws(() => run({ parts: [{ name: 'Mid', score: '20', max: '0', weight: '100' }] }), /greater than 0/);
  assert.throws(() => run({ target: '120' }), /at most 100/);
  assert.throws(() => run({ scale: 'gpa' }), /Choose a valid grading scale/);
});
