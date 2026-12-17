const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = () => ({ cur: [{ code: 'AED', rate: '76.50', daily: '150', days: '5', once: '200', note: '10' }, { code: 'USD', rate: '280', daily: '60', days: '4', once: '0', note: '20' }], buffer: '10', usd: '280', limit: '5000' });

test('defaults by hand: AED 150×5+200 = 950, +10% = 1,045, up to tens = 1,050 (Rs 80,325); USD 240 +10% = 264, up to twenties = 280 (Rs 78,400)', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[1].value, 'AED 1,050 (Rs 80,325)');
  assert.equal(r.items[2].value, 'USD 280 (Rs 78,400)');
  assert.equal(r.items[0].value, 'Rs 1,58,725');
  assert.equal(r.items[3].value, 'US$ 566.88'); // 158,725 / 280 = 566.875
  assert.equal(r.items[4].value, 'within the US$ 5,000 limit (US$ 4,433.13 to spare)');
  assert.deepEqual(r.table.rows[0], ['AED', '950.00', '1,045.00', '1,050.00', '80,325']);
});

test('rounding: an exact multiple stays (100 with 0% margin, notes of 50 -> 100), floating noise does not add a note', () => {
  assert.equal(app.carry(50, 2, 0, 0, 50).amount, 100);
  assert.equal(app.carry(0.1, 3, 0, 0, 0.1).amount.toFixed(2), '0.30'); // 0.1 × 3 is 0.30000000000000004 in floating point
  assert.equal(app.carry(101, 1, 0, 0, 50).amount, 150);
  assert.equal(app.carry(0, 0, 0, 10, 10).amount, 0);
});

test('limit check: SAR 4,000/day for 5 days at Rs 74.6 is Rs 16,41,200 = US$ 5,861.43, over a US$ 5,000 limit by 861.43', () => {
  const r = app.spec.compute(Object.assign(base(), { buffer: '10', cur: [{ code: 'sar', rate: '74.6', daily: '4000', days: '5', once: '', note: '' }] }));
  // 20,000 + 10% = 22,000 SAR; × 74.6 = 1,641,200 rupees; / 280 = 5,861.43 US$
  assert.equal(r.items[1].value, 'SAR 22,000 (Rs 16,41,200)');
  assert.equal(r.items[2].value, 'US$ 5,861.43');
  assert.equal(r.items[3].value, 'OVER by US$ 861.43: carry less cash and use a card for the rest');
  assert.equal(app.spec.compute(Object.assign(base(), { limit: '' })).items.length, 4);
});

test('bad input is refused with a friendly message', () => {
  const row = o => Object.assign(base(), { cur: [Object.assign({ code: 'AED', rate: '76', daily: '10', days: '2', once: '0', note: '5' }, o)] });
  assert.throws(() => app.spec.compute(row({ code: 'Dirham' })), /3-letter currency code/);
  assert.throws(() => app.spec.compute(row({ rate: '0' })), /greater than 0/);
  assert.throws(() => app.spec.compute(row({ daily: '-5' })), /at least 0/);
  assert.throws(() => app.spec.compute(row({ days: '2.5' })), /whole number/);
  assert.throws(() => app.spec.compute(row({ note: 'ten' })), /valid number/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { cur: [base().cur[0], base().cur[0]] })), /listed twice/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { cur: [] })), /at least one currency/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { usd: '' })), /Rs per US dollar/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { buffer: '500' })), /at most 200/);
});

test('rupee lines are whole rupees and add up exactly to the total (3 × 0.5 rupee halves would otherwise drift)', () => {
  const r = app.spec.compute(Object.assign(base(), { buffer: '0', cur: ['AED', 'SAR', 'QAR'].map(code => ({ code, rate: '76.5', daily: '1', days: '1', once: '0', note: '1' })) }));
  // each line: 1 × 76.5 = 76.5 -> Rs 77 (rounded half up); total 3 × 77 = 231, not 229.5 -> 230
  assert.deepEqual(r.table.rows.map(x => x[4]), ['77', '77', '77']);
  assert.equal(r.items[0].value, 'Rs 231');
});
