const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const DISCLAIMER = 'Check this against the label or your doctor or pharmacist before giving any medicine; this tool only does the arithmetic.';
// Every figure below is a made-up example for the arithmetic, not a dose for any medicine.
const base = { weight: '12', unit: 'kg', mgPerKg: '15', basis: 'dose', dosesPerDay: '4', strengthMg: '120', strengthMl: '5', maxSingle: '1000', maxDaily: '4000', step: '0.2' };
const run = o => app.spec.compute(Object.assign({}, base, o));
const val = (r, label) => r.items.find(i => i.label === label).value;

test('per dose by hand: 15 mg/kg x 12 kg = 180 mg; 120 mg/5 mL is 24 mg/mL so 7.5 mL, 7.4 mL on 0.2 mL marks', () => {
  const r = run({});
  assert.equal(val(r, 'Measure each dose'), '7.4 mL (on 0.2 mL markings)'); // 7.5 / 0.2 = 37.5 -> 37 marks
  assert.equal(val(r, 'Exact volume'), '7.5 mL (before rounding down)');
  assert.equal(val(r, 'Dose each time'), '180 mg (15 mg/kg × 12 kg)');
  assert.equal(val(r, 'The measured volume gives'), '177.6 mg'); // 7.4 x 24
  assert.equal(val(r, 'Daily total'), '720 mg in 4 doses (29.6 mL measured)');
  assert.deepEqual(r.table.rows[0], ['Each dose', '180 mg', '1,000 mg', 'Within: 18.0% of the maximum']);
  assert.match(r.note, /1\.3% less than the exact dose/); // 1 - 177.6/180 = 1.33%
  assert.ok(r.note.startsWith(DISCLAIMER));
  // on 0.5 mL markings 7.5 mL falls exactly on a mark
  const half = run({ step: '0.5' });
  assert.equal(val(half, 'Measure each dose'), '7.5 mL (on 0.5 mL markings)');
  assert.equal(val(half, 'Exact volume'), '7.5 mL (falls exactly on a marking)');
});

test('pounds by hand: 33 lb x 0.45359237 = 14.9685 kg; x 15 mg/kg = 224.53 mg = 9.355 mL, 9.3 mL on 0.1 mL marks', () => {
  const r = run({ weight: '33', unit: 'lb', dosesPerDay: '3', maxSingle: '500', maxDaily: '1500', step: '0.1' });
  assert.equal(val(r, 'Weight used'), '33 lb = 14.97 kg');
  assert.equal(val(r, 'Dose each time'), '224.53 mg (15 mg/kg × 14.97 kg)');
  assert.equal(val(r, 'Exact volume'), '9.355 mL (before rounding down)');
  assert.equal(val(r, 'Measure each dose'), '9.3 mL (on 0.1 mL markings)');
  assert.equal(val(r, 'The measured volume gives'), '223.2 mg'); // 9.3 x 24
  assert.equal(val(r, 'Daily total'), '673.58 mg in 3 doses (27.9 mL measured)'); // 224.528 x 3
});

test('per day split by hand: 40 mg/kg/day x 10 kg = 400 mg a day, 3 doses of 133.33 mg = 2.667 mL of 250 mg/5 mL, 2.6 mL measured', () => {
  const r = run({ weight: '10', mgPerKg: '40', basis: 'day', dosesPerDay: '3', strengthMg: '250', strengthMl: '5', maxSingle: '500', maxDaily: '1000', step: '0.1' });
  assert.equal(val(r, 'Dose each time'), '133.33 mg (40 mg/kg a day × 10 kg ÷ 3 doses)');
  assert.equal(val(r, 'Exact volume'), '2.667 mL (before rounding down)');
  assert.equal(val(r, 'Measure each dose'), '2.6 mL (on 0.1 mL markings)');
  assert.equal(val(r, 'The measured volume gives'), '130 mg'); // 2.6 x 50 mg/mL
  assert.equal(val(r, 'Daily total'), '400 mg in 3 doses (7.8 mL measured)');
  assert.deepEqual(r.table.rows[1], ['Each day', '400 mg', '1,000 mg', 'Within: 40.0% of the maximum']);
  assert.match(r.note, /split into 3 equal doses/);
  assert.match(r.note, /2\.5% less/); // 1 - 130/133.33
});

