const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../shared/lib.js');
const d = s => L.parseDate(s);
test('ymdDiff never returns negative parts', () => {
  assert.deepEqual(L.ymdDiff(d('2026-01-31'), d('2026-03-01')), { years: 0, months: 1, days: 1 });
  assert.deepEqual(L.ymdDiff(d('2026-03-31'), d('2026-04-30')), { years: 0, months: 1, days: 0 });
  assert.deepEqual(L.ymdDiff(d('2020-05-10'), d('2026-05-09')), { years: 5, months: 11, days: 29 });
  for (let i = 0; i < 400; i++) {
    const a = L.addDays(d('2023-12-01'), i * 3), b = L.addDays(a, i * 7 % 500);
    const r = L.ymdDiff(a, b);
    assert.ok(r.years >= 0 && r.months >= 0 && r.months < 12 && r.days >= 0 && r.days < 31, JSON.stringify(r));
    assert.equal(L.formatDate(L.addDays(L.addMonths(a, r.years * 12 + r.months), r.days)), L.formatDate(b));
  }
});
test('addMonths clamps month end', () => { assert.equal(L.formatDate(L.addMonths(d('2024-01-31'), 1)), '2024-02-29'); });
test('parseDate rejects impossible dates', () => { assert.throws(() => L.parseDate('2026-02-30'), /not a real/); assert.throws(() => L.parseDate('15/12/2026'), /valid date/); });
test('num parses commas and enforces limits', () => {
  assert.equal(L.num('1,234.5', 'x'), 1234.5);
  assert.throws(() => L.num('abc', 'Amount'), /Amount/);
  assert.throws(() => L.num('-1', 'Amount', { min: 0 }), /at least 0/);
  assert.throws(() => L.num('1.5', 'Count', { integer: true }), /Count/);
});
test('csv round trip', () => {
  const rows = [['a', 'b,c', 'd"e'], ['1', '', 'line\nbreak']];
  assert.deepEqual(L.parseCSV(L.toCSV(rows[0], [rows[1]])), rows);
});
test('pmt', () => { assert.ok(Math.abs(L.pmt(0.01, 12, 1000) - 88.8487886) < 1e-6); assert.equal(L.pmt(0, 10, 1000), 100); });
test('unit converter', () => {
  const u = [{ id: 'a', label: 'A', factor: 1 }, { id: 'b', label: 'B', factor: 10 }];
  assert.equal(L.convertUnits(u, 50, 'a')[1].value, 5);
  assert.throws(() => L.convertUnits(u, 1, 'zz'), /Choose/);
});

test('csv cells starting with formula characters are neutralised', () => {
  const csv = L.toCSV(['a', 'b', 'c', 'd', 'e'], [['=1+1', '+SUM(A1)', '-2', '@cmd', '=a,b']]);
  assert.equal(csv, "a,b,c,d,e\n'=1+1,'+SUM(A1),'-2,'@cmd,\"'=a,b\"");
  assert.equal(L.toCSV(['plain'], [['hello']]), 'plain\nhello');
});
