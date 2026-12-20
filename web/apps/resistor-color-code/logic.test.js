const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, decode, encode, parseOhms, series } = require('./logic.js');
const base = { mode: 'read', bands: '4', d1: 'yellow', d2: 'violet', d3: 'black', mult: 'red', tol: 'gold', temp: 'brown', value: '4.7k' };
const run = o => spec.compute(Object.assign({}, base, o));

test('yellow violet red gold = 47 x 100 = 4.7 kΩ ±5%, so 4,465 to 4,935 Ω (E12 value)', () => {
  const r = run({});
  assert.equal(r.items[0].value, '4.7 kΩ ±5%');
  assert.equal(r.items[1].value, 'Yellow, Violet, Red, Gold');
  assert.equal(r.items[2].value, '4.465 kΩ and 4.935 kΩ');
  assert.match(r.items[3].value, /^E12/);
  assert.deepEqual(r.table.rows[2], ['Multiplier', 'Red', '× 100']);
});

test('5 bands brown black black brown brown = 100 x 10 = 1 kΩ ±1%; 6 bands add the drift in ppm/°C', () => {
  assert.equal(run({ bands: '5', d1: 'brown', d2: 'black', d3: 'black', mult: 'brown', tol: 'brown' }).items[0].value, '1 kΩ ±1%');
  // orange orange black silver brown red: 330 x 0.01 = 3.3 Ω ±1%, 50 ppm/°C -> 3.3 x 50e-6 x 10 = 0.00165 Ω per 10 °C
  const r = run({ bands: '6', d1: 'orange', d2: 'orange', d3: 'black', mult: 'silver', tol: 'brown', temp: 'red' });
  assert.equal(r.items[0].value, '3.3 Ω ±1%');
  assert.equal(r.items[4].value, '50 ppm/°C (0.00165 Ω per 10 °C)');
  assert.equal(decode('4', { d1: 'brown', d2: 'black', mult: 'gold', tol: 'gold' }).ohms, 1); // 10 x 0.1
});

test('colours for a value: 4k7 -> yellow violet red; 220 Ω -> red red brown; 4.75k needs 5 bands; 0.22 Ω uses silver', () => {
  assert.deepEqual(encode(parseOhms('4k7'), '4'), ['yellow', 'violet', 'red']);
  assert.deepEqual(encode(220, '4'), ['red', 'red', 'brown']);
  assert.deepEqual(encode(parseOhms('4.75k'), '5'), ['yellow', 'violet', 'green', 'brown']);
  assert.deepEqual(encode(0.22, '4'), ['red', 'red', 'silver']);
  assert.equal(parseOhms('2M2'), 2200000);
  assert.equal(run({ mode: 'find', value: '10k', tol: 'brown', bands: '5' }).items[1].value, 'Brown, Black, Black, Red, Brown');
});

test('standard series: 4.7k is E12, 5.1k is E24 only, 4.75k is E96, 4.8k is none of them', () => {
  assert.match(series(4700), /^E12/);
  assert.match(series(5100), /^E24/);
  assert.match(series(4750), /^E96/);
  assert.match(series(4800), /^Not a standard/);
});

test('zero-ohm link and a missing tolerance band (±20%)', () => {
  const z = run({ d1: 'black', d2: 'black', mult: 'black' });
  assert.equal(z.items[0].value, '0 Ω ±5%');
  assert.equal(z.items[2].value, '0 Ω (a zero-ohm link)');
  const n = run({ tol: 'none' });
  assert.equal(n.items[0].value, '4.7 kΩ ±20%');
  assert.equal(n.items[2].value, '3.76 kΩ and 5.64 kΩ');
});

test('refuses gold as a digit, unknown colours, values needing too many figures, words and tiny values', () => {
  assert.throws(() => run({ d1: 'gold' }), /not digits/);
  assert.throws(() => run({ mult: 'pink' }), /multiplier colour/);
  assert.throws(() => run({ bands: '3' }), /number of bands/);
  assert.throws(() => run({ mode: 'find', value: '4.75k' }), /more than 2 significant figures. Use 5 bands/);
  assert.throws(() => run({ mode: 'find', value: 'abc' }), /valid number for Resistance/);
  assert.throws(() => run({ mode: 'find', value: '0.01' }), /at least 0.1/);
  assert.throws(() => run({ mode: 'find', value: '' }), /valid number/);
});
