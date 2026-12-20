const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const items = [
  { desc: 'Cement bag 50 kg', unit: 'bags', ordered: '200', before: '100', now: '60' },
  { desc: 'Steel bar 12 mm', unit: 'ton', ordered: '1.5', before: '', now: '1.5' },
  { desc: 'Sand', unit: 'truck', ordered: '', before: '', now: '1' },
  { desc: 'Cement bag 50 kg (SRC)', unit: 'bags', ordered: '', before: '', now: '20' }];
const base = { from: 'Pak Building Materials', to: 'Zaman Builders', number: 'DC-7', date: '2026-12-17', ref: 'PO-2291', vehicle: 'PRB 4512', driver: '', items, remarks: '' };

test('hand example: 200 ordered, 100 before, 60 now leaves 40 bags pending; quantities add up per unit', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '80 bags, 1.5 ton, 1 truck');
  assert.equal(r.items[1].value, '4');
  assert.equal(r.items[2].value, 'Cement bag 50 kg: 40 bags');
  assert.equal(r.items[3].value, 'Thursday, 17 December 2026');
});
test('the challan lists ordered, sent now and pending, with dashes when nothing was ordered', () => {
  const r = app.spec.compute(base);
  assert.match(r.text, /1 {3}Cement bag 50 kg +bags +200 +60 +40\n/);
  assert.match(r.text, /3 {3}Sand +truck +- +1 +-\n/);
  assert.match(r.text, /Against PO \/ invoice: PO-2291\nVehicle: PRB 4512\n/);
  assert.match(r.text, /Total sent now: 80 bags, 1\.5 ton, 1 truck/);
});
test('everything delivered says so; unit defaults to pcs', () => {
  const r = app.spec.compute({ ...base, items: [{ desc: 'Tiles', unit: '', ordered: '10', before: '4', now: '6' }] });
  assert.equal(r.items[2].value, 'Nothing; all ordered items are delivered');
  assert.equal(r.items[0].value, '6 pcs');
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'Tiles', unit: 'box', ordered: '10', before: '5', now: '6' }] }), /11 box sent in total is more than the 10 ordered/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'Tiles', unit: 'box', ordered: '', before: '5', now: '6' }] }), /quantity ordered/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'Tiles', unit: 'box', now: 'six' }] }), /valid number/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'Tiles', unit: 'box', now: '0' }] }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, items: [] }), /at least one item/);
  assert.throws(() => app.spec.compute({ ...base, to: '' }), /delivered to/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'Tiles', before: '-1', ordered: '5', now: '1' }] }), /greater than 0/);
});
