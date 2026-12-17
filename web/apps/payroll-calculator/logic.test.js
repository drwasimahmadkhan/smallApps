const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, payslip } = require('./logic.js');
const base = { pf: '10', pfMatch: '100', eobiEmp: '370', eobiEr: '1,850' };
const ali = { name: 'Ali', basic: '50,000', allow: '20,000', ot: '0', otRate: '0', tax: '1,000', other: '0' };
const sara = { name: 'Sara', basic: '80,000', allow: '30,000', ot: '10', otRate: '600', tax: '3,500', other: '5,000' };

test('one payslip by hand: 70,000 gross, 5,000 PF + 370 EOBI + 1,000 tax = 6,370 off, net 63,630', () => {
  const p = payslip({ name: 'Ali', basic: 50000, allowances: 20000, otHours: 0, otRate: 0, tax: 1000, other: 0 },
    { pfPct: 10, pfMatch: 100, eobiEmployee: 370, eobiEmployer: 1850 });
  assert.equal(p.gross, 70000);
  assert.equal(p.deductions, 6370);
  assert.equal(p.net, 63630);
  assert.equal(p.employerCost, 76850); // 70,000 + 5,000 PF match + 1,850 EOBI
});

test('team totals: Sara 116,000 gross (6,000 overtime), net 99,130; team net 162,760', () => {
  const r = spec.compute({ ...base, team: [ali, sara] });
  assert.deepEqual(r.table.rows[1], ['Sara', '116,000.00', '8,000.00', '370.00', '3,500.00', '5,000.00', '99,130.00', '125,850.00']);
  assert.equal(r.items[0].value, '162,760.00');
  assert.equal(r.items[1].value, '186,000.00');
  assert.equal(r.items[2].value, '23,240.00');
  assert.equal(r.items[4].value, '26,000.00'); // (5,000 + 8,000) x 2
  assert.equal(r.items[5].value, '202,700.00');
  assert.equal(r.table.rows[2][0], 'Total');
});

test('blank rows are skipped, blank optional cells count as 0, no PF match', () => {
  const r = spec.compute({ ...base, pfMatch: '0', team: [{ name: 'Zia', basic: '40000' }, { name: '', basic: '' }] });
  assert.equal(r.items[6].value, '1');
  assert.equal(r.items[0].value, '35,630.00'); // 40,000 - 4,000 - 370
  assert.equal(r.items[5].value, '41,850.00');
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...base, team: [{ ...ali, basic: 'fifty' }] }), /valid number for Row 1 basic/);
  assert.throws(() => spec.compute({ ...base, team: [{ ...ali, other: '-10' }] }), /at least 0/);
  assert.throws(() => spec.compute({ ...base, team: [{ ...ali, other: '90,000' }] }), /more than gross pay/);
  assert.throws(() => spec.compute({ ...base, team: [] }), /at least one person/);
  assert.throws(() => spec.compute({ ...base, pf: '80', team: [ali] }), /at most 50/);
});
