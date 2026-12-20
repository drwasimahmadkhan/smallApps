const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, search } = require('./logic.js');
const none = { wash: 'none', bleach: 'none', tumble: 'none', natural: 'none', iron: 'none', pro: 'none', q: '' };
const run = o => spec.compute(Object.assign({}, none, o));

test('a typical shirt label read out (ISO 3758 / ASTM meanings)', () => {
  const r = run({ wash: 'w40', bleach: 'no', tumble: 'low', iron: 'i2' });
  assert.equal(r.items[0].value, 'Wash up to 40 °C, no bleach, tumble dry low, iron on medium (150 °C).');
  assert.equal(r.items.length, 5);
  assert.match(r.items[4].value, /up to 150 °C \(300 °F\)/);
});

test('a wool jumper: very mild wash, flat in the shade, low iron, dry clean P', () => {
  const r = run({ wash: 'w30vm', bleach: 'oxygen', tumble: 'no', natural: 'flat', iron: 'i1', pro: 'p' });
  assert.equal(r.items[0].value, 'Wash up to 30 °C on a very gentle cycle, only non-chlorine (colour-safe) bleach, do not tumble dry, dry flat, iron on low (110 °C), dry clean (P).');
  assert.equal(run({}).items[0].value, 'Pick the symbols you see on the label above.');
  assert.match(run({ wash: 'nowash', pro: 'no' }).note, /specialist cleaner/);
});

test('search the list: dots, numbers in words, and the 3-dot iron is 200 °C', () => {
  assert.equal(run({}).table.rows.length, 42); // 14 + 4 + 5 + 5 + 6 + 8
  const three = search('three dots');
  assert.deepEqual(three.map(r => r[1]), ['Tub with 50 or 3 dots', 'Tub with 50 or 3 dots and one bar', 'Iron with 3 dots']);
  assert.match(three[2][2], /200 °C \(390 °F\)/);
  assert.deepEqual(search('shade').map(r => r[0]), ['Natural drying (square with lines)']);
  assert.equal(search('iron cross').length, 2); // crossed steam lines, and crossed iron
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ wash: 'w45' }), /Choose a valid washing \(tub\) symbol/);
  assert.throws(() => run({ iron: 'toString' }), /Choose a valid ironing \(iron\) symbol/);
  assert.throws(() => run({ q: 'zebra' }), /No symbol matches "zebra"/);
  assert.throws(() => run({ q: 'x'.repeat(61) }), /under 60 characters/);
});
