const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, readAngle, evaluate, piText } = require('./logic.js');
const run = o => spec.compute(Object.assign({ angle: '210', unit: 'deg', dp: '4' }, o));
const vals = r => r.items.slice(3, 6).map(i => i.value);

test('210° by hand: quadrant III, reference 30°, sin −1/2, cos −√3/2, tan √3/3, point (−√3/2, −1/2)', () => {
  const r = run({});
  assert.equal(r.items[0].value, '210° = 7π/6 ≈ 3.6652 rad');
  assert.equal(r.items[2].value, 'Quadrant III, reference angle 30°');
  assert.deepEqual(vals(r), ['−1/2', '−√3/2 ≈ −0.866', '√3/3 ≈ 0.5774']);
  assert.equal(r.items[6].value, '(−√3/2, −1/2)');
  assert.deepEqual(r.table.rows.slice(3), [['csc', '−2', '−2'], ['sec', '−2√3/3', '−1.1547'], ['cot', '√3', '1.7321']]);
});

test('axes and undefined values: 90° has tan and sec undefined; 2π is the same as 0°', () => {
  const r = run({ angle: '90' });
  assert.equal(r.items[2].value, 'On an axis (positive y)');
  assert.deepEqual(vals(r), ['1', '0', 'undefined']);
  assert.deepEqual(r.table.rows[4], ['sec', 'undefined', 'undefined']);
  const full = run({ angle: '2pi' });
  assert.equal(full.items[1].value, '0°');
  assert.deepEqual(vals(full), ['0', '1', '0']);
});

test('π forms, negative and large angles: 5π/4 = 225°, −45° = 315°, 405° = 45°, π/12 = 15° with (√6 − √2)/4', () => {
  assert.equal(readAngle('5π/4', 'deg').deg, 225);
  assert.equal(readAngle('-2pi/3', 'rad').deg, -120);
  assert.equal(run({ angle: '-45' }).items[1].value, '315°');
  assert.deepEqual(vals(run({ angle: '405' })), ['√2/2 ≈ 0.7071', '√2/2 ≈ 0.7071', '1']);
  assert.deepEqual(vals(run({ angle: 'pi/12' })), ['(√6 − √2)/4 ≈ 0.2588', '(√6 + √2)/4 ≈ 0.9659', '2 − √3 ≈ 0.2679']); // sin 15° = 0.258819
  assert.equal(piText(330), '11π/6');
  assert.equal(piText(-180), '−π');
});

test('angles without an exact form fall back to decimals: 100° and 0.5236 rad', () => {
  const r = run({ angle: '100' });
  assert.deepEqual(vals(r), ['0.9848', '−0.1736', '−5.6713']); // sin 100° = 0.98481, cos = −0.17365
  assert.equal(r.items[2].value, 'Quadrant II, reference angle 80°');
  const rad = run({ angle: '0.5236', unit: 'rad' });
  assert.match(rad.note, /never exactly a standard angle/);
  assert.equal(evaluate(30).exact[0], '1/2');
});

test('the standard table lists all 16 angles with exact values', () => {
  const lines = run({}).text.split('\n');
  assert.equal(lines.length, 18); // title, header, 16 angles
  assert.match(lines[6], /^90° +π\/2 +1 +0 +undef\.$/);
  assert.match(lines[17], /^330° +11π\/6 +−1\/2 +√3\/2 +−√3\/3$/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ angle: '' }), /Type an angle/);
  assert.throws(() => run({ angle: 'abc' }), /valid number/);
  assert.throws(() => run({ angle: 'π/x' }), /not understood/);
  assert.throws(() => run({ angle: '3π/0' }), /divide by zero/);
  assert.throws(() => run({ angle: '1e7' }), /too large/);
  assert.throws(() => run({ unit: 'grad' }), /Choose a valid angle unit/);
  assert.throws(() => run({ dp: '20' }), /at most 12/);
});
