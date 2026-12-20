const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { cost: '100,000', salvage: '10,000', life: '5', method: 'ddb', wdv: '15' };
const deps = r => r.table.rows.map(x => x[2]);

test('straight-line: (100,000 - 10,000) / 5 = 18,000 a year', () => {
  const r = app.spec.compute({ ...form, method: 'sl' });
  assert.deepEqual(deps(r), Array(5).fill('18,000.00'));
  assert.equal(r.items[2].value, '10,000.00');
  assert.equal(r.items[3].value, '20.00% of (cost − salvage) a year');
});

test('double declining 40%: 40,000, 24,000, 14,400, 8,640, then limited to 2,960 (textbook / Excel DDB)', () => {
  const r = app.spec.compute(form);
  assert.deepEqual(deps(r), ['40,000.00', '24,000.00', '14,400.00', '8,640.00', '2,960.00']);
  assert.equal(r.table.rows[4][5], 'limited to salvage value');
  assert.equal(r.items[1].value, '90,000.00');
});

test('150% declining 30% switches to straight-line in year 4: 30,000, 21,000, 14,700, 12,150, 12,150', () => {
  const r = app.spec.compute({ ...form, method: 'db150' });
  // Year 4: 30% of 34,300 = 10,290 < (34,300 - 10,000) / 2 = 12,150, so straight-line.
  assert.deepEqual(deps(r), ['30,000.00', '21,000.00', '14,700.00', '12,150.00', '12,150.00']);
  assert.match(r.note, /From year 4/);
  assert.equal(r.items[2].value, '10,000.00');
});

test('written-down value 20% with no salvage leaves 100,000 x 0.8^5 = 32,768', () => {
  const r = app.spec.compute({ cost: '100000', salvage: '', life: '5', method: 'wdv', wdv: '20' });
  assert.deepEqual(deps(r), ['20,000.00', '16,000.00', '12,800.00', '10,240.00', '8,192.00']);
  assert.equal(r.items[2].value, '32,768.00');
  assert.match(r.note, /32,768.00 is left/);
});

test('one-year life writes the asset straight down to salvage', () => {
  const r = app.spec.compute({ ...form, life: '1' });
  assert.deepEqual(deps(r), ['90,000.00']);
  assert.equal(r.items[3].value, '100.00% of book value a year');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...form, cost: 'abc' }), /valid number for Asset cost/);
  assert.throws(() => app.spec.compute({ ...form, salvage: '100000' }), /less than the cost/);
  assert.throws(() => app.spec.compute({ ...form, life: '2.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...form, life: '0' }), /at least 1/);
  assert.throws(() => app.spec.compute({ ...form, method: 'wdv', wdv: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, method: 'sum' }), /depreciation method/);
  assert.throws(() => app.spec.compute({ ...form, salvage: '-5' }), /at least 0/);
});
