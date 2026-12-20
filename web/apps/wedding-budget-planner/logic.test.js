const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = {};
app.spec.inputs.forEach(i => { defaults[i.id] = JSON.parse(JSON.stringify(i.value)); });

test('defaults by hand: catering 300 x 2,000 = 600,000; planned 2,090,000; 410,000 left of 2,500,000', () => {
  const r = app.spec.compute(defaults);
  // Other costs: 300 + 250 + 500 + 150 + 120 + 100 + 30 + 40 = 1,490 thousand.
  assert.equal(r.items[0].label, 'Left in the budget');
  assert.equal(r.items[0].value, '410,000 (16.4%)');
  assert.equal(r.items[1].value, '2,090,000');
  assert.equal(r.items[2].value, '380,000'); // 100,000 + 250,000 + 30,000
  assert.equal(r.items[3].value, '1,710,000');
  assert.equal(r.items[4].value, '6,967'); // 2,090,000 / 300 = 6,966.67
  assert.equal(r.items[5].value, 'Catering (300 × 2,000): 600,000 (28.7%)');
  assert.deepEqual(r.table.rows[r.table.rows.length - 1], ['Total', '2,090,000', '380,000', '1,710,000', '83.6%']);
});

test('over budget and a category paid beyond its plan are flagged', () => {
  const r = app.spec.compute({ budget: '100,000', guests: '', perHead: '', cateringPaid: '', items: [
    { item: 'Venue', planned: '80,000', paid: '90,000' }, { item: 'Cards', planned: '30,000', paid: '' }] });
  assert.equal(r.items[0].label, 'Over budget by');
  assert.equal(r.items[0].value, '10,000');
  assert.equal(r.items[3].value, '30,000', 'nothing more is due on the overpaid venue');
  assert.equal(r.items[4].value, 'Enter the number of guests');
  assert.equal(r.items[6].value, 'Venue by 10,000');
  assert.match(r.note, /more than the budget/);
});

test('small buffer warning and blank rows skipped', () => {
  const r = app.spec.compute({ budget: '100000', guests: '50', perHead: '1500', cateringPaid: '75000', items: [
    { item: 'Hall', planned: '20000', paid: '0' }, { item: '', planned: '', paid: '' }] });
  assert.equal(r.table.rows.length, 3); // catering, hall, total
  assert.equal(r.items[0].value, '5,000 (5.0%)'); // 100,000 - 75,000 - 20,000
  assert.equal(r.items[3].value, '20,000');
  assert.match(r.note, /buffer/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...defaults, budget: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...defaults, budget: 'lots' }), /valid number for Total budget/);
  assert.throws(() => app.spec.compute({ ...defaults, guests: '20.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...defaults, items: [{ item: 'Venue', planned: 'abc', paid: '' }] }), /valid number for Venue planned/);
  assert.throws(() => app.spec.compute({ ...defaults, items: [{ item: 'Venue', planned: '-10', paid: '' }] }), /at least 0/);
  assert.throws(() => app.spec.compute({ budget: '1000', guests: '0', perHead: '', cateringPaid: '', items: [] }), /at least one cost/);
  assert.throws(() => app.spec.compute({ ...defaults, cateringPaid: 'half' }), /valid number for Catering paid/);
  assert.throws(() => app.spec.compute({ ...defaults, guests: '0', cateringPaid: '5000' }), /guests and the cost per head/);
});
