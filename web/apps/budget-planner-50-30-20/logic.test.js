const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { income: '150,000', needs: '50', wants: '30', savings: '20', actualNeeds: '', actualWants: '' };

test('50/30/20 split of 1,000', () => { assert.deepEqual(app.split(1000, 50, 30, 20), { needs: 500, wants: 300, savings: 200 }); });
test('defaults: 150,000 splits into 75,000 / 45,000 / 30,000', () => {
  const r = app.spec.compute(form);
  assert.deepEqual(r.items.map(i => i.value), ['75,000', '45,000', '30,000']);
});
test('custom 60/30/10 split', () => { assert.deepEqual(app.split(2000, 60, 30, 10), { needs: 1200, wants: 600, savings: 200 }); });
test('comparison with actual spending', () => {
  const r = app.spec.compute({ ...form, income: '1000', actualNeeds: '600', actualWants: '200' });
  assert.equal(r.items[3].value, 'Over by 100'); assert.equal(r.items[4].value, 'Under by 100');
  assert.equal(r.items[5].value, '200 (20.0% of income)');
});
test('spending more than income is shown as overspent', () => {
  const r = app.spec.compute({ ...form, income: '1000', actualNeeds: '900', actualWants: '300' });
  assert.equal(r.items[5].label, 'Overspent by'); assert.equal(r.items[5].value, '200');
});
test('rejects bad percentages and bad numbers', () => {
  assert.throws(() => app.split(1000, 50, 30, 30), /add up to 100/);
  assert.throws(() => app.spec.compute({ ...form, income: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, actualNeeds: 'lots' }), /valid number/);
  assert.throws(() => app.spec.compute({ ...form, wants: '-10', savings: '60' }), /at least 0/);
});
test('re-audit: on-plan spending, savings vs target and hex-looking numbers', () => {
  // 1,000 income, needs 500 and wants 300 exactly on plan; 200 left = the 20% target.
  const r = app.spec.compute({ ...form, income: '1000', actualNeeds: '500', actualWants: '300' });
  assert.equal(r.items[3].value, 'On plan');
  assert.equal(r.items[4].value, 'On plan');
  assert.equal(r.items[6].value, 'On target');
  // 100,000 income, 60,000 needs + 35,000 wants leaves 5,000; target 20,000, so 15,000 short.
  const short = app.spec.compute({ ...form, income: '100000', actualNeeds: '60000', actualWants: '35000' });
  assert.equal(short.items[6].value, 'Short by 15,000');
  assert.throws(() => app.spec.compute({ ...form, needs: '0x32' }), /valid number for Needs %/);
  assert.throws(() => app.spec.compute({ ...form, income: '0b11' }), /valid number for Income/);
});
