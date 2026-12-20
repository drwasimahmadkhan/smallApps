const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, feeding } = require('./logic.js');
const defaults = {};
for (const i of spec.inputs) defaults[i.id] = typeof i.value === 'function' ? '' : JSON.parse(JSON.stringify(i.value));
const run = v => spec.compute(Object.assign({}, defaults, { today: '2026-12-17' }, v));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('feeding by hand: 100 g × 2 = 200 g a day; a 3 kg bag lasts 15 days; Rs 4,500 / 15 = Rs 300 a day', () => {
  const r = run({});
  assert.equal(item(r, 'Food a day'), '200 g (2 × 100 g)');
  assert.equal(item(r, 'One bag lasts'), '15 days');
  assert.equal(item(r, 'Food runs out'), '2026-12-25, in 8 days'); // opened 10 Dec + 15
  assert.equal(item(r, 'Food cost'), 'Rs 300 a day, Rs 9,000 per 30 days');
});

test('care due list by hand (today 17 Dec 2026)', () => {
  const r = run({});
  assert.deepEqual(r.table.rows, [
    ['Bruno', 'Deworming', '2026-09-01', '2026-12-01', 'OVERDUE by 16 days'],
    ['Bruno', 'Vaccine: Rabies', '2025-12-20', '2026-12-20', 'soon: in 3 days'],
    ['Bruno', 'Flea / tick: Spot-on', '2026-11-25', '2026-12-25', 'soon: in 8 days'],
    ['Mano', 'Vaccine: FVRCP', '2026-06-10', '2027-06-10', 'in 175 days']
  ]);
  assert.equal(item(r, 'Overdue care'), 'Bruno: deworming');
  assert.equal(item(r, 'Care spending, last 12 months'), 'Rs 9,300'); // 2,500 + 600 + 1,200 + 2,000 + 3,000
  assert.match(r.text, /Mano\n {2}2026-10-15 {2}Vet visit: Checkup — Rs 2,000/);
});

test('two pets sharing a bag, partial days, and an empty bag', () => {
  // 80 g × 3 × 2 pets = 480 g a day; 10 kg / 480 g = 20.8 -> 20 whole days
  assert.deepEqual(feeding(80, 3, 2, 10), { perDay: 480, days: 20 });
  const r = run({ grams: '80', meals: '3', pets: '2', bag: '10', opened: '2026-11-20' });
  assert.equal(item(r, 'Food a day'), '480 g (3 × 80 g × 2 pets)');
  assert.equal(item(r, 'Food runs out'), '2026-12-10: the bag should be empty already (7 days ago)');
  const later = run({ care: [], opened: '' });
  assert.equal(item(later, 'Food runs out'), undefined);
  assert.equal(later.text, 'No care records yet.');
});

test('a newer record replaces the older one of the same care', () => {
  const care = defaults.care.concat([{ date: '2026-12-15', pet: 'bruno', kind: 'deworm', what: '', every: '3', cost: '650' }]);
  const r = run({ care });
  assert.equal(item(r, 'Overdue care'), 'nothing');
  assert.deepEqual(r.table.rows.find(x => x[1] === 'Deworming'), ['bruno', 'Deworming', '2026-12-15', '2027-03-15', 'in 88 days']);
});

test('refuses bad feeding and care entries with a friendly message', () => {
  assert.throws(() => run({ grams: '0' }), /greater than 0/);
  assert.throws(() => run({ meals: '2.5' }), /whole number/);
  assert.throws(() => run({ bag: 'big' }), /valid number for Bag size/);
  assert.throws(() => run({ grams: '2000', meals: '2', bag: '3' }), /less than one day/);
  assert.throws(() => run({ opened: '2027-01-01' }), /opened after today/);
  assert.throws(() => run({ care: [{ date: '2026-12-01', pet: '', kind: 'vet' }] }), /which pet/);
  assert.throws(() => run({ care: [{ date: '2026-12-01', pet: 'Bruno', kind: 'spa' }] }), /Choose a valid Care row 1 type/);
  assert.throws(() => run({ care: [{ date: '2026-12-01', pet: 'Bruno', kind: 'vet', every: '0' }] }), /at least 1/);
});
