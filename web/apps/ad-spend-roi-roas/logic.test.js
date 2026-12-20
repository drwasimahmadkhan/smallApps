const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, campaign } = require('./logic.js');
const ads = [{ name: 'Facebook', spend: '50,000', revenue: '200,000', orders: '40' }, { name: 'Google', spend: '30,000', revenue: '60,000', orders: '15' }];
const form = { ads, margin: '40', fees: '0' };

test('one campaign by hand: 200,000 / 50,000 = 4x, CPA 1,250, profit 80,000 - 50,000 = 30,000, ROI 60%', () => {
  const c = campaign(50000, 200000, 40, 40);
  assert.equal(c.roas, 4);
  assert.equal(c.cpa, 1250);
  assert.equal(c.profit, 30000);
  assert.equal(c.roi, 0.6);
});

test('totals: 260,000 / 80,000 = 3.25x, CPA 80,000 / 55 = 1,454.55, profit 104,000 - 80,000 = 24,000', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '3.25x');
  assert.equal(r.items[1].value, '1,454.55');
  assert.equal(r.items[2].label, 'Profit after ads');
  assert.equal(r.items[2].value, '24,000.00');
  assert.equal(r.items[3].value, '30.00%');
  assert.equal(r.items[4].value, '2.50x');
  // Google: 2x is below break-even 2.5x, so it loses 30,000 - 24,000 = 6,000
  assert.deepEqual(r.table.rows[1], ['Google', '30,000.00', '60,000.00', '2.00x', '2,000.00', '-6,000.00', '-20.00%']);
});

test('fees are added to ad cost and can turn the total into a loss', () => {
  const r = spec.compute({ ...form, fees: '30,000' });
  assert.equal(r.items[0].value, '2.36x'); // 260,000 / 110,000
  assert.equal(r.items[2].label, 'Loss after ads');
  assert.equal(r.items[2].value, '6,000.00');
  assert.equal(r.items[5].value, '110,000.00 (includes 30,000.00 fees)');
});

test('zero spend, no orders and zero margin give dashes, not Infinity or NaN', () => {
  const r = spec.compute({ ads: [{ name: 'Organic', spend: '0', revenue: '0', orders: '' }], margin: '0', fees: '' });
  assert.equal(r.items[0].value, '—');
  assert.equal(r.items[1].value, '—');
  assert.equal(r.items[4].value, 'never (no margin)');
  assert.ok(!JSON.stringify(r).includes('NaN') && !JSON.stringify(r).includes('Infinity'));
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, ads: [{ name: 'TikTok', spend: 'abc', revenue: '1' }] }), /valid number for TikTok ad spend/);
  assert.throws(() => spec.compute({ ...form, margin: '140' }), /at most 100/);
  assert.throws(() => spec.compute({ ...form, ads: [{ name: 'X', spend: '10', revenue: '100', orders: '2.5' }] }), /whole number/);
  assert.throws(() => spec.compute({ ...form, ads: [{ name: 'X', spend: '10', revenue: '100', orders: '0' }] }), /orders are 0/);
  assert.throws(() => spec.compute({ ...form, ads: [] }), /at least one campaign/);
});

test('total CPA never divides a campaign\'s spend by other campaigns\' orders', () => {
  // Google's orders unknown: CPA covers Facebook only, 50,000 / 40 = 1,250 (not 80,000 / 40 = 2,000).
  const r = spec.compute({ ...form, ads: [ads[0], { name: 'Google', spend: '30,000', revenue: '60,000', orders: '' }] });
  assert.equal(r.items[1].label, 'Cost per acquisition (only campaigns with orders, before fees)');
  assert.equal(r.items[1].value, '1,250.00');
  // All orders known: fees count too, (80,000 + 10,000) / 55 = 1,636.36.
  const f = spec.compute({ ...form, fees: '10,000' });
  assert.equal(f.items[1].label, 'Cost per acquisition');
  assert.equal(f.items[1].value, '1,636.36');
});
