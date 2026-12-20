const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, diff, render, splitLines } = require('./logic.js');

const sig = ops => ops.map(o => (o.type === 'same' ? ' ' : o.type === 'del' ? '-' : '+') + o.text).join('|');

test('apple/banana/cherry vs apple/blueberry/cherry/date', () => {
  const ops = diff(['apple', 'banana', 'cherry'], ['apple', 'blueberry', 'cherry', 'date']);
  assert.equal(sig(ops), ' apple|-banana|+blueberry| cherry|+date');
  const r = spec.compute({ a: 'apple\nbanana\ncherry', b: 'apple\nblueberry\ncherry\ndate', show: 'all' });
  assert.equal(r.items[1].value, '1');
  assert.equal(r.items[2].value, '2');
  assert.equal(r.items[3].value, '2');
  assert.equal(r.items[4].value, '57.1%'); // 2 x 2 / 7
  assert.deepEqual(r.table.rows[1], ['Added', '', 2, 'blueberry']);
});

test('the defaults by hand: Eggs changed, Tea removed, Rice added', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(sig(diff(splitLines(d.a), splitLines(d.b))), ' Milk 2 litres|-Eggs 12|+Eggs 24| Bread|-Tea 500 g| Sugar 1 kg|+Rice 5 kg');
  assert.equal(r.items[0].value, '4 lines differ');
  assert.equal(r.text.split('\n')[1], '− 2   │ Eggs 12');
  assert.equal(r.text.split('\n')[2], '+   2 │ Eggs 24');
});

test('ignore case and spacing; a final newline is not an extra line', () => {
  assert.equal(spec.compute({ a: 'Hello  World\n', b: 'hello world', ignoreCase: true, ignoreSpace: true, show: 'all' }).items[0].value, 'The texts are the same (with the options you chose)');
  assert.equal(spec.compute({ a: 'Hello World', b: 'hello world', show: 'all' }).items[0].value, '2 lines differ');
  assert.deepEqual(splitLines('a\r\nb\n'), ['a', 'b']);
});

test('changes-only view keeps context and marks gaps', () => {
  const a = ['1', '2', '3', '4', '5', '6', '7', '8', '9'], b = ['1', '2', '3', '4', 'X', '6', '7', '8', '9'];
  const out = render(diff(a, b), 1).split('\n');
  assert.deepEqual(out.map(l => l.slice(0, 1)), [' ', '−', '+', ' ']);
  assert.equal(render(diff(['a', 'x', 'b', 'c', 'd', 'e', 'y'], ['a', 'b', 'c', 'd', 'e']), 0).split('\n').length, 3); // x, …, y
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ a: '', b: '', show: 'all' }), /Paste some text/);
  assert.throws(() => spec.compute({ a: 'x', b: 'y', show: 'everything' }), /Choose what to show/);
  const big1 = Array.from({ length: 2100 }, (_, i) => 'a' + i).join('\n'), big2 = Array.from({ length: 2100 }, (_, i) => 'b' + i).join('\n');
  assert.throws(() => spec.compute({ a: big1, b: big2, show: 'all' }), /Too many differing lines/);
});
