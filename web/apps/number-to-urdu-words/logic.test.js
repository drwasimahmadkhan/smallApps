const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { amount: '1,25,000', style: 'amount', only: false };
const ur = (amount, o) => app.spec.compute({ ...form, amount, ...o }).items[0].value;

test('defaults: 1,25,000 is ایک لاکھ پچیس ہزار روپے, with Urdu digits and English check', () => {
  const r = app.spec.compute(form);
  assert.equal(r.items[0].value, 'ایک لاکھ پچیس ہزار روپے');
  assert.equal(r.items[1].value, '۱,۲۵,۰۰۰');
  assert.equal(r.items[3].value, 'Rupees One Lakh Twenty-Five Thousand');
  assert.equal(r.text, r.items[0].value);
});

test('irregular numbers from a standard Urdu counting table', () => {
  // 1 ایک, 19 انیس, 29 انتیس, 49 انچاس, 59 انسٹھ, 67 سڑسٹھ, 69 انہتر, 79 اناسی, 89 نواسی, 99 ننانوے
  assert.deepEqual([1, 19, 29, 49, 59, 67, 69, 79, 89, 99].map(app.urdu),
    ['ایک', 'انیس', 'انتیس', 'انچاس', 'انسٹھ', 'سڑسٹھ', 'انہتر', 'اناسی', 'نواسی', 'ننانوے']);
  assert.equal(app.urdu(101), 'ایک سو ایک');
  assert.equal(app.urdu(0), 'صفر');
});

test('rupees and paisa, singular forms, large scales and صرف', () => {
  assert.equal(ur('1234567.50'), 'بارہ لاکھ چونتیس ہزار پانچ سو سڑسٹھ روپے اور پچاس پیسے');
  assert.equal(ur('1'), 'ایک روپیہ');
  assert.equal(ur('0.01'), 'ایک پیسہ');
  assert.equal(ur('2,50,00,000'), 'دو کروڑ پچاس لاکھ روپے');
  assert.equal(ur('1000000000'), 'ایک ارب روپے');
  assert.equal(ur('100000000000'), 'ایک کھرب روپے');
  assert.equal(ur('5000', { only: true }), 'پانچ ہزار روپے صرف');
});

test('plain numbers, decimals, negatives and Urdu digits typed in', () => {
  assert.equal(ur('12.5', { style: 'plain' }), 'بارہ اعشاریہ پانچ');
  assert.equal(ur('-7', { style: 'plain' }), 'منفی سات');
  assert.equal(ur('۱۲۵', { style: 'plain' }), 'ایک سو پچیس');
  assert.equal(app.spec.compute({ ...form, amount: '1000', style: 'plain' }).items[3].value, 'One Thousand');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => ur('abc'), /valid number/);
  assert.throws(() => ur(''), /Enter a number/);
  assert.throws(() => ur('10.555'), /at most 2 decimal places/);
  assert.throws(() => ur('-5'), /cannot be negative/);
  assert.throws(() => ur('1234567890123456'), /too large/);
  assert.throws(() => ur('5', { style: 'poem' }), /how to write/);
});
