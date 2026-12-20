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

// ---- Number parsing: plain decimals only, commas only as grouping ----
test('toNumber reads plain decimals, exponents and proper grouping', () => {
  assert.equal(L.toNumber('42'), 42);
  assert.equal(L.toNumber(' -3.5 '), -3.5);
  assert.equal(L.toNumber('+.5'), 0.5);
  assert.equal(L.toNumber('7.'), 7);
  assert.equal(L.toNumber('3.6e2'), 360);       // converters rely on exponents
  assert.equal(L.toNumber('1,234,567'), 1234567); // thousands
  assert.equal(L.toNumber('1,23,45,678'), 12345678); // lakh
  assert.equal(L.toNumber('12,34,567.25'), 1234567.25);
  assert.equal(L.toNumber('-1,234.5'), -1234.5);
  assert.equal(L.toNumber(12), 12);
  assert.ok(Number.isNaN(L.toNumber('')));
  assert.ok(Number.isNaN(L.toNumber(null)));
});
test('toNumber refuses hex, binary, octal, Infinity and stray commas', () => {
  for (const s of ['0x10', '0b11', '0o17', 'Infinity', '-Infinity', 'NaN', '1e400', '1,5', '120,50', ',5', '1,2345', '123,45,678', '1,,234', '1 000', '12abc', '--1', '.', 'e5', '1,234,5']) {
    assert.ok(Number.isNaN(L.toNumber(s)), s);
  }
});
test('num explains bad commas and names the field', () => {
  assert.throws(() => L.num('1,5', 'Price'), /Commas in Price may only group thousands/);
  assert.throws(() => L.num('120,50', 'Amount'), /Amount.*1\.5/);
  assert.throws(() => L.num('0x10', 'Weight'), /Enter a valid number for Weight\./);
  assert.throws(() => L.num('Infinity', 'Weight'), /valid number for Weight/);
  assert.equal(L.num('1,23,456', 'Salary'), 123456);
  assert.throws(() => L.num('0', 'a', { positive: true }), /^InputError: a must be greater than 0\.$/); // one-letter name kept
  assert.throws(() => L.num('15', 'pH', { max: 14 }), /pH must be at most 14\./);
  assert.throws(() => L.num('-2', 'monthly rent', { min: 0 }), /Monthly rent must be at least 0\./);
});
test('optionalNum: blank is not given, unreadable text is refused', () => {
  assert.equal(L.optionalNum('', 7), 7);
  assert.equal(L.optionalNum('   ', 7), 7);
  assert.equal(L.optionalNum(undefined, 7), 7);
  assert.equal(L.optionalNum(null, 0), 0);
  assert.equal(L.optionalNum('2,500', 0), 2500);
  assert.throws(() => L.optionalNum('abc', 0, 'Bonus'), /Enter a valid number for Bonus\./);
  assert.throws(() => L.optionalNum('1,5', 0, 'Bonus'), /Commas in Bonus/);
  assert.throws(() => L.optionalNum('abc', 0), /valid number/);
  assert.throws(() => L.optionalNum('-1', 0, 'Bonus', { min: 0 }), /Bonus must be at least 0/);
});

// ---- Formatting ----
test('pct shows a dash without a % sign when there is no number', () => {
  assert.equal(L.pct(NaN), '—');
  assert.equal(L.pct(Infinity), '—');
  assert.equal(L.pct(12.345), '12.35%');
  assert.equal(L.pct(-0.001), '0.00%');
});
test('fmt never shows -0', () => {
  assert.equal(L.fmt(-0.001, 2), '0.00');
  assert.equal(L.fmt(-0, 0), '0');
  assert.equal(L.fmt(-0.004, 2), '0.00');
  assert.equal(L.fmt(-0.006, 2), '-0.01');
  assert.equal(L.fmt(1234.5, 2), '1,234.50');
  assert.equal(L.fmt(0.004, 2), '0.00');               // fixed places by default (money)
  assert.equal(L.fmt(-0.004, 2, true), '-0.004');      // opt in to keep tiny values
  assert.equal(L.fmt(0.0012345, 2, true), '0.00123');
  assert.equal(L.fmt(0, 2, true), '0.00');
});
test('fmtSmart keeps tiny non-zero values and never shows -0', () => {
  assert.equal(L.fmtSmart(0), '0');
  assert.equal(L.fmtSmart(-0), '0');
  assert.equal(L.fmtSmart(1234.5678, 2), '1,234.57');
  assert.equal(L.fmtSmart(1.5, 6), '1.5');
  assert.equal(L.fmtSmart(0.0000001), '0.0000001');       // was "0"
  assert.equal(L.fmtSmart(-0.0000001), '-0.0000001');     // was "-0"
  assert.equal(L.fmtSmart(0.0012345, 2), '0.00123');      // 3 significant figures
  assert.equal(L.fmtSmart(0.004, 2), '0.004');
  assert.equal(L.fmtSmart(1.2345e-11), '1.23 × 10⁻¹¹');
  assert.equal(L.fmtSmart(0.1 + 0.2 - 0.3), '0');           // floating-point noise, not a real value
  assert.equal(L.fmtSmart(-1e-15), '0');
  assert.equal(L.fmtSmart(-2e-12), '-2 × 10⁻¹²');
  assert.equal(L.fmtSmart(NaN), '—');
});

