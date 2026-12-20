const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseMatrix, det, showFrac, toDecimal } = require('./logic.js');
const run = o => spec.compute(Object.assign({ a: '1 2\n3 4', b: '5 6\n7 8', op: 'add', show: 'frac' }, o));
const rows = r => r.table.rows.map(x => x.slice(1));

test('A + B, A - B and A x B for [[1,2],[3,4]] and [[5,6],[7,8]] by hand', () => {
  assert.deepEqual(rows(run({})), [['6', '8'], ['10', '12']]);
  assert.deepEqual(rows(run({ op: 'sub' })), [['-4', '-4'], ['-4', '-4']]);
  // [1x5+2x7, 1x6+2x8; 3x5+4x7, 3x6+4x8]
  assert.deepEqual(rows(run({ op: 'mul' })), [['19', '22'], ['43', '50']]);
});

test('determinant and inverse of [[1,2],[3,4]]: det -2, inverse [[-2,1],[3/2,-1/2]]', () => {
  const d = run({ op: 'det' });
  assert.equal(d.items[0].value, '-2');
  const inv = run({ op: 'inv' });
  assert.deepEqual(rows(inv), [['-2', '1'], ['3/2', '-1/2']]);
  assert.deepEqual(rows(run({ op: 'inv', show: 'dec' })), [['-2', '1'], ['1.5', '-0.5']]);
  assert.equal(inv.items[1].value, '-2');
});

test('3 x 3: det [[6,1,1],[4,-2,5],[2,8,7]] = -306; diagonal inverse; transpose of 2 x 3', () => {
  assert.equal(showFrac(det(parseMatrix('6 1 1\n4 -2 5\n2 8 7', 'A'))), '-306');
  assert.deepEqual(rows(run({ a: '2 0 0; 0 4 0; 0 0 5', op: 'inv', show: 'dec' })), [['0.5', '0', '0'], ['0', '0.25', '0'], ['0', '0', '0.2']]);
  assert.deepEqual(rows(run({ a: '1, 2, 3\n4, 5, 6', op: 'tr' })), [['1', '4'], ['2', '5'], ['3', '6']]);
  // A pivot of 0 needs a row swap: det [[0,1],[1,0]] = -1
  assert.equal(showFrac(det(parseMatrix('0 1\n1 0', 'A'))), '-1');
  assert.equal(toDecimal({ n: 2n, d: 3n }, 6), '0.666667');
  assert.equal(toDecimal({ n: -1n, d: 3n }, 6), '-0.333333');
});

test('fractions and decimals as entries stay exact', () => {
  // [[1/2, 0.25],[1, 1]]: det = 1/2 - 1/4 = 1/4
  assert.equal(run({ a: '1/2 0.25\n1 1', op: 'det' }).items[0].value, '1/4');
  assert.equal(run({ a: '1/3 1/3\n1/3 1/3', op: 'det' }).items[2].value, 'No: the determinant is 0');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ a: '2 0 1\n1 3 2\n1 1 1', op: 'inv' }), /determinant of A is 0/); // 2(3-2) - 0 + 1(1-3) = 0
  assert.throws(() => run({ a: '1 2 3\n4 5 6', op: 'det' }), /square matrix/);
  assert.throws(() => run({ a: '1 2\n3', op: 'det' }), /row 2 has 1 numbers/);
  assert.throws(() => run({ b: '1 2 3' }), /same size/);
  assert.throws(() => run({ op: 'mul', b: '1 2 3' }), /column count \(2\) to equal B's row count \(1\)/);
  assert.throws(() => run({ a: '1 x\n3 4' }), /row 1, column 2: "x" is not a number/);
  assert.throws(() => run({ a: '1/0 1\n1 1' }), /divides by 0/);
  assert.throws(() => run({ a: '' }), /Enter matrix A/);
  assert.throws(() => run({ a: '1 2 3 4 5 6 7 8 9' }), /at most 8/);
});
