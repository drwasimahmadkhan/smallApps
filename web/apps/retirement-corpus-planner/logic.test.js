const test = require('node:test');
const assert = require('node:assert/strict');
const { plan, spec } = require('./logic.js');

const base = { age: '30', retireAge: '60', lifeAge: '80', expense: '100,000', inflation: '0', preReturn: '0', postReturn: '0', savings: '0' };

test('no growth, no inflation: 100,000 x 12 x 20 years = 24,000,000; saved over 360 months = 66,666.67', () => {
  const r = spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 24,000,000');
  assert.equal(r.items[1].value, 'Rs 66,667');
  const p = plan({ age: 30, retireAge: 60, lifeAge: 80, expense: 100000, inflation: 0, preReturn: 0, postReturn: 0, savings: 0 });
  assert.ok(Math.abs(p.monthlySaving - 66666.67) < 0.01);
  // balance peaks at 60 and runs to zero at 80
  assert.equal(p.rows.find(x => x.age === 60).balance.toFixed(0), '24000000');
  assert.equal(p.rows[p.rows.length - 1].balance, 0);
  assert.equal(p.rows.length, 50);
});

test('returns equal to inflation (real return 0): corpus = inflated expense x months', () => {
  // 50,000 x 1.1^10 = 129,687.12 per month at retirement; x 240 months = 31,124,909.52
  const p = plan({ age: 30, retireAge: 40, lifeAge: 60, expense: 50000, inflation: 10, preReturn: 10, postReturn: 10, savings: 0 });
  assert.ok(Math.abs(p.expenseAtRetire - 129687.12) < 0.01);
  assert.ok(Math.abs(p.corpus - 31124909.52) < 0.05);
  // monthly rate j = 1.1^(1/12) - 1 = 0.00797414; FV factor (1.1^10 - 1) / j = 199.86386; 31,124,909.52 / 199.86386 = 155,730.55
  assert.ok(Math.abs(p.monthlySaving - 155730.55) < 1);
  assert.ok(Math.abs(p.rows[p.rows.length - 1].balance) < 1);
});

test('existing savings: 200,000 at 10% for 1 year grows to 220,000, and savings that already cover the corpus need no saving', () => {
  const p = plan({ age: 40, retireAge: 41, lifeAge: 42, expense: 10000, inflation: 0, preReturn: 10, postReturn: 0, savings: 200000 });
  assert.ok(Math.abs(p.savingsFV - 220000) < 1e-6);
  assert.equal(p.corpus, 120000);
  assert.equal(p.monthlySaving, 0);
  const r = spec.compute({ ...base, age: '50', retireAge: '51', lifeAge: '52', expense: '10000', savings: '1,000,000' });
  assert.match(r.items[1].value, /^Rs 0/);
  assert.equal(r.items[4].label, 'Surplus over what you need');
  assert.equal(r.items[4].value, 'Rs 880,000');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ ...base, expense: 'lots' }), /valid number/);
  assert.throws(() => spec.compute({ ...base, retireAge: '25' }), /after your age now/);
  assert.throws(() => spec.compute({ ...base, lifeAge: '60' }), /after the retirement age/);
  assert.throws(() => spec.compute({ ...base, inflation: '-3' }), /at least 0/);
  assert.throws(() => spec.compute({ ...base, age: '30.5' }), /whole number/);
  assert.throws(() => spec.compute({ ...base, savings: 'abc' }), /valid number/);
});

test('blank savings counts as zero and huge figures stay finite', () => {
  const r = spec.compute({ ...base, savings: '' });
  assert.equal(r.items[3].value, 'Rs 0');
  const big = spec.compute({ age: '0', retireAge: '110', lifeAge: '120', expense: '1e10', inflation: '50', preReturn: '0', postReturn: '0', savings: '0' });
  assert.ok(big.items.every(i => !/NaN|Infinity/.test(i.value)));
});

test('step-up: 2 years at 0% growth, saving rises 100% a year: S x 12 + 2S x 12 = 36S = 360,000 so S = 10,000', () => {
  const p = plan({ age: 58, retireAge: 60, lifeAge: 61, expense: 30000, inflation: 0, preReturn: 0, postReturn: 0, savings: 0, stepUp: 100 });
  assert.equal(p.corpus, 360000);
  assert.ok(Math.abs(p.monthlySaving - 10000) < 1e-6);
  assert.ok(Math.abs(p.totalSaved - 360000) < 1e-6);
  assert.throws(() => spec.compute({ ...base, stepUp: 'x' }), /valid number/);
});
