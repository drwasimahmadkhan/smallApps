const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = () => {
  const v = {};
  for (const i of app.spec.inputs) v[i.id] = JSON.parse(JSON.stringify(i.value));
  return v;
};

test('defaults by hand: Ali 14 + 10 + 6 = 30 earned, 10 spent, 20 left; Hira 12 + 8 + 7 = 27', () => {
  const r = app.spec.compute(base());
  assert.deepEqual(r.table.rows[0], ['Ali', '30', '10', '20', 'Ice cream, Extra cartoon time', 'Trip to the park (5 more stars)']);
  assert.deepEqual(r.table.rows[1], ['Hira', '27', '0', '27', 'Ice cream, Extra cartoon time, Trip to the park', 'New story book (13 more stars)']);
  assert.equal(r.items[0].value, '20 stars to spend; can have Extra cartoon time now; next: Trip to the park (5 more stars)');
  assert.equal(r.items[2].value, '57');
  assert.equal(r.items[3].value, 'Brushed teeth (26)');
});

test('one star short reads "1 more star"; a child with every reward is told so', () => {
  const r = app.spec.compute({ children: 'Sam', used: '', log: [{ child: 'sam', habit: 'Made bed', stars: '3', times: '3' }],
    rewards: [{ name: 'Sticker', cost: '10' }, { name: 'Toy', cost: '5' }] });
  assert.deepEqual(r.table.rows[0], ['Sam', '9', '0', '9', 'Toy', 'Sticker (1 more star)']);
  const all = app.spec.compute({ children: 'Sam', used: 'Sam: 0', log: [{ child: 'Sam', habit: 'x', stars: '', times: '50' }], rewards: [{ name: 'Toy', cost: '5' }] });
  assert.equal(all.table.rows[0][5], 'Can have every reward');
  assert.equal(all.table.rows[0][1], '50');
});

test('reads stars spent written as "Ali 10", "Ali: 10" or "Ali=10"', () => {
  const names = new Map([['ali', 'Ali'], ['hira', 'Hira']]);
  assert.deepEqual([...app.parseUsed('Ali: 10; hira=3', names)], [['Ali', 10], ['Hira', 3]]);
  assert.deepEqual([...app.parseUsed('', names)], []);
  assert.throws(() => app.parseUsed('Ali10', names), /like "Ali 10"/);
});

test('refuses unknown children, spending more than earned and bad numbers', () => {
  assert.throws(() => app.spec.compute(Object.assign(base(), { used: 'Ali 31' })), /spent 31 stars but has only earned 30/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { used: 'Omar 3' })), /"Omar" \(stars used\) is not in the children list/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { used: 'Ali lots' })), /valid number for stars used by Ali/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { log: [{ child: 'Ali', habit: 'x', stars: '1', times: '2.5' }] })), /whole number/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { log: [{ child: 'Zed', habit: 'x', stars: '1', times: '2' }] })), /not in the children list/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { rewards: [] })), /at least one reward/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { children: '' })), /at least one child/);
});
