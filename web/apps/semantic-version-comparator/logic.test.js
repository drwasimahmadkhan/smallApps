const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parse, compare } = require('./logic.js');

const cmp = (x, y) => compare(parse(x), parse(y)).order;

test('numbers compare as numbers: 2.10.0 is newer than 2.9.12 (a minor change)', () => {
  const r = spec.compute({ a: '2.10.0', b: '2.9.12', list: '', strict: false });
  assert.equal(r.items[0].value, '2.10.0 is newer');
  assert.equal(r.items[1].value, '2.10.0 > 2.9.12');
  assert.match(r.items[2].value, /^minor version/);
});

test('the semver.org section 11 example order', () => {
  // 1.0.0-alpha < 1.0.0-alpha.1 < 1.0.0-alpha.beta < 1.0.0-beta < 1.0.0-beta.2 < 1.0.0-beta.11 < 1.0.0-rc.1 < 1.0.0
  const order = ['1.0.0-alpha', '1.0.0-alpha.1', '1.0.0-alpha.beta', '1.0.0-beta', '1.0.0-beta.2', '1.0.0-beta.11', '1.0.0-rc.1', '1.0.0'];
  for (let i = 0; i + 1 < order.length; i++) assert.equal(cmp(order[i], order[i + 1]), -1, `${order[i]} < ${order[i + 1]}`);
  const r = spec.compute({ a: '1.0.0', b: '1.0.0', list: [...order].reverse().join(', '), strict: true });
  assert.deepEqual(r.table.rows.map(x => x[1]), order);
});

test('build metadata is ignored; relaxed mode accepts v1.2 and leading zeros', () => {
  const r = spec.compute({ a: '1.0.0+20240101', b: '1.0.0+exp.sha.5114f85', list: '', strict: true });
  assert.equal(r.items[0].value, 'Same precedence (only build metadata differs)');
  assert.equal(parse('v1.2').norm, '1.2.0');
  assert.equal(cmp('v1.02.3', '1.2.3'), 0);
  assert.equal(cmp('1.0.0', '1.0.0-0'), 1);
  assert.equal(cmp('10.0.0', '9.99.99'), 1);
  assert.equal(cmp('1.0.0-alpha.10', '1.0.0-alpha.9'), 1);
  assert.equal(cmp('123456789012345678901.0.0', '123456789012345678900.0.0'), 1); // beyond 2^53, still exact
});

test('defaults sort the list and name the newest', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.deepEqual(r.table.rows.map(x => x[1]), ['0.9.7', '1.0.0-alpha', '1.0.0-beta.2', '1.0.0-beta.11', '1.0.0-rc.1', '1.0.0']);
  assert.equal(r.items.find(i => i.label === 'Newest in the list').value, '1.0.0');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ a: '', b: '1.0.0', list: '' }), /Enter a version/);
  assert.throws(() => spec.compute({ a: 'one.two', b: '1.0.0', list: '' }), /not a version/);
  assert.throws(() => spec.compute({ a: 'v1.0.0', b: '1.0.0', list: '', strict: true }), /not a version|MAJOR.MINOR.PATCH/);
  assert.throws(() => spec.compute({ a: '1.2', b: '1.0.0', list: '', strict: true }), /exactly three/);
  assert.throws(() => spec.compute({ a: '1.0.0-01', b: '1.0.0', list: '', strict: true }), /leading zeros/);
  assert.throws(() => spec.compute({ a: '1.0.0-', b: '1.0.0', list: '' }), /pre-release/);
  assert.throws(() => spec.compute({ a: '1.0.0', b: '1.0.0', list: '1.0.0, bad!' }), /not a version/);
});
