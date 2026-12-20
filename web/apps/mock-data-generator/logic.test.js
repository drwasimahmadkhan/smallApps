const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { generate, parseFields, spec } = require('./logic.js');
const form = { count: '25', fields: 'id, name, email, phone, street, city, postcode, country, age', locale: 'pk', format: 'json', seed: '7' };

test('same seed gives the same records, another seed differs', () => {
  const f = parseFields(form.fields);
  assert.deepEqual(generate(30, f, 'pk', 7), generate(30, f, 'pk', 7));
  assert.notDeepEqual(generate(30, f, 'pk', 7), generate(30, f, 'pk', 8));
});
test('records have the requested fields in order, sequential ids and sane values', () => {
  const recs = JSON.parse(spec.compute(form).text);
  assert.equal(recs.length, 25);
  assert.deepEqual(Object.keys(recs[0]), ['id', 'name', 'email', 'phone', 'street', 'city', 'postcode', 'country', 'age']);
  assert.deepEqual(recs.map(r => r.id), Array.from({ length: 25 }, (_, i) => i + 1));
  for (const r of recs) {
    assert.match(r.email, /^[a-z]+\.[a-z]+\d*@example\.(com|org|net)$/);
    assert.match(r.phone, /^\+92 3[0-4]\d \d{7}$/);
    assert.ok(r.age >= 18 && r.age <= 80);
    assert.equal(r.country, 'Pakistan');
  }
  assert.equal(new Set(recs.map(r => r.email)).size, 25, 'emails are unique');
});
test('US style: fictional 555-01xx phones and zip codes kept as text', () => {
  const recs = generate(200, ['phone', 'postcode'], 'us', 1);
  assert.ok(recs.every(r => /^\(\d{3}\) 555-01\d\d$/.test(r.phone)));
  assert.ok(recs.some(r => r.postcode === '02108'), 'Boston zip keeps its leading zero');
});
test('CSV quotes addresses with commas and reads back', () => {
  const r = spec.compute({ ...form, format: 'csv', count: '5', fields: 'name, street' });
  const rows = L.parseCSV(r.text.trim());
  assert.equal(rows.length, 6);
  assert.deepEqual(rows[0], ['name', 'street']);
  assert.match(rows[1][1], /^House \d+, Street \d+, /);
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, count: '0' }), /at least 1/);
  assert.throws(() => spec.compute({ ...form, count: '5000' }), /at most 1000/);
  assert.throws(() => spec.compute({ ...form, count: 'ten' }), /valid number/);
  assert.throws(() => spec.compute({ ...form, fields: 'name, salary' }), /"salary" is not a field/);
  assert.throws(() => spec.compute({ ...form, fields: 'name, name' }), /only once/);
  assert.throws(() => spec.compute({ ...form, seed: '-1' }), /at least 0/);
});
test('hex counts are refused', () => {
  assert.throws(() => spec.compute({ ...form, count: '0x10' }), /valid number/);
});
