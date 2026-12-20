const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = over => app.spec.compute(Object.assign(defaults(), over));

test('defaults by hand: IBAN, CNIC, phone, email, card, two listed names and the 8-digit ref are hidden; Rs 25,000 (5 digits) stays', () => {
  const r = run({});
  assert.equal(r.text, 'Salam [HIDDEN], please send Rs 25,000 to my account [IBAN] ([HIDDEN]).\n'
    + 'My CNIC is [CNIC]. Call me on [PHONE] or email [EMAIL].\nCard for the booking: [CARD], ref [NUMBER].');
  assert.equal(r.items[0].value, '8 items');
  assert.equal(r.items[1].value, 'IBAN / account 1, Bank card 1, CNIC 1, Phone 1, Email 1, Listed word 2, Other number 1');
  assert.equal(r.items[2].value, 'No long numbers left');
});

test('checks: 4111 1111 1111 1111 passes Luhn, ...1112 does not; PK36SCBL0000001123456702 passes mod 97, PK37... does not', () => {
  assert.equal(app.luhn('4111111111111111'), true);
  assert.equal(app.luhn('4111111111111112'), false);
  assert.equal(app.ibanValid('PK36SCBL0000001123456702'), true);
  assert.equal(app.ibanValid('PK37SCBL0000001123456702'), false);
  // A 16-digit number that fails Luhn is not called a card; with the number rule off it stays, and is flagged as still visible.
  const r = run({ text: 'Order 4111 1111 1111 1112 placed', words: '', minDigits: '0' });
  assert.equal(r.text, 'Order 4111 1111 1111 1112 placed');
  assert.equal(r.items[0].value, 'Nothing found to hide');
});

test('keep last 4 digits and block style; +92 and plain 13-digit CNIC forms are found', () => {
  const r = run({ text: 'Card 4111-1111-1111-1111, mobile +92 321 7654321, id 3520212345671', words: '', keep4: true, style: 'blocks' });
  assert.equal(r.text, 'Card ██████1111, mobile ██████4321, id ██████5671');
  const s = run({ text: 'Card 4111111111111111 to ali@x.pk', words: '', keep4: true, style: 'label' });
  assert.equal(s.text, 'Card [CARD …1111] to [EMAIL]');
});

test('only ticked kinds are hidden; listed words match whole words only, in any case and in Urdu', () => {
  const r = run({ text: 'ALI met Alina. علی نے فون کیا 0300-1234567', words: 'ali, علی', phone: false, minDigits: '0' });
  assert.equal(r.text, '[HIDDEN] met Alina. [HIDDEN] نے فون کیا 0300-1234567');
  assert.equal(r.items[2].value, '1 number of 5 or more digits — check them');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ text: '   ' }), /Paste the text/);
  assert.throws(() => run({ minDigits: 'six' }), /valid number for minimum digits/);
  assert.throws(() => run({ minDigits: '2.5' }), /whole number/);
  assert.throws(() => run({ minDigits: '99' }), /at most 30/);
  assert.throws(() => run({ style: 'toString' }), /Choose a valid replacement style/);
  assert.throws(() => run({ text: 'x'.repeat(200001) }), /too long/);
  assert.throws(() => run({ words: 'a'.repeat(101) }), /under 100 characters/);
});
