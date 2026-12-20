const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, rate } = require('./logic.js');

const base = { target: '1,200,000', costs: '120,000', tax: '0', fee: '0', weeks: '48', hoursPerWeek: '25', hoursPerDay: '8', buffer: '0', fx: '' };

test('no tax or fees: (1,200,000 + 120,000) / (48 x 25 = 1,200 hours) = 1,100 an hour', () => {
  const r = spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 1,100');
  assert.equal(r.items[1].value, 'Rs 8,800');
  assert.equal(r.items[4].value, '1,200');
  assert.equal(r.items[3].value, 'Rs 110,000');
});

test('10% platform fee: 1,320,000 / 0.9 = 1,466,666.67, i.e. 1,222.22 an hour; at 280 per USD about 4.37', () => {
  const r = rate({ target: 1200000, costs: 120000, tax: 0, fee: 10, weeks: 48, hoursPerWeek: 25, buffer: 0 });
  assert.ok(Math.abs(r.revenue - 1466666.67) < 0.01);
  assert.ok(Math.abs(r.hourly - 1222.22) < 0.01);
  const c = spec.compute({ ...base, fee: '10', fx: '280' });
  assert.equal(c.items[0].value, 'Rs 1,223 (about 4.37 in foreign currency)');
});

test('tax on profit and a safety margin', () => {
  // keep 900,000 after 10% tax: profit 1,000,000; + 200,000 costs = 1,200,000; + 20% margin = 1,440,000
  const r = rate({ target: 900000, costs: 200000, tax: 10, fee: 0, weeks: 40, hoursPerWeek: 30, buffer: 20 });
  assert.ok(Math.abs(r.revenue - 1440000) < 1e-6);
  assert.ok(Math.abs(r.hourly - 1200) < 1e-9);   // 1,440,000 / 1,200 hours
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ ...base, target: 'lots' }), /valid number/);
  assert.throws(() => spec.compute({ ...base, weeks: '60' }), /at most 52/);
  assert.throws(() => spec.compute({ ...base, hoursPerWeek: '0' }), /greater than 0/);
  assert.throws(() => spec.compute({ ...base, fee: '100' }), /at most 90/);
  assert.throws(() => spec.compute({ ...base, fx: 'usd' }), /Exchange rate/);
});
