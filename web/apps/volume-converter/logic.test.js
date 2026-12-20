const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const run = (value, from, to) => spec.compute({ value, from, to });

test('defaults: 1 litre = 0.26417205 US gallons and weighs about 1 kg as water', () => {
  const r = run('1', 'l', 'galus');
  assert.deepEqual(r.items[0], { label: 'US gallons', value: '0.26417205' });
  assert.equal(r.items[1].value, '1 kg');
});
test('exact definitions: 1 US gal = 3.785411784 L, 1 UK gal = 4.54609 L', () => {
  assert.equal(run('1', 'galus', 'l').items[0].value, '3.7854118');
  assert.equal(run('1', 'galuk', 'l').items[0].value, '4.54609');
  assert.equal(run('1', 'galuk', 'galus').items[0].value, '1.2009499'); // 4.54609 / 3.785411784
  assert.equal(run('1', 'ft3', 'l').items[0].value, '28.316847');
});
test('kitchen measures: 1 tbsp = 3 tsp, 1 cup = 250 ml, 2 cups = 0.5 L', () => {
  assert.equal(run('1', 'tbsp', 'tsp').items[0].value, '3');
  assert.equal(run('1', 'cup', 'ml').items[0].value, '250');
  assert.equal(run('2', 'cup', 'l').items[0].value, '0.5');
});
test('rejects negative, text, overflow and unknown units', () => {
  assert.throws(() => run('-1', 'l', 'ml'), /at least 0/);
  assert.throws(() => run('lots', 'l', 'ml'), /valid number/);
  assert.throws(() => run('1e307', 'm3', 'tsp'), /too large/);
  assert.throws(() => run('1', 'l', 'barrel'), /convert to/);
});
test('re-audit: US and UK pints, cups and ounces from their legal definitions', () => {
  assert.equal(run('1', 'cupus', 'ml').items[0].value, '236.58824'); // 1 US cup = 8 US fl oz = 236.5882365 ml
  assert.equal(run('1', 'ptus', 'cupus').items[0].value, '2');
  assert.equal(run('1', 'galus', 'floz').items[0].value, '128');
  assert.equal(run('1', 'galuk', 'ptuk').items[0].value, '8');
  assert.equal(run('1', 'ptuk', 'flozuk').items[0].value, '20');
  assert.equal(run('1', 'ptuk', 'ml').items[0].value, '568.26125');
  assert.equal(run('1', 'in3', 'ml').items[0].value, '16.387064'); // (2.54 cm)³
  assert.throws(() => run('1', 'bucket', 'l'), /convert from/);
  assert.throws(() => run('', 'l', 'ml'), /valid number for Value/);
});
