const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, navy, category } = require('./logic.js');
const run = o => spec.compute(Object.assign({ sex: 'male', unit: 'cm', height: '178', neck: '38', waist: '86', hip: '', weight: '' }, o));

test('man 178 / 38 / 86 cm: 495 / (1.0324 − 0.19077 log 48 + 0.15456 log 178) − 450 = 17.2%', () => {
  // log10 48 = 1.681241, log10 178 = 2.250420; denominator 1.059495; 495 / 1.059495 = 467.204
  assert.ok(Math.abs(navy('male', 178, 38, 86) - 17.204) < 0.001);
  const r = run({});
  assert.equal(r.items[0].value, '17.2%');
  assert.equal(r.items[1].value, 'Fitness');
});
test('woman 165 / 34 / 76 / 100 cm: log10 142 = 2.152288, = 29.4%, "Average"', () => {
  assert.ok(Math.abs(navy('female', 165, 34, 76, 100) - 29.434) < 0.001);
  const r = run({ sex: 'female', height: '165', neck: '34', waist: '76', hip: '100', weight: '62' });
  assert.equal(r.items[0].value, '29.4%');
  assert.equal(r.items[1].value, 'Average');
  assert.equal(r.items[3].value, '18.2 kg'); // 62 x 0.2943
  assert.equal(r.items[4].value, '43.8 kg');
});
test('inches are converted: 70 / 15 / 34 in = 177.8 / 38.1 / 86.36 cm = 17.4%', () => {
  const r = run({ unit: 'in', height: '70', neck: '15', waist: '34' });
  assert.equal(r.items[0].value, '17.4%');
  assert.match(r.note, /converted to centimetres/);
});
test('ACE bands: men 5.9 essential, 6 athlete, 17.9 fitness, 18 average, 25 obese; women 32 obese', () => {
  assert.equal(category('male', 5.9), 'Essential fat');
  assert.equal(category('male', 6), 'Athletes');
  assert.equal(category('male', 17.9), 'Fitness');
  assert.equal(category('male', 18), 'Average');
  assert.equal(category('male', 25), 'Obese');
  assert.equal(category('female', 32), 'Obese');
});
test('refuses waist not above neck, missing hip for women, odd sizes, text and silly results', () => {
  assert.throws(() => run({ neck: '45', waist: '44' }), /must be bigger than the neck/);
  assert.throws(() => run({ sex: 'female' }), /valid number for Hip/);
  assert.throws(() => run({ height: '30' }), /at least 120/);
  assert.throws(() => run({ unit: 'in', height: '178' }), /at most 90.6/);
  assert.throws(() => run({ neck: 'thin' }), /valid number/);
  assert.throws(() => run({ neck: '20', waist: '200', height: '120' }), /outside what the formula can measure/);
  assert.throws(() => run({ unit: 'mm' }), /Choose a valid unit/);
});
