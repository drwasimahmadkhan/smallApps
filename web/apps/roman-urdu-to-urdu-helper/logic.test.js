const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ text: '', unknown: 'mark', mixed: false, punct: true, digits: false }, o));

test('by hand: "mera naam Ali hai" -> میرا نام [Ali] ہے, 3 of 4 words', () => {
  const r = run({ text: 'mera naam Ali hai' });
  assert.equal(r.text, 'میرا نام [Ali] ہے');
  assert.equal(r.items[0].value, '3 of 4 words (75%)');
  assert.equal(r.items[1].value, 'ali');
  assert.equal(run({ text: 'mera naam Ali hai', unknown: 'keep' }).text, 'میرا نام Ali ہے');
});
test('spelling variants and capitals map to one Urdu word', () => {
  for (const w of ['nahi', 'nahin', 'NAI', 'nhi', 'Ni']) assert.equal(app.convert(w).out, 'نہیں');
  assert.equal(app.convert("insha'allah").out, 'ان شاء اللہ');
  assert.equal(app.convert('Bohat bahut bht').out, 'بہت بہت بہت');
});
test('Urdu punctuation and digits; commas inside numbers are kept', () => {
  assert.equal(run({ text: 'aap kaise hain? theek, shukriya.' }).text, 'آپ کیسے ہیں؟ ٹھیک، شکریہ۔');
  assert.equal(run({ text: 'chai 1,500.50 rupay.', digits: true }).text, 'چائے ۱,۵۰۰.۵۰ روپے۔');
  assert.equal(run({ text: 'kya?', punct: false }).text, 'کیا?');
});
test('mixed English: look-alikes such as main, is and to are left alone', () => {
  const t = 'Main is meeting mein hoon';
  assert.equal(run({ text: t }).text, 'میں اس [meeting] میں ہوں');
  assert.equal(run({ text: t, mixed: true }).text, '[Main] [is] [meeting] میں ہوں');
  assert.ok(app.LOOKALIKE.has('to') && app.LOOKALIKE.has('or'));
});
test('the word list uses Urdu letters (ی ک ہ), never the Arabic look-alikes', () => {
  const urdu = [...new Set(app.DICT.values())];
  assert.ok(urdu.length >= 300);
  assert.ok(urdu.every(u => !/[\u064A\u0643\u0647\u0649]/.test(u)));
  assert.equal(app.DICT.get('ghar'), '\u06AF\u06BE\u0631'); // گ ھ ر
  assert.equal(app.DICT.get('kyun'), '\u06A9\u06CC\u0648\u06BA'); // ک ی و ں
});
test('the table lists converted words and unknown ones with counts', () => {
  const r = run({ text: 'acha acha theek xyz xyz xyz' });
  assert.deepEqual(r.table.rows, [['acha', 'اچھا', 2], ['theek', 'ٹھیک', 1], ['xyz', '(not in the list)', 3]]);
});
test('refuses empty or non-Roman text with a friendly message', () => {
  assert.throws(() => run({ text: '  ' }), /Type or paste some Roman Urdu/);
  assert.throws(() => run({ text: 'یہ کتاب ۱۲۳' }), /No Roman/);
  assert.throws(() => run({ text: 'a'.repeat(100001) }), /too long/);
  assert.throws(() => run({ text: 'acha', unknown: 'drop' }), /valid option for unknown words/);
});
