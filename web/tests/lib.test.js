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

// ---- Images: pure RGBA helpers, checked against pixels worked out by hand ----
const px = (img) => Array.from(img.data);
const grey = vals => ({ width: vals.length, height: 1, data: new Uint8ClampedArray(vals.flatMap(v => [v, v, v, 255])) });

test('imageNew, imagePixel and setPixel', () => {
  const im = L.imageNew(2, 2, [10, 20, 30, 255]);
  assert.deepEqual(px(im), [10, 20, 30, 255, 10, 20, 30, 255, 10, 20, 30, 255, 10, 20, 30, 255]);
  L.setPixel(im, 1, 1, [1, 2, 3]);
  assert.deepEqual(L.imagePixel(im, 1, 1), [1, 2, 3, 255]); // alpha defaults to opaque
  assert.deepEqual(L.imagePixel(im, 0, 1), [10, 20, 30, 255]);
  assert.deepEqual(px(L.imageNew(1, 1)), [0, 0, 0, 0]); // transparent by default
  assert.throws(() => L.imagePixel(im, 2, 0), /outside the 2 × 2 image/);
  assert.throws(() => L.imageNew(0, 5), /at least 1 × 1/);
  assert.throws(() => L.imageNew(10000, 5000), /50\.0 megapixels\)\. The limit is 40 megapixels/);
});

test('imageCrop copies the right rectangle and refuses one outside the image', () => {
  // 3 × 2 image whose red channel is 10 × x + y: (0,0)=0 (1,0)=10 (2,0)=20 / (0,1)=1 (1,1)=11 (2,1)=21
  const im = L.imageNew(3, 2, [0, 0, 0, 255]);
  for (let y = 0; y < 2; y++) for (let x = 0; x < 3; x++) L.setPixel(im, x, y, [10 * x + y, 0, 0, 255]);
  const c = L.imageCrop(im, 1, 0, 2, 2);
  assert.equal(c.width, 2); assert.equal(c.height, 2);
  assert.deepEqual([0, 1, 2, 3].map(i => c.data[i * 4]), [10, 20, 11, 21]);
  assert.throws(() => L.imageCrop(im, 2, 0, 2, 1), /goes outside the 3 × 2 image/);
  assert.throws(() => L.imageCrop(im, 0.5, 0, 1, 1), /goes outside/);
});

test('imageResize: area average when shrinking', () => {
  // 4 → 2: (0 + 100) / 2 = 50, (200 + 255) / 2 = 227.5 → 228
  assert.deepEqual(px(L.imageResize(grey([0, 100, 200, 255]), 2, 1)), [50, 50, 50, 255, 228, 228, 228, 255]);
  // 3 → 2: each output covers 1.5 pixels: (0 + 0.5 × 90) / 1.5 = 30, (0.5 × 90 + 180) / 1.5 = 150
  assert.deepEqual(px(L.imageResize(grey([0, 90, 180]), 2, 1)).filter((_, i) => i % 4 === 0), [30, 150]);
  // 2 × 2 → 1 × 1 is the mean of all four: (0 + 40 + 80 + 120) / 4 = 60
  const sq = { width: 2, height: 2, data: new Uint8ClampedArray([0, 0, 0, 255, 40, 40, 40, 255, 80, 80, 80, 255, 120, 120, 120, 255]) };
  assert.deepEqual(px(L.imageResize(sq, 1, 1)), [60, 60, 60, 255]);
});

test('imageResize: bilinear when enlarging, unchanged at the same size', () => {
  // 2 → 4: centres map to -0.25, 0.25, 0.75, 1.25 → clamped 0, 0.25, 0.75, 1 → 0, 63.75, 191.25, 255
  assert.deepEqual(px(L.imageResize(grey([0, 255]), 4, 1)).filter((_, i) => i % 4 === 0), [0, 64, 191, 255]);
  // 1 × 2 → 1 × 4 the same down a column
  const col = { width: 1, height: 2, data: new Uint8ClampedArray([0, 0, 0, 255, 255, 255, 255, 255]) };
  assert.deepEqual(px(L.imageResize(col, 1, 4)).filter((_, i) => i % 4 === 0), [0, 64, 191, 255]);
  const same = grey([7, 99, 250]);
  assert.deepEqual(px(L.imageResize(same, 3, 1)), px(same));
});

