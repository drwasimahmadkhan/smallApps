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
test('form encoding: + for space and ! \' ( ) ~ escaped, as browsers send forms', () => {
  assert.equal(app.encode("Ali Khan (CEO)! it's ~ok*", 'form'), 'Ali+Khan+%28CEO%29%21+it%27s+%7Eok*');
  assert.equal(app.decode('Ali+Khan+%28CEO%29%21', true), 'Ali Khan (CEO)!');
});
test('query parameters are listed, decoded', () => {
  const r = app.spec.compute({ mode: 'decode', scope: 'component', plus: true, input: 'https://x.pk/s?q=chai+%26+biscuits&city=Lahore&empty=#top' });
  assert.deepEqual(r.table.rows, [['q', 'chai & biscuits'], ['city', 'Lahore'], ['empty', '']]);
  assert.equal(r.items[2].label, 'Percent codes decoded (%XX)');
  assert.equal(r.items[2].value, '1');
  assert.equal(app.params('no query here', true).length, 0);
});
test('broken sequences and broken characters give friendly errors', () => {
  assert.throws(() => app.spec.compute({ mode: 'encode', scope: 'base64', plus: true, input: 'a' }), /Choose a valid encoding type/);
  assert.throws(() => app.decode('100%'), /broken/);
  assert.throws(() => app.decode('%E0%A4'), /broken/);
  assert.throws(() => app.encode('\uD800'), /cannot be encoded/);
  assert.throws(() => app.spec.compute({ mode: 'x', input: 'a' }), /encode or decode/);
});