// ---- Dates ----
test('parseDate reads years 0001 to 0099 as written', () => {
  assert.equal(L.formatDate(L.parseDate('0099-12-31')), '0099-12-31');
  assert.equal(L.formatDate(L.parseDate('0004-02-29')), '0004-02-29'); // year 4 is a leap year
  assert.equal(L.longDate(L.parseDate('0001-01-01')), 'Monday, 1 January 1');
  assert.throws(() => L.parseDate('0100-02-29', 'Start'), /Start is not a real calendar date/); // 100 is not leap
  assert.throws(() => L.parseDate('0000-01-01', 'Start'), /Start must be between the years 1 and 9999/);
  assert.equal(L.formatDate(L.addMonths(L.parseDate('0050-01-31'), 1)), '0050-02-28');
  assert.equal(L.daysInMonth(4, 1), 29);
  assert.equal(L.daysBetween(L.parseDate('0099-12-31'), L.parseDate('0100-01-01')), 1);
});
test('parseDate optional year range and sentence-case labels', () => {
  assert.throws(() => L.parseDate('1850-01-01', 'Start', { minYear: 1900, maxYear: 2200 }), /Start must be between the years 1900 and 2200\./);
  assert.equal(L.formatDate(L.parseDate('1900-01-01', 'Start', { minYear: 1900, maxYear: 2200 })), '1900-01-01');
  assert.throws(() => L.parseDate('2026-02-30', 'due date'), /Due date is not a real calendar date/);
});

// ---- Own-property lookups ----
test('hasOwn / own / choice ignore inherited keys', () => {
  const T = { a: 1, zero: 0 };
  assert.equal(L.hasOwn(T, 'a'), true);
  assert.equal(L.hasOwn(T, 'constructor'), false);
  assert.equal(L.hasOwn(T, 'toString'), false);
  assert.equal(L.hasOwn(null, 'a'), false);
  assert.equal(L.own(T, 'zero', 9), 0);
  assert.equal(L.own(T, 'constructor'), undefined);
  assert.equal(L.own(T, '__proto__', 'x'), 'x');
  assert.equal(L.choice(T, 'a', 'unit'), 1);
  assert.throws(() => L.choice(T, 'toString', 'unit'), /Choose a valid unit\./);
});

