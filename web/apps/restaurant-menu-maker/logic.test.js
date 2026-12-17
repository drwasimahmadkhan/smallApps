const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const items = [
  { section: 'Karahi', item: 'Chicken Karahi', price: '1,100', price2: '2,000', desc: '' },
  { section: '', item: 'Mutton Karahi', price: '1900', price2: '3600', desc: '' },
  { section: 'BBQ', item: 'Seekh Kabab', price: '700', price2: '', desc: 'Four pieces' },
  { section: '', item: 'Chicken Tikka', price: '650', price2: '', desc: '' }];
const base = { title: 'Darbar', subtitle: '', currency: 'Rs', label1: 'Half', label2: 'Full', width: '30', sort: 'entered', note: '', items };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('dot leaders by hand: 30 − 13 letters − 3 digits − 2 spaces = 12 dots', () => {
  assert.deepEqual(app.leader('Chicken Tikka', '650', 30), ['Chicken Tikka ' + '.'.repeat(12) + ' 650']);
  // a long name wraps within 30 − 5 − 5 = 20 characters; the last line carries 30 − 15 − 5 − 2 = 8 dots
  assert.deepEqual(app.leader('Special Family Platter for Six', '4,500', 30), ['Special Family', 'Platter for Six ' + '.'.repeat(8) + ' 4,500']);
});
test('the menu by hand: sections in order, blank section keeps the one above, two prices with headings', () => {
  const r = run({});
  assert.equal(r.text, [
    // "Half / Full" is 11 characters, so 19 spaces before it; "Chicken Karahi" (14) is longer than the
    // 30 − 13 − 5 = 12 characters left beside its prices, so it wraps and "Karahi" gets 30 − 6 − 13 − 2 = 9 dots
    '            DARBAR', '         Prices in Rs', '', 'KARAHI', ' '.repeat(19) + 'Half / Full',
    'Chicken', 'Karahi ......... 1,100 / 2,000', 'Mutton', 'Karahi ......... 1,900 / 3,600', '', 'BBQ', '---',
    'Seekh Kabab .............. 700', '  Four pieces', 'Chicken Tikka ............ 650'].join('\n'));
  assert.ok(r.text.split('\n').filter(l => l.includes('...') || l.includes('. ')).every(l => l.length === 30));
});
test('summary by hand: cheapest 650, dearest 1,900, average (1,100 + 1,900 + 700 + 650) / 4 = 1,087.5 -> 1,088', () => {
  const r = run({});
  assert.equal(r.items[0].value, '4 in 2 sections');
  assert.equal(r.items[1].value, 'Chicken Tikka, Rs 650');
  assert.equal(r.items[2].value, 'Mutton Karahi, Rs 1,900');
  assert.equal(r.items[3].value, 'Rs 1,088');
});
test('sorting within sections, and prices with paisa', () => {
  const low = run({ sort: 'low' }).table.rows.map(x => x[1]);
  assert.deepEqual(low, ['Chicken Karahi', 'Mutton Karahi', 'Chicken Tikka', 'Seekh Kabab']);
  assert.ok(run({ sort: 'low' }).text.indexOf('Chicken Tikka') < run({ sort: 'low' }).text.indexOf('Seekh Kabab'));
  const az = run({ sort: 'az', items: [{ section: 'Tea', item: 'Zafrani chai', price: '120' }, { item: 'Doodh patti', price: '99.5' }] });
  assert.deepEqual(az.table.rows.map(x => [x[1], x[2]]), [['Doodh patti', '99.50'], ['Zafrani chai', '120']]);
});
test('refuses missing names and prices, bad numbers and widths with a friendly message', () => {
  assert.throws(() => run({ items: [{ section: 'BBQ', item: 'Tikka', price: '' }] }), /Tikka: give it a price/);
  assert.throws(() => run({ items: [{ section: 'BBQ', item: '', price: '500' }] }), /write the dish name/);
  assert.throws(() => run({ items: [{ item: 'Tikka', price: 'six hundred' }] }), /valid number for the price of Tikka/);
  assert.throws(() => run({ items: [{ item: 'Tikka', price: '-650' }] }), /at least 0/);
  assert.throws(() => run({ items: [{ item: 'Tikka', price: '650.555' }] }), /2 decimal places/);
  assert.throws(() => run({ items: [] }), /at least one dish/);
  assert.throws(() => run({ width: '20' }), /at least 30/);
  assert.throws(() => run({ title: '' }), /restaurant name/);
  assert.throws(() => run({ sort: 'hasOwnProperty' }), /valid order/);
});
