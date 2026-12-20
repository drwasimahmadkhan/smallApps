const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { amount: '1,234,567.50', system: 'south', style: 'cheque', currency: 'pkr', caps: 'title', and: false };
const say = (amount, o) => app.spec.compute({ ...form, amount, ...o }).items[0].value;

test('cheque wording in lakh and crore: 12,34,567.50', () => {
  const r = app.spec.compute(form);
  assert.equal(r.items[0].value, 'Rupees Twelve Lakh Thirty-Four Thousand Five Hundred Sixty-Seven and Fifty Paisa Only');
  assert.equal(r.items[1].value, '12,34,567.50');
  assert.equal(r.items[2].value, '1,234,567.50');
  assert.equal(r.text, r.items[0].value);
});

test('international system and scale words', () => {
  assert.equal(say('1234567', { system: 'intl', style: 'plain' }), 'One Million Two Hundred Thirty-Four Thousand Five Hundred Sixty-Seven');
  assert.equal(say('1000000000000', { system: 'intl', style: 'plain' }), 'One Trillion');
  assert.equal(say('10,00,00,000'), 'Rupees Ten Crore Only');
  assert.equal(say('1000000000000'), 'Rupees One Lakh Crore Only'); // 10^12 = 1,00,000 crore
  assert.equal(say('100000'), 'Rupees One Lakh Only');
  assert.equal(say('2,05,000'), 'Rupees Two Lakh Five Thousand Only');
});

test('paisa, cents, teens and the British "and"', () => {
  assert.equal(say('0.05'), 'Five Paisa Only');
  assert.equal(say('12.1'), 'Rupees Twelve and Ten Paisa Only'); // .1 is 10 paisa
  assert.equal(say('250.01', { currency: 'usd', system: 'intl' }), 'Dollars Two Hundred Fifty and One Cent Only');
  assert.equal(say('115', { and: true, style: 'plain' }), 'One Hundred and Fifteen');
  assert.equal(say('0'), 'Rupees Zero Only');
  assert.equal(say('-40.25', { style: 'plain' }), 'Minus Forty Point Two Five');
  assert.equal(say('5019', { caps: 'upper' }), 'RUPEES FIVE THOUSAND NINETEEN ONLY');
});

test('largest allowed: 15 digits', () => {
  assert.equal(say('999999999999999', { system: 'intl', style: 'plain' }),
    'Nine Hundred Ninety-Nine Trillion Nine Hundred Ninety-Nine Billion Nine Hundred Ninety-Nine Million Nine Hundred Ninety-Nine Thousand Nine Hundred Ninety-Nine');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => say('12abc'), /valid number/);
  assert.throws(() => say(''), /Enter a number/);
  assert.throws(() => say('1e6'), /valid number/);
  assert.throws(() => say('10.555'), /at most 2 decimal places/);
  assert.throws(() => say('-5'), /cannot be negative/);
  assert.throws(() => say('1234567890123456'), /too large/);
  assert.throws(() => say('5', { currency: 'xyz' }), /Choose a currency/);
});