// ---- Lakh grouping, UTC dates, safe CSV ----
test('fmtLakh groups in lakhs and crores; fmt is unchanged', () => {
  assert.equal(L.fmtLakh(125000), '1,25,000.00');
  assert.equal(L.fmtLakh(12345678.9, 1), '1,23,45,678.9');
  assert.equal(L.fmtLakh(-125000, 0), '-1,25,000');
  assert.equal(L.fmtLakh(999.5, 2), '999.50');
  assert.equal(L.fmtLakh(1000, 0), '1,000');
  assert.equal(L.fmtLakh(100000, 0), '1,00,000');
  assert.equal(L.fmtLakh(99999.996, 2), '1,00,000.00');   // rounds up into the next group
  assert.equal(L.fmtLakh(1234567890123.456, 2), '12,34,56,78,90,123.46');
  assert.equal(L.fmtLakh(-0.001, 2), '0.00');              // never -0
  assert.equal(L.fmtLakh(0.004, 2, true), '0.004');        // keepTiny as in fmt
  assert.equal(L.fmtLakh(NaN), '—');
  assert.equal(L.fmt(125000), '125,000.00');               // existing calls print the same
});
test('utcDate keeps years 0 to 99 and rolls over like Date.UTC', () => {
  assert.equal(L.formatDate(L.utcDate(5, 0, 1)), '0005-01-01');      // Date.UTC would give 1905
  assert.equal(L.utcDate(99, 11, 31).getUTCFullYear(), 99);
  assert.equal(L.utcDate(0, 0, 1).getUTCFullYear(), 0);
  assert.equal(L.formatDate(L.utcDate(2024, 12, 1)), '2025-01-01');  // month 12 -> next January
  assert.equal(L.formatDate(L.utcDate(2024, 1, 30)), '2024-03-01');  // Feb 30 -> 1 March (leap year)
  assert.equal(L.formatDate(L.utcDate(2026, 2, 0)), '2026-02-28');   // day 0 -> last day of the month before
  assert.equal(L.utcDate(2026, 11, 17).getTime(), Date.UTC(2026, 11, 17));
  assert.equal(L.utcDate(2026, 11, 17).getUTCHours(), 0);
});
test('csvSafeCell defuses formulas but keeps plain numbers', () => {
  assert.equal(L.csvSafeCell('=SUM(A1:A9)'), "'=SUM(A1:A9)");
  assert.equal(L.csvSafeCell('+cmd'), "'+cmd");
  assert.equal(L.csvSafeCell('@x'), "'@x");
  assert.equal(L.csvSafeCell('- note'), "'- note");
  assert.equal(L.csvSafeCell('-'), "'-");
  assert.equal(L.csvSafeCell('\t=1'), "'\t=1");
  assert.equal(L.csvSafeCell('-0x10'), "'-0x10");
  for (const n of ['-5', '+3.5', '-1,234.50', '-1,23,456', '-1e3', '-.5']) assert.equal(L.csvSafeCell(n), n);
  assert.equal(L.csvSafeCell(-5), '-5');
  assert.equal(L.csvSafeCell('a=b'), 'a=b');
  assert.equal(L.csvSafeCell(null), '');
});
test('toCSV is unchanged by default; safe and csvFile add the guard and the BOM', () => {
  const cols = ['Name', 'Value'], rows = [['=1+2', '-5'], ['Café', '@a,b']];
  assert.equal(L.toCSV(cols, rows), 'Name,Value\n=1+2,-5\nCafé,"@a,b"');
  assert.equal(L.toCSV(cols, rows, { safe: true }), 'Name,Value\n\'=1+2,-5\nCafé,"\'@a,b"');
  assert.equal(L.CSV_BOM, '\uFEFF');
  assert.equal(L.csvFile(cols, rows), '\uFEFFName,Value\n\'=1+2,-5\nCafé,"\'@a,b"');
  assert.deepEqual(L.parseCSV(L.csvFile(cols, rows)), [cols, ["'=1+2", '-5'], ['Café', "'@a,b"]]); // parseCSV drops the BOM
});

test('randInt is unbiased, stays in range and reaches ranges wider than 2^32', () => {
  // A rand() that walks every 32-bit step: with 3 values, each must come up equally often.
  let i = 0;
  const steps = 3 * 1000;
  const walk = () => ((i++ * 1431655765) % 4294967296) / 4294967296;
  const counts = [0, 0, 0];
  for (let k = 0; k < steps; k++) counts[L.randInt(walk, 0, 2)]++;
  assert.ok(Math.max(...counts) - Math.min(...counts) <= steps * 0.05);
  const r = L.rng(7);
  for (let k = 0; k < 2000; k++) { const x = L.randInt(r, -5, 5); assert.ok(x >= -5 && x <= 5 && Number.isInteger(x)); }
  let big = false;
  for (let k = 0; k < 50; k++) if (L.randInt(r, 0, 1e15) > 4294967296) big = true;
  assert.ok(big);
  assert.equal(L.randInt(r, 4, 4), 4);
  assert.throws(() => L.randInt(r, 0, 2 ** 60), RangeError);
});

test('shuffle keeps every item and does not change the input', () => {
  const a = [1, 2, 3, 4, 5, 6, 7, 8];
  const s = L.shuffle(a, L.rng(3));
  assert.deepEqual([...s].sort((x, y) => x - y), a);
  assert.deepEqual(a, [1, 2, 3, 4, 5, 6, 7, 8]);
});