test('imageResize weights colour by alpha, so a transparent neighbour does not tint', () => {
  // Opaque red beside transparent blue: the mix is red at half opacity, not purple.
  const im = { width: 2, height: 1, data: new Uint8ClampedArray([255, 0, 0, 255, 0, 0, 255, 0]) };
  assert.deepEqual(px(L.imageResize(im, 1, 1)), [255, 0, 0, 128]);
  // All transparent stays all zero (no division by zero).
  assert.deepEqual(px(L.imageResize({ width: 2, height: 1, data: new Uint8ClampedArray(8) }, 1, 1)), [0, 0, 0, 0]);
});

test('blending, rectangles, colours, fitting and file names', () => {
  const im = L.imageNew(2, 1, [0, 0, 0, 255]);
  L.imageFillRect(im, 1, 0, 5, 5, [255, 255, 255, 128]); // clipped to the image; 255 × 128/255 ≈ 128
  assert.deepEqual(px(im), [0, 0, 0, 255, 128, 128, 128, 255]);
  const top = L.imageNew(1, 1, [200, 100, 0, 255]);
  L.imageDraw(im, top, 0, 0);
  assert.deepEqual(L.imagePixel(im, 0, 0), [200, 100, 0, 255]);
  assert.deepEqual(L.parseHexColor('#1e90ff'), [30, 144, 255]);
  assert.deepEqual(L.parseHexColor('f00'), [255, 0, 0]);
  assert.throws(() => L.parseHexColor('blue', 'the text colour'), /Enter the text colour as a hex code/);
  assert.equal(L.toHex([30, 144, 255]), '#1e90ff');
  assert.deepEqual(L.fitRatio(1920, 1080, 1, 1), { width: 1080, height: 1080 });
  assert.deepEqual(L.fitRatio(1000, 1000, 16, 9), { width: 1000, height: 563 }); // 1000 × 9 / 16 = 562.5
  assert.equal(L.fileSize(812), '812 bytes');
  assert.equal(L.fileSize(14540), '14.2 KB');
  assert.equal(L.imageFilename('My photo (1).HEIC', 'image/webp'), 'My-photo-1.webp');
  assert.equal(L.imageFilename('', 'image/jpeg'), 'image.jpg');
});

test('imageInput accepts a decoded image, ignores "none chosen" and refuses broken data', () => {
  assert.equal(L.imageInput(''), null);
  const ok = { width: 1, height: 1, data: new Uint8ClampedArray(4), name: 'a.png' };
  assert.equal(L.imageInput(ok), ok);
  assert.throws(() => L.imageInput('C:\\fakepath\\a.png', 'the photo'), /Could not read the photo/);
  assert.throws(() => L.imageInput({ width: 2, height: 2, data: new Uint8ClampedArray(4) }), /incomplete/);
});

test('icoFromPngs writes the ICO header and directory by the format', () => {
  const a = new Uint8Array([1, 2, 3]), b = new Uint8Array([9, 9]);
  const ico = L.icoFromPngs([{ width: 16, height: 16, bytes: a }, { width: 256, height: 256, bytes: b }]);
  assert.equal(ico.length, 6 + 32 + 5);
  assert.deepEqual(Array.from(ico.subarray(0, 6)), [0, 0, 1, 0, 2, 0]);              // reserved, type 1 = icon, 2 images
  assert.deepEqual(Array.from(ico.subarray(6, 22)), [16, 16, 0, 0, 1, 0, 32, 0, 3, 0, 0, 0, 38, 0, 0, 0]); // first PNG at byte 38
  assert.deepEqual(Array.from(ico.subarray(22, 26)), [0, 0, 0, 0]);                  // 256 is written as 0
  assert.deepEqual(Array.from(ico.subarray(30, 38)), [2, 0, 0, 0, 41, 0, 0, 0]);       // 2 bytes at 38 + 3 = 41
  assert.deepEqual(Array.from(ico.subarray(38)), [1, 2, 3, 9, 9]);
  assert.throws(() => L.icoFromPngs([{ width: 512, height: 512, bytes: a }]), /1 to 256 pixels/);
});

