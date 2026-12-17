const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

// Every expected fraction below is a worked textbook case (Al-Sirajiyyah and its standard commentaries),
// re-derived by hand in the comments.
const share = (r, key) => { const e = r.heirs.find(x => x.key === key); return e ? app.show(e.share) : '0'; };
const each = (r, key) => app.show(r.heirs.find(x => x.key === key).each);
const base = { estate: '2,700,000', funeral: '0', debts: '0', bequest: '0', deceased: 'male', spouses: '0', sons: '0', daughters: '0', father: false, mother: false,
  grandfather: false, paternalGrandmother: false, maternalGrandmother: false, fullBrothers: '0', fullSisters: '0', halfBrothers: '0', halfSisters: '0',
  uterine: '0', agnate: 'none', agnateCount: '0', orphans: false };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('fixed shares and residue: wife, son and daughter; parents with a son', () => {
  // Wife 1/8; the remaining 7/8 to son and daughter 2 : 1, so son 7/8 × 2/3 = 7/12, daughter 7/24
  const r = app.distribute({ deceased: 'male', spouses: 1, sons: 1, daughters: 1 });
  assert.equal(share(r, 'wife'), '1/8');
  assert.equal(share(r, 'son'), '7/12');
  assert.equal(share(r, 'daughter'), '7/24');
  // Father 1/6 and mother 1/6 with a son; the son takes the rest, 2/3
  const p = app.distribute({ father: true, mother: true, sons: 1 });
  assert.deepEqual([share(p, 'father'), share(p, 'mother'), share(p, 'son')], ['1/6', '1/6', '2/3']);
  // Father, mother and two brothers: the brothers are excluded by the father yet still cut the mother to 1/6; father 5/6
  const b = app.distribute({ father: true, mother: true, fullBrothers: 2 });
  assert.deepEqual([share(b, 'mother'), share(b, 'father')], ['1/6', '5/6']);
  assert.match(b.excluded[0].reason, /excluded by the father/);
});

test('awl: husband and two full sisters, and the Minbariyya case', () => {
  // 1/2 + 2/3 = 7/6: base 6 rises to 7. Husband 3/7, sisters 4/7 (2/7 each)
  const r = app.distribute({ deceased: 'female', spouses: 1, fullSisters: 2 });
  assert.equal(r.kind, 'awl');
  assert.deepEqual([share(r, 'husband'), share(r, 'fullSister'), each(r, 'fullSister')], ['3/7', '4/7', '2/7']);
  // Wife 1/8, two daughters 2/3, father 1/6, mother 1/6 = 27/24: base 24 rises to 27
  const m = app.distribute({ deceased: 'male', spouses: 1, daughters: 2, father: true, mother: true });
  assert.deepEqual([share(m, 'wife'), share(m, 'daughter'), share(m, 'father'), share(m, 'mother')], ['1/9', '16/27', '4/27', '4/27']);
  // Rupees: 2,700,000 × 1/9 = 300,000; each daughter 2,700,000 × 8/27 = 800,000
  const out = run({ spouses: '1', daughters: '2', father: true, mother: true });
  assert.deepEqual(out.table.rows[0].slice(0, 7), ['Wife', 1, '1/9', '1/9', '11.11%', 'Rs 300,000.00', 'Rs 300,000.00']);
  assert.equal(out.table.rows.find(x => x[0] === 'Daughters')[5], 'Rs 800,000.00');
  assert.equal(out.items[3].value, '27 equal parts');
});

test('radd: surplus returns to the sharers except the spouse', () => {
  // Mother 1/6 + daughter 1/2 = 2/3, no residuary: returned 1 : 3, so mother 1/4, daughter 3/4
  const r = app.distribute({ mother: true, daughters: 1 });
  assert.equal(r.kind, 'radd');
  assert.deepEqual([share(r, 'mother'), share(r, 'daughter')], ['1/4', '3/4']);
  // Wife keeps 1/8; the other 7/8 goes 1 : 3 to mother and daughter: 7/32 and 21/32
  const w = app.distribute({ deceased: 'male', spouses: 1, mother: true, daughters: 1 });
  assert.deepEqual([share(w, 'wife'), share(w, 'mother'), share(w, 'daughter')], ['1/8', '7/32', '21/32']);
  // Only a wife: she takes 1/4 and 3/4 is left for distant kindred, not given to her here
  const o = app.distribute({ deceased: 'male', spouses: 1 });
  assert.deepEqual([o.kind, app.show(o.unallocated)], ['unallocated', '3/4']);
});

