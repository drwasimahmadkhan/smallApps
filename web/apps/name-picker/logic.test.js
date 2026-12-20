const test = require('node:test');
const assert = require('node:assert/strict');
const { parseEntries, draw, parseSeed, spec } = require('./logic.js');
const base = { names: 'Ayesha\nBilal\nFatima * 2\nHamza', count: '1', repeatsOnce: true, seed: '' };

test('entries: extra tickets, repeated names and blank lines', () => {
  const p = parseEntries('Ali * 3\n\nsara\nSara\n  Bilal  ', true);
  assert.deepEqual(p.map(x => [x.name, x.tickets]), [['Ali', 3], ['sara', 1], ['Bilal', 1]]);
  const q = parseEntries('Ali\nali\nAli * 2', false);
  assert.deepEqual(q.map(x => [x.name, x.tickets]), [['Ali', 4]]); // 1 + 1 + 2 when repeats are extra entries
});

test('chance to be drawn first: tickets over total, worked by hand', () => {
  // 1 + 1 + 2 + 1 = 5 entries, so Fatima has 2/5 = 40% and the others 1/5 = 20%
  const r = spec.compute({ ...base, count: '4', seed: '7' });
  const chance = Object.fromEntries(r.table.rows.map(row => [row[1], row[3]]));
  assert.deepEqual(chance, { Ayesha: '20.0%', Bilal: '20.0%', Fatima: '40.0%', Hamza: '20.0%' });
  assert.equal(r.items[1].value, '4 (5 entries)');
});

test('same seed gives the same draw; winners are distinct people from the list', () => {
  const a = spec.compute({ ...base, count: '3', seed: '2814736512' });
  const b = spec.compute({ ...base, count: '3', seed: '2814736512' });
  assert.equal(a.text, b.text);
  const names = a.table.rows.map(r => r[1]);
  assert.equal(new Set(names).size, 3);
  assert.ok(names.every(n => ['Ayesha', 'Bilal', 'Fatima', 'Hamza'].includes(n)));
  assert.match(a.items[2].value, /^2814736512 \(same seed/);
  const fresh = spec.compute(base);
  assert.match(fresh.items[2].value, /^\d+ \(type it in the seed box/);
});

test('the draw is fair: over 6,000 seeded draws each of 3 names wins about a third, a double ticket about half', () => {
  const people = parseEntries('A\nB\nC', true);
  const wins = { A: 0, B: 0, C: 0 };
  for (let s = 1; s <= 6000; s++) wins[draw(people, 1, s)[0].name]++;
  for (const k of 'ABC') assert.ok(Math.abs(wins[k] - 2000) < 150, `${k} won ${wins[k]} times`);
  const weighted = parseEntries('A * 2\nB\nC', true);
  let a = 0;
  for (let s = 1; s <= 6000; s++) if (draw(weighted, 1, s)[0].name === 'A') a++;
  assert.ok(Math.abs(a - 3000) < 180, `A won ${a} times`);
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => parseEntries(' \n ', true), /Type or paste the names/);
  assert.throws(() => parseEntries('Ali * three', true), /how many entries/);
  assert.throws(() => parseEntries(' * 2', true), /no name/);
  assert.throws(() => spec.compute({ ...base, count: '5' }), /only 4 different names/);
  assert.throws(() => spec.compute({ ...base, count: '0' }), /at least 1/);
  assert.throws(() => parseSeed('abc'), /whole number/);
  assert.throws(() => parseSeed('99999999999'), /at most 4294967295/);
});
