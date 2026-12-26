const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseSlabs, annualTax } = require('./logic.js');

const SLABS = [{ upTo: '600,000', rate: '0' }, { upTo: '1,200,000', rate: '5' }, { upTo: '2,200,000', rate: '15' }, { upTo: '3,200,000', rate: '25' }, { upTo: '4,100,000', rate: '30' }, { upTo: '', rate: '35' }];
const defaults = () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = JSON.parse(JSON.stringify(i.value)); }); return d;
};

test('slab tax matches the published fixed-plus-rate formulas', () => {
  const s = parseSlabs(SLABS);
  assert.equal(annualTax(600000, s), 0);
  assert.equal(annualTax(1200000, s), 30000);           // 5% of 600,000
  assert.equal(annualTax(1800000, s), 120000);          // 30,000 + 15% of 600,000
  assert.equal(annualTax(5000000, s), 1015000);         // 700,000 + 35% of 900,000
});

test('defaults by hand (tax year 2027): tax 6,000 a month, net 143,630', () => {
  // 1,800,000 a year: 6,000 + 11% of 600,000 = 72,000 a year; 160,000 - 6,000 - 10,000 - 370
  const r = spec.compute(defaults());
  assert.equal(r.items[0].value, 'Rs 143,630');
  assert.equal(r.items[2].value, 'Rs 6,000 (Rs 72,000 a year)');
  const s = parseSlabs(defaults().slabs);
  assert.equal(Math.round(annualTax(7000000, s)), 1424000); // the fixed amount of the top slab
});

test('older slabs by hand: gross 160,000, tax 10,000, PF 10,000, EOBI 370, net 139,630', () => {
  // taxable = 100,000 + 45,000 + 5,000 = 150,000 a month = 1,800,000 a year -> tax 120,000 a year
  const r = spec.compute({ ...defaults(), slabs: SLABS });
  assert.equal(r.items[0].value, 'Rs 139,630');
  assert.equal(r.items[1].value, 'Rs 160,000');
  assert.equal(r.items[2].value, 'Rs 10,000 (Rs 120,000 a year)');
  assert.equal(r.items[3].value, 'Rs 10,370');
  assert.equal(r.items[4].value, 'Rs 1,800,000');
  assert.equal(r.items[5].value, '6.3%'); // 10,000 / 160,000 = 6.25%
  assert.deepEqual(r.table.rows[r.table.rows.length - 1], ['Net pay', 'Take-home', '139,630', '1,675,560']);
});

test('% of gross deduction and tax switched off', () => {
  const r = spec.compute({ basic: '50,000', allowances: [{ name: 'Fuel', amount: '10,000', taxable: 'yes' }],
    deductions: [{ name: 'Union', kind: 'gross', value: '2' }], tax: false, slabs: [] });
  // gross 60,000; 2% = 1,200; net 58,800
  assert.equal(r.items[0].value, 'Rs 58,800');
  assert.match(r.items[2].value, /not deducted/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ ...defaults(), basic: 'fifty' }), /valid number/);
  assert.throws(() => spec.compute({ ...defaults(), allowances: [{ name: 'Car', amount: 'abc', taxable: 'yes' }] }), /Car amount/);
  assert.throws(() => spec.compute({ ...defaults(), deductions: [{ name: 'Loan', kind: 'basic', value: '150' }] }), /at most 100/);
  assert.throws(() => spec.compute({ ...defaults(), deductions: [{ name: 'Loan', kind: 'fixed', value: '500,000' }] }), /larger than the gross/);
  assert.throws(() => parseSlabs([{ upTo: '100', rate: '0' }, { upTo: '50', rate: '5' }, { upTo: '', rate: '10' }]), /higher than the slab before/);
  assert.throws(() => parseSlabs([{ upTo: '100', rate: '0' }, { upTo: '200', rate: '5' }]), /blank on the last/);
  assert.throws(() => spec.compute({ ...defaults(), basic: '0', allowances: [] }), /greater than 0/);
});
