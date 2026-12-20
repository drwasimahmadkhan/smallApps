const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, estimate } = require('./logic.js');
const base = { length: '10', height: '10', thick: '9', openings: '0', ratio: '1:6', waste: '5', brickPrice: '17000', cementPrice: '1450', sandPrice: '60' };
const run = o => spec.compute(Object.assign({}, base, o));

// Hand working for a 10 x 10 ft, 9 in (two-leaf) wall. One brick with joints covers 9.375 x 3.375 = 31.64 sq in of face,
// so 144 / 31.64 = 4.551 bricks per sq ft per leaf: 100 x 2 x 4.551 = 910.2 bricks, +5% = 955.7, buy 956.
// The wall is really 4.5 + 3/8 + 4.5 = 9.375 in thick = 78.125 cft; bricks alone 910.2 x 121.5 / 1728 = 64.0 cft,
// so wet mortar 14.125 cft, dry 14.125 x 1.33 x 1.05 = 19.73 cft; 1:6 gives cement 19.73 / 7 = 2.818 cft = 2.30 bags
// (1.226 cft each) and sand 19.73 x 6 / 7 = 16.9 cft.
test('default 10 x 10 ft one-brick wall, 1:6, 5% wastage: 956 bricks, 3 bags, 16.9 cft sand', () => {
  const r = run({});
  assert.equal(r.items[0].value, '956');
  assert.equal(r.items[1].value, '3 bags (2.30 exactly)');
  assert.equal(r.items[2].value, '16.9 cft');
  assert.equal(r.items[3].value, '75.00 cft (100.0 sq ft of wall)');
  assert.equal(r.items[4].value, '14.13 cft');
});

test('cost: 956/1000 x 17,000 + 3 x 1,450 + 16.91 x 60 = 16,252 + 4,350 + 1,014 = Rs 21,616', () => {
  const r = run({});
  assert.equal(r.items[5].value, 'Rs 21,616');
  assert.deepEqual(r.table.rows[0], ['Bricks', '956', '16,252']);
  assert.equal(run({ brickPrice: '0', cementPrice: '0', sandPrice: '0' }).items[5].value, '—');
});

test('openings and thickness: a 21 sq ft door is taken off; half-brick wall needs half the bricks', () => {
  const full = estimate(10, 10, 9, 0, 6, 0), door = estimate(10, 10, 9, 21, 6, 0), half = estimate(10, 10, 4.5, 0, 6, 0);
  assert.ok(Math.abs(door.bricks / full.bricks - 0.79) < 1e-9);
  assert.ok(Math.abs(half.bricks * 2 - full.bricks) < 1e-9);
  assert.ok(Math.abs(half.wet - 5.5) < 1e-9); // 37.5 cft of 4.5 in wall less 455.1 bricks x 0.0703 cft = 32 cft
  // 1:4 puts 1/5 of the dry mortar into cement instead of 1/7
  const r4 = estimate(10, 10, 9, 0, 4, 0);
  assert.ok(Math.abs(r4.cementCft / full.cementCft - 7 / 5) < 1e-9);
});

test('refuses empty, zero, negative and text sizes, openings bigger than the wall, unknown mixes', () => {
  assert.throws(() => run({ length: '' }), /valid number/);
  assert.throws(() => run({ height: '0' }), /greater than 0/);
  assert.throws(() => run({ length: 'ten' }), /valid number/);
  assert.throws(() => run({ openings: '150' }), /whole wall/);
  assert.throws(() => run({ ratio: '1:8' }), /mortar mix/);
  assert.throws(() => run({ thick: '7' }), /wall thickness/);
  assert.throws(() => run({ waste: '-5' }), /at least 0/);
});
