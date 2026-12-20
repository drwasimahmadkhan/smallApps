const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { keywords: 'chai, fresh, smart', style: 'all', count: '12', maxLen: '20', seed: '42' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('blends worked by hand: shared letters, then a vowel meeting a consonant', () => {
  assert.equal(app.blend('Smart', 'Artisan'), 'Smartisan'); // "art" is shared
  // Chai + Fresh: aim for 6 letters; cha|resh, cha|sh and ch|esh all alternate; 7 and 5 letters tie, keep more of chai then of fresh
  assert.equal(app.blend('Chai', 'Fresh'), 'Charesh');
  // Smart + Chai: sma|hai and smar|ai are both 6 letters; keep more of smart
  assert.equal(app.blend('Smart', 'Chai'), 'Smarai');
  assert.equal(app.blend('Chai', 'Smart'), 'Chamart');
});
test('candidate lists: one keyword gives 8 classic and 15 modern names', () => {
  const classic = app.candidates(['Chai'], 'classic');
  assert.equal(classic.length, 8);
  assert.equal(classic[0].name, 'Chai Traders');
  const modern = app.candidates(['Chai'], 'modern').map(c => c.name);
  assert.equal(modern.length, 15); // 10 endings + 5 beginnings
  assert.ok(modern.includes('Chaify') && modern.includes('Chaily') && modern.includes('GoChai'));
  assert.equal(app.candidates(['Smart'], 'modern').length, 14); // no "SmartSmart"
  assert.deepEqual(app.candidates(['Chai', 'Smart'], 'blend').map(c => c.name), ['ChaiSmart', 'Chamart', 'SmartChai', 'Smarai']);
});
test('length limit: only "Chai Mart" (9 characters) fits 9 of the 8 classic names', () => {
  const r = run({ keywords: 'chai', style: 'classic', maxLen: '9', count: '5' });
  assert.equal(r.items[0].value, 'Chai Mart');
  assert.equal(r.items[1].value, '1 of 8 (showing all 1)');
  assert.deepEqual(r.table.rows[0], ['Chai Mart', 'classic', 9, 'chaimart.pk / .com']);
});
test('the same seed gives the same list; the count is respected; no repeats', () => {
  const a = run({}), b = run({});
  assert.deepEqual(a.table.rows, b.table.rows);
  assert.equal(a.table.rows.length, 12);
  assert.equal(new Set(a.table.rows.map(r => r[0].toLowerCase())).size, 12);
  assert.match(a.items[3].value, /^42 \(same seed/);
  assert.equal(app.webIdea('Chai & Sons'), 'chaiandsons');
  assert.deepEqual(app.parseKeywords('Chai, CHAI, tea'), ['Chai', 'Tea']);
});
test('a blank seed makes a fresh list and shows its seed', () => {
  const r = run({ seed: '' });
  assert.match(r.items[3].value, /^\d+ \(type it in the seed box/);
});
test('refuses unusable keywords, counts, seeds and styles with a friendly message', () => {
  assert.throws(() => run({ keywords: '' }), /at least one keyword/);
  assert.throws(() => run({ keywords: 'chai2' }), /English letters/);
  assert.throws(() => run({ keywords: 'a' }), /2 to 20 letters/);
  assert.throws(() => run({ keywords: 'a1, b, c' }), /English letters/);
  assert.throws(() => run({ keywords: 'aa, bb, cc, dd, ee, ff, gg' }), /at most 6/);
  assert.throws(() => run({ count: '0' }), /at least 1/);
  assert.throws(() => run({ count: '2.5' }), /whole number/);
  assert.throws(() => run({ seed: 'abc' }), /seed must be a whole number/);
  assert.throws(() => run({ style: 'constructor' }), /valid style/);
  assert.throws(() => run({ keywords: 'restaurant', maxLen: '4' }), /No idea is 4 characters/);
});