test('coverCrop, imageFlatten and imageSeeThrough', () => {
  // 4000 × 3000 to a centred square: 3000 × 3000 starting 500 px in
  assert.deepEqual(L.coverCrop(4000, 3000, 1, 1), { x: 500, y: 0, width: 3000, height: 3000 });
  // 3000 × 4000 portrait to 16:9: 3000 × 1687.5 → 1688 high, centred: (4000 − 1688) / 2 = 1156
  assert.deepEqual(L.coverCrop(3000, 4000, 16, 9), { x: 0, y: 1156, width: 3000, height: 1688 });
  // top-left focus and 2× zoom: 1500 × 1500 at 0, 0
  assert.deepEqual(L.coverCrop(4000, 3000, 1, 1, 0, 0, 2), { x: 0, y: 0, width: 1500, height: 1500 });
  // Half-transparent black over white: 0 × 0.5 + 255 × 0.5 = 127.5 → 128 (alpha 128 is 0.502, so 127)
  const im = { width: 2, height: 1, data: new Uint8ClampedArray([0, 0, 0, 128, 10, 20, 30, 255]) };
  assert.deepEqual(Array.from(L.imageFlatten(im, [255, 255, 255]).data), [127, 127, 127, 255, 10, 20, 30, 255]);
  assert.equal(L.imageSeeThrough(im), 1);
});

test('imageResize shrinking one axis and enlarging the other, in either pass order', () => {
  // 2 × 1 → 1 × 2 (across first): the row [0, 100] averages to 50, then that one row fills both
  assert.deepEqual(px(L.imageResize(grey([0, 100]), 1, 2)).filter((_, i) => i % 4 === 0), [50, 50]);
  // 1 × 2 → 2 × 1 (down first): the column [0, 100] averages to 50, then fills both columns
  const col = { width: 1, height: 2, data: new Uint8ClampedArray([0, 0, 0, 255, 100, 100, 100, 255]) };
  assert.deepEqual(px(L.imageResize(col, 2, 1)).filter((_, i) => i % 4 === 0), [50, 50]);
  assert.throws(() => L.imageResize(grey([1]), 0, 1), /The new size must be at least 1 × 1/);
});

// ---- Drawings: strokes rasterised with round caps, checked against coverage worked out by hand ----
const alphaGrid = im => { const out = []; for (let y = 0; y < im.height; y++) { const r = []; for (let x = 0; x < im.width; x++) r.push(im.data[(y * im.width + x) * 4 + 3]); out.push(r); } return out; };

test('rasterStrokes: a dot is a round disc with a one-pixel soft edge', () => {
  // Pen 2 (radius 1) at 2.5, 2.5, the centre of pixel (2, 2). Coverage = 1 + 0.5 - distance from the pixel centre:
  // centre 0 -> 1 (255); side neighbours 1 -> 0.5 (128); diagonals √2 = 1.414 -> 0.086 (22); two away 2 -> 0.
  const im = L.rasterStrokes(5, 5, [{ color: '#000000', size: 2, points: [[2.5, 2.5]] }]);
  assert.deepEqual(alphaGrid(im), [[0, 0, 0, 0, 0], [0, 22, 128, 22, 0], [0, 128, 255, 128, 0], [0, 22, 128, 22, 0], [0, 0, 0, 0, 0]]);
  assert.deepEqual(L.imagePixel(im, 2, 2), [0, 0, 0, 255]);
});

test('rasterStrokes: a line has round caps; erase removes paint; background flattens', () => {
  // Pen 1 from (1, 2.5) to (4, 2.5): row 2 (centre y 2.5) is on the line. Pixels 1-3 are fully covered,
  // pixel 0 (centre 0.5) and pixel 4 (centre 4.5) are 0.5 from the round caps -> half (128). Rows 1 and 3 are 1 away -> 0.
  const line = [{ color: '#ff0000', size: 1, points: [[1, 2.5], [2, 2.5], [4, 2.5]] }];
  const im = L.rasterStrokes(5, 4, line);
  assert.deepEqual(alphaGrid(im)[2], [128, 255, 255, 255, 128]);
  assert.deepEqual(alphaGrid(im)[1], [0, 0, 0, 0, 0]);
  assert.deepEqual(L.imagePixel(im, 2, 2), [255, 0, 0, 255]);
  // An eraser dot of pen 1 at the centre of pixel (2, 2) removes it completely; the neighbours' centres are
  // 1 away (0.5 + 0.5 - 1 = 0), so they keep their paint. A pen-3 eraser there (1.5 + 0.5 - 1 = 1) clears them too.
  L.drawStrokes(im, [{ color: '#000000', size: 1, erase: true, points: [[2.5, 2.5]] }]);
  assert.deepEqual(alphaGrid(im)[2], [128, 255, 0, 255, 128]);
  L.drawStrokes(im, [{ color: '#000000', size: 3, erase: true, points: [[2.5, 2.5]] }]);
  assert.deepEqual(alphaGrid(im)[2], [128, 0, 0, 0, 128]);
  // Over white: the half-covered end pixel keeps alpha 128, so green and blue are 255 × (1 - 128/255) = 127.
  // Scale 2 doubles every coordinate.
  const flat = L.rasterStrokes(5, 4, line, { background: [255, 255, 255] });
  assert.deepEqual(L.imagePixel(flat, 0, 2), [255, 127, 127, 255]);
  assert.deepEqual(L.imagePixel(flat, 0, 0), [255, 255, 255, 255]);
  assert.equal(alphaGrid(L.rasterStrokes(10, 8, line, { scale: 2 }))[5][4], 255); // (2, 2.5) -> (4, 5): row 5 is on the line
});

