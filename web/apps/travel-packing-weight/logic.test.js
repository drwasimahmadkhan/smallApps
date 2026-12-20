const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, suggestMove } = require('./logic.js');
const items = [
  { item: 'Clothes', weight: '6', unit: 'kg', qty: '1', bag: 'checked1' },
  { item: 'Shoes (pair)', weight: '1.2', unit: 'kg', qty: '2', bag: 'checked1' },
  { item: 'Dry fruit gifts', weight: '6', unit: 'kg', qty: '1', bag: 'checked1' },
  { item: 'Toiletries', weight: '1.5', unit: 'kg', qty: '1', bag: 'checked1' },
  { item: 'Books', weight: '800', unit: 'g', qty: '4', bag: 'checked1' },
  { item: 'Gifts', weight: '700', unit: 'g', qty: '1', bag: 'checked1' },
  { item: 'Laptop', weight: '2', unit: 'kg', qty: '1', bag: 'cabin' },
  { item: 'Camera', weight: '900', unit: 'g', qty: '1', bag: 'cabin' },
  { item: 'Snacks', weight: '1', unit: 'kg', qty: '1', bag: 'cabin' }];
const base = { items, checkedLimit: '23', mode: 'perBag', bagsAllowed: '1', cabinLimit: '7', personalLimit: '', checkedEmpty: '4', cabinEmpty: '2' };
const run = o => spec.compute(Object.assign({}, base, o));

test('defaults by hand: checked 19.8 kg packed + 4 kg suitcase = 23.8 kg, 0.8 over; cabin 3.9 + 2 = 5.9 kg', () => {
  const r = run({});
  assert.deepEqual(r.items.map(i => i.value), ['Not within the limits: see the note below', '23.8 kg of 23.0 kg: 0.8 kg OVER',
    '5.9 kg of 7.0 kg: 1.1 kg spare', '29.7 kg (65.5 lb)']);
  assert.match(r.note, /^Checked bag 1 is 0\.8 kg over: move 1 x Books \(0\.8 kg\) to the cabin bag\./);
  assert.deepEqual(r.table.rows[0], ['Clothes', 'Checked bag 1', '6.0 kg', '1', '6.0 kg']);
  assert.ok(r.bars[0].value < 0);
});

test('after moving one book everything fits exactly', () => {
  const moved = items.map(i => (i.item === 'Books' ? Object.assign({}, i, { qty: '3' }) : i)).concat([{ item: 'Book', weight: '0.8', unit: 'kg', qty: '1', bag: 'cabin' }]);
  const r = run({ items: moved });
  assert.equal(r.items[0].value, 'Everything is within the limits');
  assert.equal(r.items[1].value, '23.0 kg of 23.0 kg: 0.0 kg spare');
  assert.equal(r.items[2].value, '6.7 kg of 7.0 kg: 0.3 kg spare');
});

test('combined allowance, pounds, a personal item and too many bags', () => {
  const two = [{ item: 'A', weight: '33', unit: 'lb', qty: '1', bag: 'checked1' }, { item: 'B', weight: '10', unit: 'kg', qty: '1', bag: 'checked2' },
    { item: 'Handbag', weight: '1.5', unit: 'kg', qty: '1', bag: 'personal' }];
  // 33 lb = 14.97 kg + 4 = 18.97; 10 + 4 = 14; together 32.97 kg against a 30 kg total
  const r = run({ items: two, mode: 'total', checkedLimit: '30', bagsAllowed: '2' });
  assert.equal(r.items[1].value, '19.0 kg (41.8 lb)');
  assert.equal(r.items[3].value, '1.5 kg (3.3 lb), no limit set');
  assert.equal(r.items[4].value, '33.0 kg of 30.0 kg: 3.0 kg OVER');
  const one = run({ items: two, bagsAllowed: '1', checkedLimit: '23' });
  assert.match(one.note, /packing 2 checked bags but the ticket allows 1/);
});

test('no room anywhere: the note says how much to take out; the lightest fitting move is chosen', () => {
  const r = run({ cabinLimit: '6' });
  assert.match(r.note, /Checked bag 1 is 0\.8 kg over: take out or wear about 0\.8 kg/);
  const pick = suggestMove([{ name: 'Big', each: 2, qty: 1 }, { name: 'Small', each: 0.5, qty: 3 }], 0.9, 1.5);
  assert.equal(pick.it.name, 'Small');
  assert.equal(pick.k, 2);
});

test('refuses impossible weights and settings with a clear message', () => {
  assert.throws(() => run({ items: [{ item: 'Rock', weight: '0', unit: 'kg', qty: '1', bag: 'cabin' }] }), /more than zero/);
  assert.throws(() => run({ items: [{ item: 'Sofa', weight: '150', unit: 'kg', qty: '1', bag: 'cabin' }] }), /more than any bag allows/);
  assert.throws(() => run({ items: [{ item: 'X', weight: '1', unit: 'stone', qty: '1', bag: 'cabin' }] }), /Choose a valid unit for X/);
  assert.throws(() => run({ items: [{ item: 'X', weight: '1', unit: 'kg', qty: '1.5', bag: 'cabin' }] }), /whole number/);
  assert.throws(() => run({ checkedLimit: 'twenty' }), /valid number for checked baggage limit/);
  assert.throws(() => run({ items: [] }), /at least one item/);
  assert.throws(() => run({ mode: 'pieces' }), /Choose a valid way/);
});