test('rounding down to the syringe step never loses a mark to floating point (2.4 mL on 0.2 marks is 2.4, not 2.2)', () => {
  assert.deepEqual(app.roundDownToStep(2.4, 0.2), { marks: 12, volume: 2.4 });
  assert.deepEqual(app.roundDownToStep(0.7, 0.1), { marks: 7, volume: 0.7 });
  assert.deepEqual(app.roundDownToStep(2.49, 0.25), { marks: 9, volume: 2.25 });
  const r = run({ weight: '10', mgPerKg: '12', strengthMg: '250', strengthMl: '5' }); // 120 mg x 5 / 250 = 2.4 mL
  assert.equal(val(r, 'Measure each dose'), '2.4 mL (on 0.2 mL markings)');
  // 100 mg/mL drops: 2 mg/kg x 4.5 kg = 9 mg = 0.09 mL, 0.05 on 0.05 mL marks
  const drops = run({ weight: '4.5', mgPerKg: '2', strengthMg: '100', strengthMl: '1', step: '0.05' });
  assert.equal(val(drops, 'Measure each dose'), '0.05 mL (on 0.05 mL markings)');
  assert.equal(val(drops, 'Strength'), '100 mg in 1 mL = 100 mg per mL');
});

test('a dose over the maximum single dose shows a warning and no volume', () => {
  // 20 mg/kg x 15 kg = 300 mg > 250 mg
  assert.throws(() => run({ weight: '15', mgPerKg: '20', maxSingle: '250' }), err =>
    /^WARNING: do not give this dose\. The dose works out to 300 mg each time \(20 mg\/kg × 15 kg\), more than the maximum single dose of 250 mg/.test(err.message) &&
    !/\d mL/.test(err.message) && err.message.includes(DISCLAIMER) && err.name === 'InputError');
  // exactly at the maximum is allowed: 10 mg/kg x 25 kg = 250 mg
  const r = run({ weight: '25', mgPerKg: '10', maxSingle: '250' });
  assert.equal(r.table.rows[0][3], 'Within: 100.0% of the maximum');
});

test('a daily total over the maximum daily dose shows a warning and no volume', () => {
  // 15 mg/kg x 20 kg = 300 mg, x 4 = 1,200 mg > 1,000 mg; 300 mg is under the 500 mg single maximum
  assert.throws(() => run({ weight: '20', maxSingle: '500', maxDaily: '1000' }), err =>
    /4 doses a day come to 1,200 mg a day, more than the maximum daily dose of 1,000 mg/.test(err.message) &&
    !/maximum single dose of/.test(err.message) && !/\d mL/.test(err.message));
});

test('refuses impossible and unreadable input with a friendly message', () => {
  assert.throws(() => run({ weight: '0' }), /The weight must be greater than 0/);
  assert.throws(() => run({ weight: '151' }), /over 150 kg/);
  assert.throws(() => run({ weight: '400', unit: 'lb' }), /400 lb \(181\.44 kg\) is over 150 kg/);
  assert.throws(() => run({ weight: 'abc' }), /Enter a valid number for the weight/);
  assert.throws(() => run({ weight: '' }), /Enter a valid number for the weight/);
  assert.throws(() => run({ strengthMg: '0' }), /strength in mg must be greater than 0/);
  assert.throws(() => run({ mgPerKg: '101' }), /over 100 mg\/kg per dose/);
  assert.throws(() => run({ mgPerKg: '-5' }), /greater than 0/);
  assert.throws(() => run({ mgPerKg: '400', basis: 'day', dosesPerDay: '1' }), /400 mg\/kg each time, over 100 mg\/kg per dose/);
  assert.throws(() => run({ dosesPerDay: '2.5' }), /whole number/);
  assert.throws(() => run({ dosesPerDay: '13' }), /at most 12/);
  assert.throws(() => run({ maxSingle: '5000', maxDaily: '1000' }), /cannot be more than the maximum daily dose/);
  assert.throws(() => run({ step: '0.3' }), /Choose a valid syringe marking/);
  assert.throws(() => run({ unit: 'stone' }), /Choose a valid weight unit/);
});

test('refuses doses too small to measure on the syringe or too large to be a plausible liquid dose', () => {
  // 0.5 mg/kg x 2 kg = 1 mg of 100 mg/mL = 0.01 mL, under one 0.05 mL mark
  assert.throws(() => run({ weight: '2', mgPerKg: '0.5', strengthMg: '100', strengthMl: '1', step: '0.05' }), /0\.01 mL, less than one 0\.05 mL marking/);
  // 50 mg/kg x 60 kg = 3,000 mg of 100 mg/5 mL = 150 mL
  assert.throws(() => run({ weight: '60', mgPerKg: '50', strengthMg: '100', maxSingle: '5000', maxDaily: '20000' }), /150 mL of this liquid, over 100 mL/);
});

test('with nothing typed it explains what to enter, suggests no dose, and always shows the safety line', () => {
  const r = app.spec.compute({ unit: 'kg', basis: 'dose', step: '0.1' });
  assert.equal(r.items.length, 4);
  assert.ok(r.note.includes(DISCLAIMER));
  assert.ok(!r.items.some(i => /\d\s*mg\/kg/.test(i.value))); // the only figure shown is how a strength is printed
  for (const inp of app.spec.inputs) if (inp.type === 'number') assert.equal(inp.value, '', inp.id + ' has no default value');
});
