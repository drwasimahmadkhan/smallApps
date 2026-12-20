const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, wordsOf } = require('./logic.js');
const run = o => spec.compute(Object.assign({ keywords: '', style: 'camel', max: '30', singles: false }, o));
const KW = "Lahore food, street food\nbiryani, #Karachi, 2024, mom's kitchen, Street Food";

test('CamelCase tags, number-only and duplicate keywords skipped with a reason', () => {
  const r = run({ keywords: KW });
  assert.equal(r.text, '#LahoreFood #StreetFood #Biryani #Karachi #MomsKitchen');
  assert.equal(r.items[0].value, '5');
  assert.equal(r.items[1].value, '54'); // 11 + 11 + 8 + 8 + 12 characters + 4 spaces
  assert.equal(r.items[2].value, '2024 (only numbers or underscores, which do not work as a hashtag); Street Food (duplicate)');
});

test('lowercase and as-typed styles; Urdu and mixed scripts kept', () => {
  assert.equal(run({ keywords: KW, style: 'lower' }).text, '#lahorefood #streetfood #biryani #karachi #momskitchen');
  assert.equal(run({ keywords: 'iPhone deals, Pakistan 2026', style: 'typed' }).text, '#iPhonedeals #Pakistan2026');
  assert.equal(run({ keywords: 'iPhone deals' }).text, '#IPhoneDeals');
  assert.equal(run({ keywords: 'پاکستان زندہ باد' }).text, '#پاکستانزندہباد');
  assert.deepEqual(wordsOf('rock-n-roll & blues!'), ['rock', 'n', 'roll', 'blues']);
});

test('one-word tags are added after the phrases, skipping short and common words', () => {
  const r = run({ keywords: 'street food of Lahore, the best biryani', singles: true });
  assert.equal(r.text, '#StreetFoodOfLahore #TheBestBiryani #Street #Food #Lahore #Best #Biryani');
});

test('the limit keeps the first tags and lists the rest as skipped', () => {
  const r = run({ keywords: 'a1, b2, c3, d4', max: '2' });
  assert.equal(r.text, '#A1 #B2');
  assert.match(r.items[2].value, /#C3 \(over the limit of 2\); #D4/);
  assert.equal(run({ keywords: 'x', max: '40' }).note, 'Instagram rejects posts with more than 30 hashtags.');
});

test('refuses empty or unusable keywords and a bad limit', () => {
  assert.throws(() => run({ keywords: '  ' }), /Type some keywords/);
  assert.throws(() => run({ keywords: '2024, !!!, 99' }), /None of the keywords/);
  assert.throws(() => run({ keywords: 'x', max: '0' }), /at least 1/);
  assert.throws(() => run({ keywords: 'x', max: 'ten' }), /valid number/);
  assert.throws(() => run({ keywords: 'x', style: 'constructor' }), /Choose a hashtag style/);
});