test('strokeBounds, fitStrokes and imageTrim', () => {
  const b = L.strokeBounds([{ color: '#000000', size: 4, points: [[12, 22], [108, 68]] }, { color: '#000000', size: 50, erase: true, points: [[0, 0]] }]);
  assert.deepEqual(b, { x0: 10, y0: 20, x1: 110, y1: 70, width: 100, height: 50 }); // pen 4 adds 2 on each side; erasers do not count
  assert.equal(L.strokeBounds([]), null);
  // 100 × 50 of ink into 220 wide with a 10 margin: scale (220 - 20) / 100 = 2, height 50 × 2 + 20 = 120,
  // and the ink's corner (10, 20) lands at (10, 10): dx = 10 - 20 = -10, dy = 10 - 40 = -30.
  assert.deepEqual(L.fitStrokes(b, 220, 10), { scale: 2, dx: -10, dy: -30, width: 220, height: 120 });
  assert.throws(() => L.fitStrokes(b, 20, 10), /more than twice the margin/);
  // One opaque pixel at (3, 1) of a 5 × 5 image, trimmed with a 1-pixel margin -> 3 × 3 with the pixel in the middle.
  const im = L.imageNew(5, 5); L.setPixel(im, 3, 1, [9, 8, 7, 255]);
  assert.deepEqual(L.inkBounds(im), { x: 3, y: 1, width: 1, height: 1 });
  const t = L.imageTrim(im, 1);
  assert.equal(t.width, 3); assert.equal(t.height, 3);
  assert.deepEqual(L.imagePixel(t, 1, 1), [9, 8, 7, 255]);
  assert.deepEqual(L.imagePixel(t, 0, 0), [0, 0, 0, 0]);
  assert.equal(L.imageTrim(L.imageNew(2, 2), 4), null);
});

test('scaleNearest and cellsImage keep hard pixel edges', () => {
  const g = L.cellsImage(2, 1, ['#ff0000', '']);
  assert.deepEqual(Array.from(g.data), [255, 0, 0, 255, 0, 0, 0, 0]);
  const big = L.scaleNearest(g, 2); // each pixel becomes a 2 × 2 block
  assert.equal(big.width, 4); assert.equal(big.height, 2);
  assert.deepEqual(alphaGrid(big), [[255, 255, 0, 0], [255, 255, 0, 0]]);
  assert.deepEqual(L.imagePixel(big, 1, 1), [255, 0, 0, 255]);
  assert.throws(() => L.scaleNearest(g, 1.5), /whole number/);
  assert.throws(() => L.scaleNearest(L.imageNew(4000, 4000), 2), /The limit is 40 megapixels/);
});

test('drawingInput checks and copies a drawing, and refuses anything else', () => {
  assert.equal(L.drawingInput(''), null);
  const d = L.drawingInput({ width: 10, height: 5, strokes: [{ color: '#AABBCC', size: 3, points: [[1, 2]] }], data: 'ignored' });
  assert.deepEqual(d, { grid: false, width: 10, height: 5, strokes: [{ color: '#aabbcc', size: 3, erase: false, points: [[1, 2]] }] });
  assert.deepEqual(L.drawingInput({ cols: 2, rows: 1, cells: ['#FF0000', null] }).cells, ['#ff0000', '']);
  assert.throws(() => L.drawingInput({ width: 10, height: 5, strokes: [{ color: 'red', size: 3, points: [[1, 2]] }] }, 'your signature'), /Could not read your signature\. Press Clear/);
  assert.throws(() => L.drawingInput({ width: 10, height: 5, strokes: [{ color: '#000000', size: 3, points: [[NaN, 2]] }] }), /Could not read the drawing/);
  assert.throws(() => L.drawingInput({ cols: 2, rows: 2, cells: ['', ''] }), /Could not read/);
  assert.throws(() => L.drawingInput('a picture'), /Could not read/);
});
