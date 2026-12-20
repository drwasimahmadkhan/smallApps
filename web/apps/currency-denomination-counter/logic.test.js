const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, inWords } = require('./logic.js');

test('numbers in words with lakh and crore', () => {
  assert.equal(inWords(0), 'zero');
  assert.equal(inWords(13970), 'thirteen thousand nine hundred seventy');
  assert.equal(inWords(125000), 'one lakh twenty-five thousand');
  assert.equal(inWords(10000000), 'one crore');
  assert.equal(inWords(250075011), 'twenty-five crore seventy-five thousand eleven');
  assert.equal(inWords(50000000000), 'five thousand crore');
});

test('2 x 5,000 + 3 x 1,000 + 1 x 500 + 4 x 100 + 7 x Rs 10 coins = 13,970', () => {
  const r = spec.compute({ n5000: '2', n1000: '3', n500: '1', n100: '4', c10: '7' });
  assert.equal(r.items[0].value, 'Rs 13,970');
  assert.equal(r.items[1].value, 'Thirteen thousand nine hundred seventy rupees only');
  assert.equal(r.items[2].value, '10 notes = Rs 13,900');
  assert.equal(r.items[3].value, '7 coins = Rs 70');
  assert.deepEqual(r.table.rows[r.table.rows.length - 1], ['Total', '17', '13,970']);
});

test('defaults by hand and the expected-amount check', () => {
  // 10,000 + 13,000 + 3,500 + 2,500 + 200 + 200 + 60 + 120 + 45 + 6 + 4 = 29,635
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  assert.equal(spec.compute(d).items[0].value, 'Rs 29,635');
  const short = spec.compute({ ...d, expected: '30,000' });
  assert.equal(short.items[1].value, 'Short by Rs 365');
  assert.equal(spec.compute({ ...d, expected: '29635' }).items[1].value, 'Matches exactly');
  assert.equal(spec.compute({ ...d, expected: '29,600' }).items[1].value, 'Over by Rs 35');
});

test('empty counter is zero, and the Rs 75 note counts', () => {
  assert.equal(spec.compute({}).items[0].value, 'Rs 0');
  assert.equal(spec.compute({ n75: '3' }).items[0].value, 'Rs 225');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ n500: 'ten' }), /valid number/);
  assert.throws(() => spec.compute({ n500: '2.5' }), /whole number/);
  assert.throws(() => spec.compute({ c1: '-4' }), /at least 0/);
  assert.throws(() => spec.compute({ n100: '1e9' }), /at most/);
  assert.throws(() => spec.compute({ n100: '1', expected: 'abc' }), /Expected amount/);
});
