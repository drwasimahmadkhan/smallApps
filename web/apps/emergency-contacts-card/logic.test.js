const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, phone } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = typeof i.value === 'function' ? i.value() : JSON.parse(JSON.stringify(i.value));
base.updated = '2026-12-17';
const run = o => spec.compute(Object.assign({}, base, o));

test('the card text, line by line', () => {
  const r = run({ doctor: 'Dr Khan 042-35761234', address: 'House 5, Street 2,\n  Model Town, Lahore' });
  assert.equal(r.text, [
    'EMERGENCY INFORMATION', '',
    'Name: Ahmed Raza', 'Blood group: B+', 'Allergies: Penicillin', 'Medical conditions: Asthma', 'Medicines: Salbutamol inhaler',
    'Doctor: Dr Khan 042-35761234', 'Address: House 5, Street 2, Model Town, Lahore', '',
    'IN AN EMERGENCY PLEASE CALL', '1. Sara Raza (Wife): 0300-1234567', '2. Imran Raza (Brother): 0321 7654321', '',
    'EMERGENCY NUMBERS (PAKISTAN)', 'Rescue (ambulance, fire, rescue): 1122', 'Police: 15', 'Edhi ambulance: 115', 'Fire brigade: 16', 'Motorway Police: 130', '',
    'Updated: 2026-12-17'].join('\n'));
  assert.equal(r.items[3].value, 'nothing');
});

test('blank fields are left off and listed; numbers can be switched off', () => {
  const r = run({ pk: false, updated: '', blood: 'O-' });
  assert.ok(!/Doctor:|Address:|1122|Updated/.test(r.text));
  assert.equal(r.items[0].value, 'Ahmed Raza, blood group O−');
  assert.equal(r.items[3].value, 'doctor, address');
  assert.equal(r.items[1].value, 'Sara Raza: 0300-1234567');
  assert.deepEqual(r.table.rows[1], [2, 'Imran Raza', 'Brother', '0321 7654321']);
});

test('phone numbers: Pakistani mobile, +92, landline and abroad', () => {
  assert.equal(phone(' 0300  1234567 ', 'Sara'), '0300 1234567');
  assert.equal(phone('+92 300 1234567', 'Sara'), '+92 300 1234567');
  assert.equal(phone('(042) 3576-1234', 'Home'), '(042) 3576-1234');
  assert.equal(phone('+44 20 7946 0958', 'Uncle'), '+44 20 7946 0958');
  assert.throws(() => phone('0300-123456', 'Sara'), /should have 11 digits.*it has 10/);
  assert.throws(() => phone('+92 300 12345678', 'Sara'), /\+92 and 10 more digits/);
  assert.throws(() => phone('12345', 'Sara'), /7 to 15 digits/);
  assert.throws(() => phone('0300-CALL-ME', 'Sara'), /only have digits/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ name: '  ' }), /Enter your name/);
  assert.throws(() => run({ blood: 'C+' }), /Choose a valid blood group/);
  assert.throws(() => run({ blood: 'constructor' }), /Choose a valid blood group/);
  assert.throws(() => run({ contacts: [] }), /at least one person to call/);
  assert.throws(() => run({ contacts: [{ who: 'Sara', relation: 'Wife', phone: '' }] }), /Enter a phone number for Sara/);
  assert.throws(() => run({ contacts: Array.from({ length: 9 }, () => ({ who: 'A', relation: '', phone: '0300-1234567' })) }), /at most 8/);
  assert.throws(() => run({ allergies: 'x'.repeat(151) }), /Allergies is too long/);
  assert.throws(() => run({ updated: '2026-02-31' }), /not a real calendar date/);
});
