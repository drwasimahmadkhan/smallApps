const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = o => Object.assign({ guests: JSON.parse(JSON.stringify(app.spec.inputs[0].value)), chance: '50', seats: '10', kidSeats: true }, o);

test('headcount by hand: 27 invited, 14 confirmed, 14 + half of 7 = 17.5 -> 18 expected', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, '27 people in 6 parties (21 adults, 6 children)');
  assert.equal(r.items[1].value, '14 (9 adults, 5 children)');
  assert.equal(r.items[2].label, 'Expected (confirmed + 50% of 7 unsure)');
  assert.equal(r.items[2].value, '18');
  assert.equal(r.items[3].value, '6');
  assert.equal(r.items[4].value, '2 for 18 expected seats; 3 if everyone unsure comes');
  assert.equal(r.items[5].value, 'Dr. Rizvi');
});

test('dietary tally: veg 2 confirmed, up to 7 if the Ahmed family (5) comes', () => {
  const r = app.spec.compute(base());
  const t = Object.fromEntries(r.table.rows.map(x => [x[0], x.slice(1, 3)]));
  assert.deepEqual(t['Veg'], ['2', '7']);
  assert.deepEqual(t['Diabetic'], ['1', '1']);
  assert.deepEqual(t['Nut allergy'], ['1', '1']);
  assert.deepEqual(t['Gluten-free'], ['0', '1']);
  assert.deepEqual(app.parseDiet('2 veg, Halal', 4, 'X'), [{ tag: 'veg', count: 2 }, { tag: 'halal', count: 4 }]);
});

test('children without seats, a sure crowd and group headcounts', () => {
  const r = app.spec.compute(base({ kidSeats: false, chance: '100' }));
  // every unsure guest comes: 14 + 7 = 21 people; seats for adults only = 9 + 6 = 15 -> 2 tables
  assert.equal(r.items[2].value, '21');
  assert.equal(r.items[4].value, '2 for 15 expected seats; 2 if everyone unsure comes');
  assert.deepEqual(r.bars.map(b => [b.label, b.value]), [['Bride\u2019s side', 12], ['Groom\u2019s side', 7], ['Friends', 2]]);
});

test('refuses impossible counts, duplicates and bad input with a clear message', () => {
  const one = o => base({ guests: [Object.assign({ name: 'Malik', adults: '2', kids: '0', rsvp: 'yes', diet: '' }, o)] });
  assert.throws(() => app.spec.compute(one({ diet: '3 veg' })), /3 people with "veg" but the party is only 2/);
  assert.throws(() => app.spec.compute(one({ adults: '0' })), /no adults or children/);
  assert.throws(() => app.spec.compute(one({ adults: 'two' })), /valid number for adults for Malik/);
  assert.throws(() => app.spec.compute(one({ rsvp: 'perhaps' })), /Choose a valid RSVP for Malik/);
  assert.throws(() => app.spec.compute(base({ guests: [{ name: 'A', adults: '1' }, { name: 'a', adults: '1' }] })), /on the list twice/);
  assert.throws(() => app.spec.compute(base({ seats: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(base({ chance: '120' })), /at most 100/);
  assert.throws(() => app.spec.compute(base({ guests: [] })), /at least one guest/);
});
