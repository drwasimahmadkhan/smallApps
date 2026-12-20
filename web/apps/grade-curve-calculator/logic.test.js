const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseMarks, solve, apply } = require('./logic.js');
const base = { marks: 'Ali, 45\nSara, 62\nBilal, 38\nHina, 71\nUsman, 55', total: '100', target: '60', method: 'add', round: '1', pass: '50' };
const run = o => spec.compute(Object.assign({}, base, o));

test('add: average 271 / 5 = 54.2, so +5.8 each; rounded marks 51, 68, 44, 77, 61 average 60.2', () => {
  const r = run({});
  assert.equal(r.items[1].value, '54.2 / 100 (54.2%)');
  assert.equal(r.items[2].value, '+5.8 marks each');
  assert.deepEqual(r.table.rows.map(x => x[2]), ['51', '68', '44', '77', '61']);
  assert.equal(r.items[0].value, '60.2 / 100 (60.2%)');
  assert.equal(r.items[4].value, '3 before, 4 after, of 5');
});
test('no rounding hits the target exactly; scale is x 60 / 54.2', () => {
  const r = run({ round: 'none', method: 'scale' });
  assert.equal(r.items[0].value, '60 / 100 (60.0%)');
  assert.equal(r.items[2].value, '× 1.107');
  assert.equal(r.table.rows[0][2], '49.82'); // 45 x 1.10701 = 49.815
});
test('close the gap: k = (100 - 60) / (100 - 54.2) = 0.8734, Ali 100 - 55k = 51.97', () => {
  const p = solve([45, 62, 38, 71, 55], 100, 60, 'gap');
  assert.ok(Math.abs(p - 40 / 45.8) < 1e-9);
  assert.ok(Math.abs(apply('gap', 45, p, 100) - 51.9651) < 1e-4);
  assert.equal(apply('gap', 100, p, 100), 100); // full marks stay full
});
test('capping at full marks: 90 and 50 to an average of 85 needs +20 (100 and 70), not +17.5', () => {
  const p = solve([90, 50], 100, 85, 'add');
  assert.ok(Math.abs(p - 20) < 1e-9);
  const r = run({ marks: '90\n50', target: '85', round: 'none' });
  assert.deepEqual(r.table.rows.map(x => x[2]), ['100', '70']);
  assert.match(r.note, /1 student was capped at full marks/);
});
test('marks out of 50, names with spaces, and several marks on one line', () => {
  const s = parseMarks('Muhammad Ali 20\nAyesha: 30\n10 40', 50);
  assert.deepEqual(s.map(x => x.mark), [20, 30, 10, 40]);
  assert.equal(s[0].name, 'Muhammad Ali');
  const r = run({ marks: '20 30 10 40', total: '50', target: '30', pass: '' });
  assert.equal(r.items[2].value, '+5 marks each');
  assert.equal(r.items.length, 4);
});
test('refuses marks above full marks, impossible targets and unreadable lines', () => {
  assert.throws(() => run({ marks: 'Ali, 120' }), /at most 100/);
  assert.throws(() => run({ target: '120' }), /at most 100/);
  assert.throws(() => run({ marks: 'Ali, 0\nSara, 50', method: 'scale', target: '80' }), /between 0 and 50 because students with 0 stay at 0/);
  assert.throws(() => run({ marks: 'Ali, forty' }), /valid number for the mark on line 1/);
  assert.throws(() => run({ marks: '  ' }), /at least one mark/);
  assert.throws(() => run({ method: 'bell' }), /Choose a valid curve/);
  assert.throws(() => run({ total: '0' }), /greater than 0/);
});
