const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseList, parseTicks } = require('./logic.js');
const list = '# Before leaving\nSwitch off geyser and gas\nUnplug TV and router\nLock windows and back door\nGive spare key to neighbour\n# Take with you\nCNIC and wallet\nPhone and charger\nHouse keys';
const base = { title: 'Trip', list, ticked: '1, 2, 5', view: 'progress' };

test('defaults by hand: 3 of 7 ticked is 43%, 4 left, next is item 3', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.items.map(i => i.value), ['3 of 7 (43%)', '4', '3. Lock windows and back door', '0 of 2']);
  assert.deepEqual(r.bars.map(b => b.display), ['2/4', '1/3']);
  assert.equal(r.bars[0].value, 50);
  assert.deepEqual(r.table.rows[4], ['5', 'CNIC and wallet', 'Take with you', 'Yes']);
});

test('text shows ticks, a blank copy resets every box, and "left" lists only what remains', () => {
  const p = spec.compute(base).text.split('\n');
  assert.equal(p[0], 'Trip');
  assert.equal(p[2], 'BEFORE LEAVING');
  assert.equal(p[3], '[x] 1. Switch off geyser and gas');
  assert.equal(p[5], '[ ] 3. Lock windows and back door');
  const blank = spec.compute(Object.assign({}, base, { view: 'blank' })).text;
  assert.equal((blank.match(/\[x\]/g) || []).length, 0);
  assert.equal((blank.match(/\[ \]/g) || []).length, 7);
  const left = spec.compute(Object.assign({}, base, { view: 'left' })).text;
  assert.ok(!left.includes('CNIC'));
  assert.ok(left.includes('[ ] 7. House keys'));
});

test('reset: clearing ticks gives 0 of 7; "all" ticks everything; ranges expand', () => {
  assert.equal(spec.compute(Object.assign({}, base, { ticked: '' })).items[0].value, '0 of 7 (0%)');
  const all = spec.compute(Object.assign({}, base, { ticked: 'ALL' }));
  assert.equal(all.items[0].value, '7 of 7 (100%)');
  assert.equal(all.items[2].value, 'All done: clear the ticks to reset');
  assert.deepEqual([...parseTicks('2-4, 4 7', 7)].sort(), [2, 3, 4, 7]);
});

test('pasted markdown checklists: markers are stripped and [x] marks are reported, not silently counted', () => {
  const p = parseList('- [x] Milk\n- [ ] Eggs\n* Bread\n\n   ');
  assert.deepEqual(p.items.map(i => i.item), ['Milk', 'Eggs', 'Bread']);
  assert.equal(p.pastedTicks, 1);
  const r = spec.compute({ title: '', list: '- [x] Milk\n- [ ] Eggs', ticked: '', view: 'progress' });
  assert.equal(r.items[0].value, '0 of 2 (0%)');
  assert.match(r.note, /1 pasted line was marked \[x\]/);
  assert.equal(r.text.split('\n')[0], 'Checklist');
});

test('bad ticks and empty lists are refused with a clear message', () => {
  assert.throws(() => spec.compute(Object.assign({}, base, { ticked: '9' })), /Item 9 does not exist: the checklist has 7 items/);
  assert.throws(() => spec.compute(Object.assign({}, base, { ticked: '5-2' })), /runs backwards: write it as 2-5/);
  assert.throws(() => spec.compute(Object.assign({}, base, { ticked: 'two' })), /not an item number/);
  assert.throws(() => spec.compute(Object.assign({}, base, { ticked: '0' })), /at least 1/);
  assert.throws(() => spec.compute(Object.assign({}, base, { list: '# Only a heading\n\n' })), /at least one item/);
  assert.throws(() => spec.compute(Object.assign({}, base, { view: 'constructor' })), /Choose a valid text to copy/);
});
