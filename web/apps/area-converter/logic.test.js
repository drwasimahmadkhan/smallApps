const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, kanalMarla } = require('./logic.js');
const run = (value, from, to, marla) => spec.compute({ value, from, to, marla: marla || '225' });

test('defaults: 1 kanal (225 sq ft marla) = 4,500 sq ft = 500 sq yd = 418.06368 m²', () => {
  const r = run('1', 'kanal', 'sqft');
  assert.deepEqual(r.items[0], { label: 'Square feet', value: '4,500' });
  assert.deepEqual(r.table.rows.find(x => x[0] === 'Square yards (gaz)'), ['Square yards (gaz)', '500']);
  assert.deepEqual(r.table.rows.find(x => x[0] === 'Square metres'), ['Square metres', '418.06368']);
});
test('marla size matters: 1 marla = 272.25 sq ft on the old standard', () => {
  assert.equal(run('1', 'marla', 'sqft', '272.25').items[0].value, '272.25');
  assert.equal(run('1', 'marla', 'sqft', '250').items[0].value, '250');
  assert.match(run('1', 'marla', 'sqft', '272.25').note, /272\.25 sq ft/);
});
test('1 acre = 43,560 sq ft = 193.6 marla = 9 kanal 13.6 marla; 1 ha = 2.4710538 acres', () => {
  const r = run('1', 'acre', 'marla');
  assert.equal(r.items[0].value, '193.6');
  assert.equal(r.items[1].value, '9 kanal 13.6 marla');
  assert.equal(run('1', 'ha', 'acre').items[0].value, '2.4710538');
  assert.equal(kanalMarla(47.5), '2 kanal 7.5 marla');
});
test('rejects negative, text, unknown marla size and unknown units', () => {
  assert.throws(() => run('-5', 'marla', 'sqft'), /at least 0/);
  assert.throws(() => run('two', 'marla', 'sqft'), /plain number/);
  assert.throws(() => run('1', 'marla', 'sqft', '300'), /size of one marla/);
  assert.throws(() => run('1', 'bigha', 'sqft'), /convert from/);
  assert.throws(() => run('1e306', 'sqkm', 'sqft'), /too large/);
});

test('re-audit: 0x and comma-decimal values are refused; 5 marla (225) = 1,125 sq ft = 125 gaz = 104.51592 m²', () => {
  assert.throws(() => run('0x10', 'marla', 'sqft'), /plain number/);
  assert.throws(() => run('2,5', 'kanal', 'sqft'), /plain number/);
  const r = run('5', 'marla', 'sqft');
  assert.equal(r.items[0].value, '1,125');
  assert.equal(r.table.rows.find(x => x[0] === 'Square yards (gaz)')[1], '125');
  assert.equal(r.table.rows.find(x => x[0] === 'Square metres')[1], '104.51592'); // 1125 x 0.09290304 = 104.51592
  assert.equal(run('10,890', 'sqft', 'kanal', '272.25').items[0].value, '2'); // 20 x 272.25 = 5,445 sq ft per kanal
});
