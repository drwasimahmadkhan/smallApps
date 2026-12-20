const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseLine, categorise } = require('./logic.js');
const list = '2 kg atta @ 120\npyaz 1 kg @ 200\n1 kg tomatoes @ 160\n500 g tomato @ 160\neggs 1 dozen @ 360\nmilk 2 l @ 220\n500 g chicken @ 700\ndahi 1 kg @ 240\nhaldi\nsurf 1 pack @ 450\nbread';
const base = { list, format: 'whatsapp', currency: 'Rs', hideBought: false };

test('defaults by hand: 240 + 200 + 240 + 360 + 440 + 350 + 240 + 450 = Rs 2,520 for 10 items', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.items.map(i => i.value), ['10 of 10', '7', 'Rs 2,520 (some items have no price)', '1 item listed more than once']);
  assert.deepEqual(r.table.rows[1], ['Vegetables', '1.5 kg Tomatoes', 'Rs 240', 'No']); // 1 kg + 500 g merged
  assert.deepEqual(r.table.rows[2], ['Meat and fish', '500 g Chicken', 'Rs 350', 'No']);  // half a kg at 700
  const t = r.text.split('\n');
  assert.equal(t[0], '*Grocery list (10 items to buy, about Rs 2,520)*');
  assert.deepEqual(t.slice(2, 5), ['*Vegetables*', '- 1 kg Pyaz', '- 1.5 kg Tomatoes']);
});

test('reads amounts written many ways, and prices per kg, litre, dozen or piece', () => {
  assert.deepEqual([parseLine('eggs x12', 1).qty, parseLine('7up 2', 1).qty, parseLine('1/2 kg butter', 1).qty, parseLine('wax 2', 1).name], [12, 2, 500, 'wax']);
  assert.equal(parseLine('eggs 1 dozen @ 30/pc', 1).cost, 360);
  assert.equal(parseLine('chicken 500 g @ Rs 700 per kg', 1).cost, 350);
  assert.equal(parseLine('oil 750 ml @ 600', 1).cost, 450);
  assert.equal(parseLine('bread @ 180', 1).cost, 180);
  assert.equal(parseLine('[x] milk', 1).bought, true);
});

test('sections: Roman Urdu names, spices before vegetables, your own headings, and bought items', () => {
  assert.equal(categorise('lal mirch powder'), 'Spices and condiments');
  assert.equal(categorise('hari mirch'), 'Vegetables');
  assert.equal(categorise('dishwash soap'), 'Household and cleaning');
  assert.equal(categorise('Orange juice'), 'Snacks and drinks');
  assert.equal(categorise('quinoa'), 'Other');
  const r = spec.compute({ list: 'Frozen:\nparatha 2 pack\n\n[x] milk 1 l\nmilk 1 l', format: 'checklist', currency: '', hideBought: false });
  assert.deepEqual(r.table.rows.map(x => x[0] + ': ' + x[1] + ': ' + x[3]), ['Frozen: 2 packs Paratha: No', 'Frozen: 1 l Milk: Yes', 'Frozen: 1 l Milk: No']);
  const b = spec.compute({ list: '[x] milk\n- eggs 6\nbread', format: 'plain', currency: 'Rs', hideBought: true });
  assert.equal(b.items[0].value, '2 of 3');
  assert.equal(b.text, 'Grocery list (2 items to buy)\n\nDAIRY AND EGGS\n- 6 Eggs\n\nBREAD AND BAKERY\n- Bread');
});

test('refuses lines that cannot be read with a clear message', () => {
  const one = l => Object.assign({}, base, { list: l });
  assert.throws(() => spec.compute(one('atta 2 kg @ cheap')), /Line 1 price after @/);
  assert.throws(() => spec.compute(one('0 kg atta')), /more than zero/);
  assert.throws(() => spec.compute(one('2 l')), /not only an amount/);
  assert.throws(() => spec.compute(one('box 2')), /not only an amount/);
  assert.throws(() => spec.compute(one('mango 3 @ 50/kg')), /price is per weight but the amount is not/);
  assert.throws(() => spec.compute(one('mango @ 50/constructor')), /not per "constructor"/);
  assert.throws(() => spec.compute(one('\n  \n')), /at least one item/);
  assert.throws(() => spec.compute(Object.assign({}, base, { format: 'pdf' })), /Choose a valid format/);
});
