const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const qs = [{ q: 'How was the food?', type: 'rating', options: '' }, { q: 'Ready on time?', type: 'yesno', options: '' },
  { q: 'How did you order?', type: 'choice', options: 'Dine-in / Takeaway, Delivery' }, { q: 'Recommend us?', type: 'nps', options: '' }, { q: 'Ideas?', type: 'text', options: '' }];
const base = { business: 'Chai Point', title: 'Your feedback', intro: '', questions: qs, textLines: '2', width: '70', dateLine: false, contact: false };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('the printed form by hand', () => {
  const r = run({});
  assert.equal(r.text, [
    '                              CHAI POINT', '                            Your feedback', '',
    '1. How was the food?', '   Poor  [1]  [2]  [3]  [4]  [5]  Excellent', '',
    '2. Ready on time?', '   [ ] Yes   [ ] No', '',
    '3. How did you order?', '   [ ] Dine-in   [ ] Takeaway   [ ] Delivery', '',
    '4. Recommend us?', '   Not likely [0] [1] [2] [3] [4] [5] [6] [7] [8] [9] [10] Very likely', '',
    '5. Ideas?', '   ' + '_'.repeat(67), '   ' + '_'.repeat(67), '',
    '              Thank you! Please hand this to our staff.'].join('\n'));
});
test('time by hand: 10 + 5 + 10 + 10 + 45 = 80 seconds; 20 lines fit on one A4 page', () => {
  const r = run({});
  assert.equal(r.items[0].value, '5');
  assert.equal(r.items[1].value, '1 min 20 sec');
  assert.equal(r.items[2].value, '20 lines: fits on one A4 page');
  assert.deepEqual(r.table.rows[2], ['Q3', 'How did you order?', 'Dine-in / Takeaway / Delivery']);
  assert.deepEqual(r.table.rows[3], ['Q4', 'Recommend us?', '0 to 10']);
});
test('narrow forms wrap every line to the width; long forms are told to cut', () => {
  const r = run({ width: '40', dateLine: true, contact: true });
  assert.ok(r.text.split('\n').every(l => l.length <= 40));
  // 3 + "Not likely" = 13, each " [k]" adds 4: [5] ends at 37, [6] would reach 41
  assert.match(r.text, /\n {3}Not likely \[0\] \[1\] \[2\] \[3\] \[4\] \[5\]\n {3}\[6\] \[7\] \[8\] \[9\] \[10\] Very likely\n/);
  const many = run({ questions: Array.from({ length: 25 }, (_, i) => ({ q: 'Question ' + i, type: 'text' })), textLines: '3' });
  assert.match(many.items[2].value, /about 3 A4 pages/); // 25 x (blank + question + 3 lines) + 4 = 129 lines
  assert.equal(many.items[1].value, '18 min 45 sec');
});
test('boxes wrap after an indent', () => {
  assert.deepEqual(app.boxes(['[ ] Yes', '[ ] No', '[ ] Maybe'], 20, 3), ['   [ ] Yes   [ ] No', '   [ ] Maybe']);
});
test('refuses bad questions, options and sizes with a friendly message', () => {
  assert.throws(() => run({ questions: [{ q: 'Pick', type: 'choice', options: 'Only one' }] }), /2 to 8 options/);
  assert.throws(() => run({ questions: [{ q: '', type: 'rating', options: 'x' }] }), /write the question/);
  assert.throws(() => run({ questions: [{ q: 'Q', type: 'stars' }] }), /valid answer type/);
  assert.throws(() => run({ questions: [] }), /at least one question/);
  assert.throws(() => run({ width: '30' }), /at least 40/);
  assert.throws(() => run({ textLines: 'two' }), /valid number for Lines for written answers/);
  assert.throws(() => run({ business: '' }), /business name/);
  assert.throws(() => run({ questions: Array.from({ length: 26 }, () => ({ q: 'Q', type: 'yesno' })) }), /25 questions or fewer/);
});