test('Umariyyatan, the grandfather in place of the father, and grandmothers', () => {
  // Husband 1/2, mother 1/3 of the remaining 1/2 = 1/6, father the rest 1/3
  const h = app.distribute({ deceased: 'female', spouses: 1, father: true, mother: true });
  assert.deepEqual([share(h, 'husband'), share(h, 'mother'), share(h, 'father')], ['1/2', '1/6', '1/3']);
  // Wife 1/4, mother 1/3 of 3/4 = 1/4, father 1/2
  const w = app.distribute({ deceased: 'male', spouses: 1, father: true, mother: true });
  assert.deepEqual([share(w, 'wife'), share(w, 'mother'), share(w, 'father')], ['1/4', '1/4', '1/2']);
  // With the father's father instead, the mother takes 1/3 of the whole (Abu Hanifa): husband 1/2, mother 1/3, grandfather 1/6
  const g = app.distribute({ deceased: 'female', spouses: 1, grandfather: true, mother: true, fullBrothers: 1 });
  assert.deepEqual([share(g, 'mother'), share(g, 'grandfather')], ['1/3', '1/6']);
  assert.match(g.excluded[0].reason, /father's father/);
  // Both grandmothers share 1/6 (1/12 each); the son takes 5/6. The father excludes his own mother only.
  const gm = app.distribute({ paternalGrandmother: true, maternalGrandmother: true, sons: 1 });
  assert.deepEqual([share(gm, 'grandmother'), each(gm, 'grandmother'), share(gm, 'son')], ['1/6', '1/12', '5/6']);
  const gf = app.distribute({ paternalGrandmother: true, maternalGrandmother: true, father: true, sons: 1 });
  assert.equal(share(gf, 'grandmother'), '1/6');
  assert.equal(gf.heirs.find(x => x.key === 'grandmother').label, "Mother's mother");
});

test('sisters: residuary with daughters, completing 2/3, and the Himariyya case', () => {
  // Daughter 1/2, full sister takes the other 1/2 as residuary with the daughter; the paternal half-siblings are excluded by her
  const d = app.distribute({ daughters: 1, fullSisters: 1, halfBrothers: 1, halfSisters: 2 });
  assert.deepEqual([share(d, 'daughter'), share(d, 'fullSister')], ['1/2', '1/2']);
  assert.equal(d.excluded.length, 2);
  // Full sister 1/2, paternal half-sister 1/6 (completing 2/3), paternal uncle the rest 1/3
  const s = app.distribute({ fullSisters: 1, halfSisters: 1, agnate: 'fullUncle', agnateCount: 1 });
  assert.deepEqual([share(s, 'fullSister'), share(s, 'halfSister'), share(s, 'agnate')], ['1/2', '1/6', '1/3']);
  // Husband 1/2, mother 1/6, two maternal half-brothers 1/3: nothing is left for the full brother (Hanafi: no sharing)
  const m = app.distribute({ deceased: 'female', spouses: 1, mother: true, uterine: 2, fullBrothers: 1 });
  assert.deepEqual([share(m, 'husband'), share(m, 'mother'), share(m, 'uterine'), share(m, 'fullBrother')], ['1/2', '1/6', '1/3', '0']);
  assert.match(m.excluded[0].reason, /nothing is left/);
});

test('debts and bequest come first; rupees add up exactly to the paisa', () => {
  // 1,000,000 − funeral 50,000 − debts 150,000 = 800,000. Bequest 400,000 is capped at a third: 266,666.67.
  // Left 533,333.33 for three sons: 177,777.78 + 177,777.78 + 177,777.77 (largest remainder)
  const r = run({ estate: '1000000', funeral: '50000', debts: '150000', bequest: '400000', sons: '3' });
  assert.equal(r.items[0].value, 'Rs 533,333.33');
  assert.equal(r.table.rows[0][6], 'Rs 533,333.33');
  assert.match(r.note, /only Rs 266,666.67 is paid/);
  assert.deepEqual(app.splitPaisa(1000, [app.F(1, 3), app.F(1, 3), app.F(1, 3)]), [334, 333, 333]);
  const z = run({ estate: '100', debts: '500', sons: '1' });
  assert.equal(z.items[0].value, 'Rs 0.00');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ estate: 'ten lakh' }), /valid number for the estate value/);
  assert.throws(() => run({ estate: '-5' }), /at least 0/);
  assert.throws(() => run({ deceased: 'female', spouses: '2' }), /at most one husband/);
  assert.throws(() => run({ spouses: '5' }), /at most 4/);
  assert.throws(() => run({ sons: '1.5' }), /whole number/);
  assert.throws(() => run({ orphans: true, sons: '1' }), /Muslim Family Laws Ordinance/);
  assert.throws(() => run({}), /at least one living heir/);
  assert.throws(() => run({ agnate: 'fullUncle', agnateCount: '0', sons: '1' }), /how many of the chosen relative/);
});
