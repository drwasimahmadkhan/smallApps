const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, ledger, sharesForTarget } = require('./logic.js');

test('100 at 50 and 200 at 35: 12,000 for 300 shares = 40 average', () => {
  const r = ledger([{ type: 'buy', shares: 100, price: 50, fee: 0 }, { type: 'buy', shares: 200, price: 35, fee: 0 }]);
  assert.equal(r.shares, 300);
  assert.equal(r.cost, 12000);
  assert.equal(r.avg, 40);
});

test('a sell at 45 realises 500 and keeps the 40 average; market 42 shows 400 unrealised (5%)', () => {
  const c = spec.compute({ trades: [{ type: 'buy', shares: '100', price: '50' }, { type: 'buy', shares: '200', price: '35' }, { type: 'sell', shares: '100', price: '45' }], market: '42', target: '' });
  assert.equal(c.items[0].value, '40.00');
  assert.equal(c.items[1].value, '200');
  assert.equal(c.items[2].value, '8,000.00');
  assert.equal(c.items[3].value, '500.00');
  assert.equal(c.items[4].value, '8,400.00');
  assert.equal(c.items[5].value, '400.00 (5.00%)');
});

test('fees go into the cost, and shares needed to reach a target average', () => {
  // 100 x 10 + 20 fee = 1,020 -> 10.20 average
  assert.equal(ledger([{ type: 'buy', shares: 100, price: 10, fee: 20 }]).avg, 10.2);
  // hold 200 at 40 (8,000); buy at 30 to reach 38: (8,000 - 38 x 200) / (38 - 30) = 50, check (8,000 + 1,500) / 250 = 38
  assert.deepEqual(sharesForTarget(200, 8000, 30, 38), { ok: true, n: 50 });
  assert.equal(sharesForTarget(200, 8000, 45, 38).ok, false);
  const d = {}; spec.inputs.forEach(i => { d[i.id] = JSON.parse(JSON.stringify(i.value)); });
  // defaults: 25,000 + 41,000 + 18,000 = 84,000 / 400 = 210; buying at 190 to reach 205:
  // (84,000 - 205 x 400) / (205 - 190) = 2,000 / 15 = 133.3 -> 134 shares costing 25,460
  const c = spec.compute(d);
  assert.equal(c.items[0].value, '210.00');
  assert.equal(c.items[c.items.length - 1].value, '134 shares (costing 25,460.00)');
  assert.match(spec.compute({ ...d, target: '185' }).items[c.items.length - 1].value, /cannot be reached/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ trades: [{ type: 'buy', shares: 'ten', price: '5' }], market: '', target: '' }), /Row 1 shares/);
  assert.throws(() => spec.compute({ trades: [{ type: 'buy', shares: '10', price: '5' }, { type: 'sell', shares: '20', price: '6' }], market: '', target: '' }), /cannot sell 20/);
  assert.throws(() => spec.compute({ trades: [], market: '', target: '' }), /at least one purchase/);
  assert.throws(() => spec.compute({ trades: [{ type: 'buy', shares: '10', price: '5' }], market: '', target: '4' }), /current market price/);
  assert.throws(() => spec.compute({ trades: [{ type: 'buy', shares: '10', price: '5' }], market: 'abc', target: '' }), /valid number/);
});
