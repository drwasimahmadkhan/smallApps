const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { text: 'Meet me at the old gate at noon.', cipher: 'caesar', shift: '3', mode: 'encode' };

test('Caesar shift 3 (the textbook example) and decoding back', () => {
  assert.equal(app.caesar('ATTACK AT DAWN', 3), 'DWWDFN DW GDZQ');
  const r = app.spec.compute({ ...form, text: 'Attack at dawn!' });
  assert.equal(r.text, 'Dwwdfn dw gdzq!');
  assert.equal(r.items[1].value, '3 (A → D)');
  assert.equal(app.spec.compute({ ...form, text: 'Dwwdfn dw gdzq!', mode: 'decode' }).text, 'Attack at dawn!');
  assert.equal(app.caesar('xyz', 29), 'abc'); // 29 = 3 mod 26
  assert.equal(app.caesar('abc', -1), 'zab');
});

test('ROT13, ROT47 and Atbash against known examples', () => {
  assert.equal(app.spec.compute({ ...form, cipher: 'rot13', text: 'Hello, World!' }).text, 'Uryyb, Jbeyq!');
  assert.equal(app.rot47('Hello'), 'w6==@');
  assert.equal(app.rot47(app.rot47('P@ss 123!')), 'P@ss 123!');
  assert.equal(app.atbash('Wizard'), 'Draziw');
  assert.equal(app.atbash('abc XYZ'), 'zyx CBA');
});

test('cracking finds the key of a shifted English sentence', () => {
  const secret = app.caesar('Meet me at the old gate at noon.', 7);
  assert.equal(secret, 'Tlla tl ha aol vsk nhal ha uvvu.');
  const r = app.spec.compute({ ...form, cipher: 'crack', text: secret });
  assert.equal(r.items[0].value, 'Meet me at the old gate at noon.');
  assert.equal(r.items[1].value, 'shift 7');
  assert.equal(r.table.rows.length, 25);
});

test('shift of 26 is flagged as no change; digits and symbols are kept', () => {
  const r = app.spec.compute({ ...form, text: 'Room 12B', shift: '26' });
  assert.equal(r.text, 'Room 12B');
  assert.equal(r.items[3].label, 'Note');
  assert.equal(r.items[r.items.length - 1].value, '5'); // R o o m B
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...form, text: '' }), /Type some text/);
  assert.throws(() => app.spec.compute({ ...form, shift: '2.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...form, shift: 'three' }), /valid number for Shift/);
  assert.throws(() => app.spec.compute({ ...form, cipher: 'crack', text: '1234 !!' }), /no letters/);
  assert.throws(() => app.spec.compute({ ...form, cipher: 'enigma' }), /Choose a cipher/);
});
