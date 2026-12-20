const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, segment, hm } = require('./logic.js');
const base = { shape: 'rect', units: 'ft', len: '5', wid: '4', ht: '4', dia: '4', depth: '', flow: '40' };
const run = o => spec.compute(Object.assign({}, base, o));

// Hand working: 5 x 4 x 4 ft = 80 cft x 28.3168 L = 2,265.3 L = 2,265.3 / 4.54609 = 498.3 UK gal = 2,265.3 / 3.78541 = 598.4 US gal.
test('a 5 x 4 x 4 ft box tank holds 80 cft = 2,265 litres = 498 UK gallons; 40 L/min fills it in about 57 min', () => {
  const r = run({});
  assert.equal(r.items[0].value, '2,265 litres');
  assert.equal(r.items[1].value, '498 UK gallons (598 US gallons)');
  assert.equal(r.items[2].value, '80.00 cft (2.265 m³)');
  assert.equal(r.items[3].value, 'Full (no depth given)');
  assert.equal(r.items[5].value, '57 min'); // 2,265.3 / 40 = 56.6 min
});

test('water 2 ft deep in that box is half: 1,133 L, and the other 1,133 L take 28 min to pump in', () => {
  const r = run({ depth: '2' });
  assert.equal(r.items[3].value, '1,133 litres (50% full)');
  assert.equal(r.items[5].label, 'Time to fill to the top');
  assert.equal(r.items[5].value, '28 min');
});

test('upright round tank 4 ft across, 5 ft high: pi x 2² x 5 = 62.83 cft = 1,779 litres', () => {
  const r = run({ shape: 'vcyl', ht: '5' });
  assert.equal(r.items[0].value, '1,779 litres');
  assert.equal(r.items[2].value, '62.83 cft (1.779 m³)');
});

test('round tank on its side, 1 m across and 2 m long: 1,571 L full; 0.25 m of water is a segment of 0.1536 m² x 2 = 307 L', () => {
  // segment: 0.5² x acos(0.5) - 0.25 x sqrt(0.1875) = 0.2618 - 0.1083 = 0.1536 m²
  assert.ok(Math.abs(segment(0.5, 0.25) - 0.15355) < 1e-5);
  assert.ok(Math.abs(segment(0.5, 0.5) - Math.PI / 8) < 1e-12); // half full is half the circle
  const r = run({ shape: 'hcyl', units: 'm', dia: '1', len: '2', depth: '0.25' });
  assert.equal(r.items[0].value, '1,571 litres');
  assert.equal(r.items[3].value, '307 litres (20% full)');
  assert.equal(r.table.rows[1][1], '785'); // half the depth is exactly half the tank
  assert.equal(hm(125), '2 h 5 min');
});

test('no pump flow means no fill time; centimetres work', () => {
  assert.equal(run({ flow: '0' }).items.length, 5);
  assert.equal(run({ units: 'cm', len: '100', wid: '100', ht: '100' }).items[0].value, '1,000 litres');
});

test('refuses blank, zero, words, water deeper than the tank, tiny tanks and unknown shapes', () => {
  assert.throws(() => run({ len: '' }), /valid number/);
  assert.throws(() => run({ wid: '0' }), /greater than 0/);
  assert.throws(() => run({ ht: 'tall' }), /valid number/);
  assert.throws(() => run({ depth: '5' }), /more than the tank's height/);
  assert.throws(() => run({ shape: 'hcyl', depth: '4.5' }), /more than the tank's diameter/);
  assert.throws(() => run({ units: 'cm', len: '1', wid: '1', ht: '1' }), /less than 1 litre/);
  assert.throws(() => run({ shape: 'cone' }), /valid tank shape/);
  assert.throws(() => run({ len: '500' }), /at most 200/);
});
