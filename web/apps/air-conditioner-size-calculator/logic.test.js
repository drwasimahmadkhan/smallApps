const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, load, pick } = require('./logic.js');
const base = { len: '14', wid: '12', ht: '10', climate: 'veryhot', exposure: 'normal', people: '2', kitchen: false };
const run = o => spec.compute(Object.assign({}, base, o));

test('default 14 x 12 ft room, very hot, normal sun: 168 x 60 = 10,080 BTU/h = 0.84 ton, buy 1 ton', () => {
  const r = run({});
  assert.equal(r.items[0].value, '1 ton');
  assert.equal(r.items[1].value, '0.84 ton');
  assert.equal(r.items[2].value, '10,080 BTU/h');
  assert.equal(r.items[3].value, '2.95 kW'); // 10,080 x 0.000293
});

test('top floor under the sun: 10,080 x 1.25 = 12,600 BTU/h = 1.05 ton, so 1.5 ton', () => {
  const r = run({ exposure: 'roof' });
  assert.equal(r.items[2].value, '12,600 BTU/h');
  assert.equal(r.items[0].value, '1.5 ton');
});

test('12 ft ceiling, 4 people and a kitchen: 10,080 x 1.2 + 2 x 600 + 4,000 = 17,296 BTU/h', () => {
  const r = load(14, 12, 12, 'veryhot', 'normal', 4, true);
  assert.equal(Math.round(r.total), 17296);
  assert.equal(Math.round(r.height), 2016); // 10,080 x 0.2
  assert.deepEqual(pick(r.total / 12000), { count: 1, size: 1.5 });
});

test('a hall too big for one unit is split into 2 ton units; exactly 2 tons needs no bigger unit', () => {
  assert.deepEqual(pick(5.3), { count: 3, size: 2 });
  assert.deepEqual(pick(2), { count: 1, size: 2 });
  assert.equal(run({ len: '60', wid: '30' }).items[0].value, '5 units of 2 ton (too big for one unit)'); // 1,800 x 60 = 108,000 = 9 ton
});

test('refuses blank, zero, words, tiny rooms, half people and unknown climates', () => {
  assert.throws(() => run({ len: '' }), /valid number/);
  assert.throws(() => run({ wid: '0' }), /greater than 0/);
  assert.throws(() => run({ ht: 'tall' }), /valid number/);
  assert.throws(() => run({ len: '2', wid: '3' }), /at least 20 sq ft/);
  assert.throws(() => run({ people: '2.5' }), /whole number/);
  assert.throws(() => run({ climate: 'arctic' }), /valid climate/);
});

test('heat-load table lists each part; 3 people is one extra person (600 BTU/h); 8 ft ceiling lowers the load', () => {
  const r = run({ people: '3' });
  assert.deepEqual(r.table.rows, [['Room floor', '10,080'], ['1 extra person', '600'], ['Total', '10,680']]);
  // 8 ft ceiling: 10,080 x (0.8 - 1) = -2,016, total 8,064 BTU/h = 0.67 ton
  const low = run({ ht: '8' });
  assert.equal(low.items[2].value, '8,064 BTU/h');
  assert.equal(low.items[1].value, '0.67 ton');
});
