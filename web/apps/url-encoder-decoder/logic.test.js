const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('component encoding escapes & = space and Unicode', () => {
  assert.equal(app.encode('a b&c'), 'a%20b%26c');
  assert.equal(app.encode('é'), '%C3%A9');
});
test('full URL keeps separators', () => { assert.equal(app.encode('https://x.com/a b?q=1', true), 'https://x.com/a%20b?q=1'); });
test('plus as space', () => { assert.equal(app.decode('a+b%2B', true), 'a b+'); assert.equal(app.decode('a+b', false), 'a+b'); });
test('defaults encode with 4 escapes', () => {
  const r = app.spec.compute({ mode: 'encode', scope: 'component', plus: true, input: 'name=Ali Khan&city=Lahore' });
  assert.equal(r.text, 'name%3DAli%20Khan%26city%3DLahore');
  assert.equal(r.items[2].value, '4');
});
test('double-encoded text is flagged', () => {
  const r = app.spec.compute({ mode: 'decode', scope: 'component', plus: true, input: 'a%2520b' });
  assert.equal(r.text, 'a%20b'); assert.match(r.note, /encoded twice/);
});
test('broken sequences and broken characters give friendly errors', () => {
  assert.throws(() => app.decode('%E0%A4'), /broken/);
  assert.throws(() => app.encode('\uD800'), /cannot be encoded/);
  assert.throws(() => app.spec.compute({ mode: 'x', input: 'a' }), /encode or decode/);
});
