const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');
const defaults = app.spec.inputs[0].value;

test('defaults by hand: 12% reducing, 8% flat and 11% reducing with 25,000 fees on 1,000,000 for 60 months', () => {
  const r = app.spec.compute({ offers: defaults });
  // Standard EMI tables: 12% / 5 years = 22,244.45; 11% / 5 years = 21,742.42 per 1,000,000.
  assert.equal(r.items[2].value, '22,244.45');
  assert.equal(r.items[4].value, '21,742.42');
  // Flat 8%: 1,000,000 x 8% x 5 = 400,000 interest, 1,400,000 / 60 = 23,333.33.
  assert.equal(r.items[3].value, '23,333.33');
  assert.deepEqual(r.table.rows[4].slice(2), ['400,000.00', '304,545.38']);
  assert.equal(r.table.rows[6][3], '329,545.38'); // 304,545.38 + 25,000 fees
  assert.match(r.items[0].value, /^Bank C/);
  assert.equal(r.items[1].label, 'Saves against Bank A');
  assert.equal(r.items[1].value, '5,121.48 in interest and fees'); // 334,666.86 - 329,545.38
});

test('true rate: no fees gives the quoted reducing rate; fees push it up; flat maps to a higher rate', () => {
  assert.ok(Math.abs(app.offer(500000, 12, 36, 0, 'reducing').apr - 12) < 1e-6);
  const withFees = app.offer(500000, 12, 36, 10000, 'reducing');
  assert.ok(withFees.apr > 12);
  // The found rate on the 490,000 actually received must give the same EMI.
  assert.ok(Math.abs(L.pmt(withFees.apr / 1200, 36, 490000) - withFees.emi) < 1e-6);
  const flat = app.offer(1000000, 8, 60, 0, 'flat');
  assert.ok(Math.abs(L.pmt(flat.apr / 1200, 60, 1000000) - 1400000 / 60) < 1e-6);
});

test('different terms are ranked by true rate, not by total cost', () => {
  const r = app.spec.compute({ offers: [
    { name: 'Short', amount: '100000', rate: '15', type: 'reducing', months: '12', fees: '0' },
    { name: 'Long', amount: '100000', rate: '10', type: 'reducing', months: '60', fees: '0' }] });
  // Long pays more interest in total (about 27,482 vs 8,309) but at a lower rate.
  assert.match(r.items[0].value, /^Long \(true rate 10\.00%/);
  assert.equal(r.items[1].label, 'Ranked by');
});

test('zero-interest offer, blank fees and blank rows', () => {
  const r = app.spec.compute({ offers: [
    { name: '', amount: '120000', rate: '0', type: 'reducing', months: '12', fees: '' },
    { name: 'Shop', amount: '120000', rate: '0', type: 'flat', months: '12', fees: '6000' },
    { name: '', amount: '', rate: '', months: '', fees: '' }] });
  assert.equal(r.table.columns.length, 3, 'blank row ignored');
  assert.equal(r.items[2].label, 'Offer 1 monthly instalment');
  assert.equal(r.items[2].value, '10,000.00');
  assert.match(r.items[0].value, /^Offer 1 \(true rate 0\.00%/);
  assert.equal(r.items[1].value, '6,000.00 in interest and fees');
});

test('refuses bad input with a friendly message', () => {
  const ok = { name: 'A', amount: '1000', rate: '10', type: 'reducing', months: '12', fees: '0' };
  assert.throws(() => app.spec.compute({ offers: [ok] }), /at least two offers/);
  assert.throws(() => app.spec.compute({ offers: [ok, { ...ok, rate: 'ten' }] }), /valid number for A rate/);
  assert.throws(() => app.spec.compute({ offers: [ok, { ...ok, months: '6.5' }] }), /whole number/);
  assert.throws(() => app.spec.compute({ offers: [ok, { ...ok, fees: '1000' }] }), /less than the loan amount/);
  assert.throws(() => app.spec.compute({ offers: [ok, { ...ok, amount: '-1' }] }), /greater than 0/);
  assert.throws(() => app.spec.compute({ offers: [ok, { ...ok, type: 'weird' }] }), /reducing balance or flat/);
  assert.throws(() => app.spec.compute({ offers: [ok, ok, ok, ok, ok, ok] }), /at most five/);
});
