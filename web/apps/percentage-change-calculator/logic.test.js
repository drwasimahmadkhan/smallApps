const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, change, perPeriod, readSeries } = require('./logic.js');
const base = { mode: 'two', from: '250', to: '320', periods: '1', series: '1200\n1350\n1280\n1500' };
const run = o => spec.compute(Object.assign({}, base, o));

// Hand working: 250 -> 320 is +70, 70 / 250 = +28%. Back: -70 / 320 = -21.875%.
// Percentage difference: 70 / ((250 + 320) / 2) = 70 / 285 = 24.56%.
test('250 to 320 is a 28% increase; getting back needs a 21.88% fall', () => {
  const r = run({});
  assert.equal(r.items[0].label, 'Increase');
  assert.equal(r.items[0].value, '+28.00%');
  assert.equal(r.items[1].value, '+70');
  assert.equal(r.items[2].value, '1.28 times (128.00% of the old)');
  assert.equal(r.items[3].value, '−21.88%');
  assert.equal(r.items[4].value, '24.56%');
  assert.equal(r.items.length, 5); // one period: no yearly average line
});

test('a 20% fall needs a 25% rise to get back; 100 to 200 over 5 years is 2^(1/5) - 1 = 14.87% a year', () => {
  const r = run({ from: '200', to: '160' });
  assert.equal(r.items[0].label, 'Decrease');
  assert.equal(r.items[0].value, '−20.00%');
  assert.equal(r.items[3].value, '+25.00%');
  const y = run({ from: '100', to: '200', periods: '5' });
  assert.equal(y.items[5].value, '+14.87%');
  assert.ok(Math.abs(perPeriod(100, 200, 5) - 14.8698) < 0.0001);
});

test('zero and negative values: from 0 is not defined, a loss of 50 shrinking to 25 is +50%, equal values are no change', () => {
  const z = run({ from: '0', to: '10' });
  assert.equal(z.items[0].value, 'Not defined: the old value is 0');
  assert.equal(z.items[3].value, '−100.00%');
  assert.equal(change(-50, -25), 50);
  assert.match(run({ from: '-50', to: '-25' }).note, /negative value/);
  assert.equal(run({ from: '5', to: '5' }).items[0].label, 'No change');
  assert.equal(run({ from: '1e-300', to: '1' }).items[0].value, 'Too large to show (the starting value is almost 0)');
});

// Series 1,200 -> 1,350 -> 1,280 -> 1,500: steps +150/1,200 = +12.50%, -70/1,350 = -5.19%, +220/1,280 = +17.19%.
// First to last +300/1,200 = +25%; steady rate 1.25^(1/3) - 1 = 7.72% a step.
test('a series of monthly prices, step by step', () => {
  const r = run({ mode: 'series' });
  assert.equal(r.items[0].value, '+25.00%');
  assert.equal(r.items[2].value, '+7.72%');
  assert.equal(r.items[3].value, '+17.19% (to value 4)');
  assert.equal(r.items[4].value, '−5.19% (to value 3)');
  assert.deepEqual(r.table.rows[1], ['2', '1,350', '+150', '+12.50%']);
  assert.deepEqual(readSeries('1,200, 1,350; 900'), [1200, 1350, 900]);
});

test('refuses blank, words, zero periods, short series and unknown modes', () => {
  assert.throws(() => run({ from: '' }), /valid number for Old value/);
  assert.throws(() => run({ to: 'more' }), /valid number for New value/);
  assert.throws(() => run({ periods: '0' }), /greater than 0/);
  assert.throws(() => run({ mode: 'series', series: '5' }), /at least two values/);
  assert.throws(() => run({ mode: 'series', series: '1 2 x' }), /valid number for value 3/);
  assert.throws(() => run({ mode: 'toString' }), /valid comparison/);
  assert.throws(() => run({ from: '1e16' }), /at most/);
});
