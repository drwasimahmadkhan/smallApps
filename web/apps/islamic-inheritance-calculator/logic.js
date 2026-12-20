(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'islamic-inheritance-calculator', name: 'Islamic Inheritance Calculator', tagline: 'Shares of heirs under Islamic law',
    features: ['Follows the Hanafi school, as applied to Sunni Muslims in Pakistan, using the rules of Al-Sirajiyyah (the standard Hanafi text on inheritance)',
      'Fixed shares (ashab al-furud), residuaries (asaba), awl when shares add up to more than the estate, and radd when they add up to less',
      'Covers spouses, children, parents, the paternal grandfather, both grandmothers, full, paternal half and maternal half brothers and sisters, nephews and paternal uncles',
      'Pays funeral costs and debts first and caps a bequest (wasiyyah) at one third, then shows each heir\'s fraction, percentage and amount in rupees',
      'Shows who is excluded and why; says plainly which cases it does not cover (orphaned grandchildren, distant kindred)']
  };

  // ---- exact fractions (all denominators here are small, so plain numbers are exact) ----
  function gcd(a, b) { a = Math.abs(a); b = Math.abs(b); while (b) { const t = a % b; a = b; b = t; } return a; }
  function F(n, d) {
    const dd = d === undefined ? 1 : d;
    if (!Number.isSafeInteger(n) || !Number.isSafeInteger(dd) || dd === 0) throw new Error('fraction out of range');
    const g = gcd(n, dd) || 1, s = dd < 0 ? -1 : 1;
    return { n: s * n / g, d: s * dd / g };
  }
  const add = (a, b) => F(a.n * b.d + b.n * a.d, a.d * b.d);
  const sub = (a, b) => F(a.n * b.d - b.n * a.d, a.d * b.d);
  const mul = (a, b) => F(a.n * b.n, a.d * b.d);
  const div = (a, b) => F(a.n * b.d, a.d * b.n);
  const cmp = (a, b) => a.n * b.d - b.n * a.d;
  const ZERO = F(0), ONE = F(1);
  const show = f => (f.n === 0 ? '0' : f.d === 1 ? String(f.n) : `${f.n}/${f.d}`);

  const AGNATES = {
    none: 'None',
    fullNephew: "Full brother's son",
    halfNephew: "Paternal half-brother's son",
    fullUncle: "Father's full brother (paternal uncle)",
    halfUncle: "Father's paternal half-brother",
    fullCousin: "Paternal uncle's son (father's full brother's son)",
    halfCousin: "Son of the father's paternal half-brother"
  };

  /**
   * Hanafi shares for the heirs alive at the death. h holds counts and flags:
   * deceased ('male' | 'female'), spouses, sons, daughters, father, mother, grandfather (father's father),
   * paternalGrandmother (father's mother), maternalGrandmother (mother's mother), fullBrothers, fullSisters,
   * halfBrothers, halfSisters (same father), uterine (same mother), agnate (an AGNATES key), agnateCount.
   * Returns { heirs: [{ key, label, count, share, each, rule }], excluded: [{ label, count, reason }], kind, unallocated, total }.
   */
  function distribute(h) {
    const heirs = [], excluded = [];
    const sons = h.sons || 0, daughters = h.daughters || 0, fullB = h.fullBrothers || 0, fullS = h.fullSisters || 0;
    const halfB = h.halfBrothers || 0, halfS = h.halfSisters || 0, uterine = h.uterine || 0, spouses = h.spouses || 0;
    const agnateCount = h.agnate && h.agnate !== 'none' ? (h.agnateCount || 0) : 0;
    const desc = sons + daughters > 0;
    const father = !!h.father, gf = !father && !!h.grandfather, pAsc = father || gf;
    const sibCount = fullB + fullS + halfB + halfS + uterine;
    const add_ = (key, label, count, fixed, weight, rule) => { const e = { key, label, count, fixed, weight, rule }; heirs.push(e); return e; };
    const drop = (label, count, reason) => excluded.push({ label, count, reason });

    // Spouse
    let spouseShare = ZERO;
    if (spouses > 0) {
      if (h.deceased === 'female') {
        spouseShare = desc ? F(1, 4) : F(1, 2);
        add_('husband', 'Husband', 1, spouseShare, 0, desc ? 'Husband with a child of the deceased: 1/4' : 'Husband with no child of the deceased: 1/2');
      } else {
        spouseShare = desc ? F(1, 8) : F(1, 4);
        add_('wife', spouses > 1 ? 'Wives' : 'Wife', spouses, spouseShare, 0, (desc ? 'Wife or wives with a child of the deceased: 1/8' : 'Wife or wives with no child of the deceased: 1/4') + (spouses > 1 ? ', shared equally' : ''));
      }
    }

    // Father, or the father's father when the father has died
    const parentRule = who => sons ? `${who} with a son: 1/6` : daughters ? `${who} with daughters but no son: 1/6 plus whatever is left over (residuary)` : `${who} with no child: residuary (takes what is left)`;
    if (father) add_('father', 'Father', 1, desc ? F(1, 6) : null, sons ? 0 : 1, parentRule('Father'));
    if (gf) add_('grandfather', "Father's father", 1, desc ? F(1, 6) : null, sons ? 0 : 1, parentRule("Father's father, in place of the father,"));
    if (father && h.grandfather) drop("Father's father", 1, 'excluded by the father');

    // Mother
    const umariyya = h.mother && spouses > 0 && father && !desc && sibCount < 2;
    if (h.mother) {
      if (desc || sibCount >= 2) add_('mother', 'Mother', 1, F(1, 6), 0, desc ? 'Mother with a child of the deceased: 1/6' : 'Mother with two or more brothers or sisters of the deceased (even if they inherit nothing): 1/6');
      else if (umariyya) add_('mother', 'Mother', 1, div(sub(ONE, spouseShare), F(3)), 0, 'Mother with the spouse and the father (Umariyyatan): 1/3 of what remains after the spouse');
      else add_('mother', 'Mother', 1, F(1, 3), 0, gf && spouses > 0 ? "Mother with the father's father (not the father): 1/3 of the whole, per Abu Hanifa" : 'Mother with no child and fewer than two brothers or sisters: 1/3');
    }

    // True grandmothers: 1/6 shared
    const gms = [];
    if (h.paternalGrandmother) { if (h.mother) drop("Father's mother", 1, 'excluded by the mother'); else if (father) drop("Father's mother", 1, 'excluded by the father'); else gms.push("Father's mother"); }
    if (h.maternalGrandmother) { if (h.mother) drop("Mother's mother", 1, 'excluded by the mother'); else gms.push("Mother's mother"); }
    if (gms.length) add_('grandmother', gms.length > 1 ? 'Grandmothers' : gms[0], gms.length, F(1, 6), 0, gms.length > 1 ? "Father's mother and mother's mother share 1/6 equally" : 'Grandmother, with no mother: 1/6');

    // Children
    if (sons) add_('son', sons > 1 ? 'Sons' : 'Son', sons, null, 2, 'Sons are residuaries; with daughters each son takes twice a daughter');
    if (daughters) {
      if (sons) add_('daughter', daughters > 1 ? 'Daughters' : 'Daughter', daughters, null, 1, 'Daughters with a son become residuaries: each takes half a son\'s portion');
      else add_('daughter', daughters > 1 ? 'Daughters' : 'Daughter', daughters, daughters > 1 ? F(2, 3) : F(1, 2), 0, daughters > 1 ? 'Two or more daughters, no son: 2/3 shared equally' : 'One daughter, no son: 1/2');
    }

    // Brothers and sisters
    const blockedBy = sons ? 'a son' : father ? 'the father' : gf ? "the father's father (Abu Hanifa's view, followed in the Hanafi school)" : '';
    const fullSisterResid = !blockedBy && fullS > 0 && !fullB && daughters > 0;
    if (fullB) { if (blockedBy) drop(fullB > 1 ? 'Full brothers' : 'Full brother', fullB, 'excluded by ' + blockedBy); else add_('fullBrother', fullB > 1 ? 'Full brothers' : 'Full brother', fullB, null, 2, 'Full brothers are residuaries; with full sisters each brother takes twice a sister'); }
    if (fullS) {
      const lab = fullS > 1 ? 'Full sisters' : 'Full sister';
      if (blockedBy) drop(lab, fullS, 'excluded by ' + blockedBy);
      else if (fullB) add_('fullSister', lab, fullS, null, 1, 'Full sisters with a full brother become residuaries: each takes half a brother\'s portion');
      else if (daughters) add_('fullSister', lab, fullS, null, 1, 'Full sisters with daughters (and no son) take what is left over (residuary with another)');
      else add_('fullSister', lab, fullS, fullS > 1 ? F(2, 3) : F(1, 2), 0, fullS > 1 ? 'Two or more full sisters: 2/3 shared equally' : 'One full sister: 1/2');
    }
    let halfSisterResid = false;
    const halfBlock = blockedBy ? 'excluded by ' + blockedBy : fullB ? 'excluded by the full brother' : fullSisterResid ? 'excluded by the full sister, who takes the residue alongside the daughters' : '';
    if (halfB) { if (halfBlock) drop(halfB > 1 ? 'Paternal half-brothers' : 'Paternal half-brother', halfB, halfBlock); else add_('halfBrother', halfB > 1 ? 'Paternal half-brothers' : 'Paternal half-brother', halfB, null, 2, 'Paternal half-brothers are residuaries; with paternal half-sisters each takes twice a sister'); }
    if (halfS) {
      const lab = halfS > 1 ? 'Paternal half-sisters' : 'Paternal half-sister';
      if (halfBlock) drop(lab, halfS, halfBlock);
      else if (halfB) add_('halfSister', lab, halfS, null, 1, 'Paternal half-sisters with a paternal half-brother become residuaries');
      else if (fullS >= 2) drop(lab, halfS, 'excluded by two or more full sisters (who take the full 2/3)');
      else if (daughters) { halfSisterResid = true; add_('halfSister', lab, halfS, null, 1, 'Paternal half-sisters with daughters (no son, no full sister) take what is left over'); }
      else if (fullS === 1) add_('halfSister', lab, halfS, F(1, 6), 0, 'Paternal half-sisters with one full sister: 1/6, completing 2/3' + (halfS > 1 ? ', shared equally' : ''));
      else add_('halfSister', lab, halfS, halfS > 1 ? F(2, 3) : F(1, 2), 0, halfS > 1 ? 'Two or more paternal half-sisters: 2/3 shared equally' : 'One paternal half-sister: 1/2');
    }
    if (uterine) {
      const lab = uterine > 1 ? 'Maternal half-brothers and sisters' : 'Maternal half-brother or sister';
      if (desc) drop(lab, uterine, 'excluded by a child of the deceased');
      else if (pAsc) drop(lab, uterine, father ? 'excluded by the father' : "excluded by the father's father");
      else add_('uterine', lab, uterine, uterine > 1 ? F(1, 3) : F(1, 6), 0, uterine > 1 ? 'Two or more maternal half-siblings: 1/3 shared equally, men and women alike' : 'One maternal half-sibling: 1/6');
    }

    // A more distant male relative on the father's side
    if (agnateCount) {
      const lab = AGNATES[h.agnate];
      const nearer = sons ? 'a son' : father ? 'the father' : gf ? "the father's father" : fullB ? 'the full brother' : fullSisterResid ? 'the full sister (residuary with the daughters)' : halfB ? 'the paternal half-brother' : halfSisterResid ? 'the paternal half-sister (residuary with the daughters)' : '';
      if (nearer) drop(lab, agnateCount, 'excluded by ' + nearer + ', a nearer residuary');
      else add_('agnate', lab, agnateCount, null, 1, 'The nearest male relative on the father\'s side is residuary: takes what is left, shared equally');
    }

    if (!heirs.length && !excluded.length) L.fail('Enter at least one living heir, for example a spouse, a child or a parent.');

    // Fixed shares, then awl, radd or the residue.
    const fixedSum = heirs.reduce((s, e) => (e.fixed ? add(s, e.fixed) : s), ZERO);
    const resid = heirs.filter(e => e.weight > 0);
    let kind = 'exact', unallocated = ZERO;
    heirs.forEach(e => { e.share = e.fixed || ZERO; });
    if (cmp(fixedSum, ONE) > 0) {
      kind = 'awl';
      heirs.forEach(e => { e.share = e.fixed ? div(e.fixed, fixedSum) : ZERO; });
    } else if (resid.length) {
      const left = sub(ONE, fixedSum), units = resid.reduce((s, e) => s + e.weight * e.count, 0);
      resid.forEach(e => { e.share = add(e.share, mul(left, F(e.weight * e.count, units))); });
      kind = left.n === 0 ? 'exact' : 'residue';
    } else if (cmp(fixedSum, ONE) < 0) {
      const others = heirs.filter(e => e.key !== 'husband' && e.key !== 'wife');
      if (others.length) {
        kind = 'radd';
        const otherSum = sub(fixedSum, spouseShare), pool = sub(ONE, spouseShare);
        others.forEach(e => { e.share = mul(pool, div(e.fixed, otherSum)); });
      } else { kind = 'unallocated'; unallocated = sub(ONE, fixedSum); }
    }
    heirs.forEach(e => { e.each = div(e.share, F(e.count)); });
    // A residuary gets nothing when the fixed shares use up the estate (in the Hanafi school, full brothers do not
    // share in the maternal half-siblings' third: the Himariyya case).
    heirs.filter(e => e.share.n === 0).forEach(e => drop(e.label, e.count, 'residuary, but the fixed shares use up the whole estate, so nothing is left'));
    return { heirs: heirs.filter(e => e.share.n > 0), excluded, kind, fixedSum, unallocated };
  }

  /** The smallest number of equal parts that gives every person a whole number of parts. */
  function commonParts(heirs, unallocated) {
    let d = unallocated.d;
    heirs.forEach(e => { d = d / gcd(d, e.each.d) * e.each.d; });
    return d;
  }

  /** Splits whole paisa among people exactly (largest remainder), so the amounts add up to the estate. */
  function splitPaisa(totalPaisa, parts) {
    const T = BigInt(totalPaisa);
    const q = parts.map(p => T * BigInt(p.n) / BigInt(p.d)), rem = parts.map(p => (T * BigInt(p.n)) % BigInt(p.d));
    let left = T - q.reduce((a, b) => a + b, 0n);
    const order = parts.map((p, i) => i).sort((i, j) => {
      const x = rem[i] * BigInt(parts[j].d), y = rem[j] * BigInt(parts[i].d);
      return x > y ? -1 : x < y ? 1 : i - j;
    });
    for (let k = 0; left > 0n && k < order.length; k++, left--) q[order[k]]++;
    return q.map(Number);
  }

  const KIND = {
    exact: 'Shares fit the estate exactly',
    residue: 'Fixed shares first, the rest to the residuaries (asaba)',
    awl: 'Awl: the fixed shares add up to more than the estate, so every share is reduced in proportion',
    radd: 'Radd: shares add up to less than the estate and there is no residuary, so the surplus returns to the sharers in proportion (never to a spouse)',
    unallocated: 'Part of the estate is left over and only a spouse inherits: it is not decided here'
  };

  const count = (v, label, max) => L.num(v === '' || v === undefined || v === null ? '0' : v, label, { integer: true, min: 0, max });
  const rs = n => 'Rs ' + L.fmt(n, 2);

  const spec = {
    inputs: [
      { id: 'estate', label: 'Total value of the estate (Rs)', type: 'number', value: '2,700,000', help: 'Everything the deceased owned at death: property, cash, gold, shares.' },
      { id: 'funeral', label: 'Funeral costs paid from the estate (Rs)', type: 'number', value: '0' },
      { id: 'debts', label: 'Debts, including unpaid mahr (Rs)', type: 'number', value: '0' },
      { id: 'bequest', label: 'Bequest (wasiyyah) to non-heirs (Rs)', type: 'number', value: '0', help: 'Capped at one third of what is left after debts. A bequest to an heir needs the other heirs\' consent.' },
      { id: 'deceased', label: 'The deceased was a', type: 'select', value: 'male', options: [{ value: 'male', label: 'Man' }, { value: 'female', label: 'Woman' }] },
      { id: 'spouses', label: 'Surviving wives (0-4), or husband (0 or 1)', type: 'number', value: '1', help: 'Only a spouse married at the time of death (or in the waiting period of a revocable divorce).' },
      { id: 'sons', label: 'Sons alive at the death', type: 'number', value: '0' },
      { id: 'daughters', label: 'Daughters alive at the death', type: 'number', value: '2' },
      { id: 'father', label: 'Father alive', type: 'checkbox', value: true },
      { id: 'mother', label: 'Mother alive', type: 'checkbox', value: true },
      { id: 'grandfather', label: "Father's father alive", type: 'checkbox', value: false },
      { id: 'paternalGrandmother', label: "Father's mother alive", type: 'checkbox', value: false },
      { id: 'maternalGrandmother', label: "Mother's mother alive", type: 'checkbox', value: false },
      { id: 'fullBrothers', label: 'Full brothers (same father and mother)', type: 'number', value: '0' },
      { id: 'fullSisters', label: 'Full sisters', type: 'number', value: '0' },
      { id: 'halfBrothers', label: 'Paternal half-brothers (same father only)', type: 'number', value: '0' },
      { id: 'halfSisters', label: 'Paternal half-sisters (same father only)', type: 'number', value: '0' },
      { id: 'uterine', label: 'Maternal half-brothers and sisters (same mother only)', type: 'number', value: '0' },
      { id: 'agnate', label: 'Nearest other male relative on the father\'s side', type: 'select', value: 'none', options: Object.keys(AGNATES).map(k => ({ value: k, label: AGNATES[k] })), help: 'Only matters when no son, father, grandfather or brother inherits. Choose the nearest one alive, in this order.' },
      { id: 'agnateCount', label: 'How many of that relative', type: 'number', value: '0' },
      { id: 'orphans', label: 'A son or daughter died before the deceased and left children', type: 'checkbox', value: false }
    ],
    compute(v) {
      const estate = L.num(v.estate, 'the estate value', { min: 0, max: 1e13 });
      const funeral = L.num(v.funeral === '' ? '0' : v.funeral, 'funeral costs', { min: 0, max: 1e13 });
      const debts = L.num(v.debts === '' ? '0' : v.debts, 'debts', { min: 0, max: 1e13 });
      const bequest = L.num(v.bequest === '' ? '0' : v.bequest, 'the bequest', { min: 0, max: 1e13 });
      const deceased = L.choice({ male: 1, female: 1 }, v.deceased, 'option for the deceased') && v.deceased;
      const spouses = count(v.spouses, 'the number of spouses', 4);
      if (deceased === 'female' && spouses > 1) L.fail('A woman leaves at most one husband: enter 0 or 1.');
      L.choice(AGNATES, v.agnate, 'relative');
      if (v.orphans) L.fail('Grandchildren whose parent died first are not covered. In Pakistan, section 4 of the Muslim Family Laws Ordinance 1961 gives them the share their parent would have had, which differs from the classical Hanafi rule. Ask a lawyer or a mufti for this case.');
      const h = {
        deceased, spouses, father: !!v.father, mother: !!v.mother, grandfather: !!v.grandfather,
        paternalGrandmother: !!v.paternalGrandmother, maternalGrandmother: !!v.maternalGrandmother, agnate: v.agnate,
        sons: count(v.sons, 'sons', 40), daughters: count(v.daughters, 'daughters', 40),
        fullBrothers: count(v.fullBrothers, 'full brothers', 40), fullSisters: count(v.fullSisters, 'full sisters', 40),
        halfBrothers: count(v.halfBrothers, 'paternal half-brothers', 40), halfSisters: count(v.halfSisters, 'paternal half-sisters', 40),
        uterine: count(v.uterine, 'maternal half-siblings', 40), agnateCount: count(v.agnateCount, 'the number of that relative', 40)
      };
      if (h.agnate !== 'none' && !h.agnateCount) L.fail('Enter how many of the chosen relative are alive, or choose "None".');
      const net = estate - funeral - debts;
      if (net <= 0) {
        return { items: [{ label: 'Left for the heirs', value: rs(0) }, { label: 'Estate', value: rs(estate) }, { label: 'Funeral costs and debts', value: rs(funeral + debts) }],
          note: 'Funeral costs and debts use up the whole estate, so there is nothing to inherit. Heirs are not personally liable for debts beyond the estate.' };
      }
      const cap = net / 3, wasiyyah = Math.min(bequest, cap);
      const dist = net - wasiyyah;
      const r = distribute(h);
      const parts = commonParts(r.heirs, r.unallocated);
      const people = [];
      r.heirs.forEach(e => { for (let i = 0; i < e.count; i++) people.push(e.each); });
      const paisa = splitPaisa(Math.round(dist * 100), people.concat(r.unallocated.n ? [r.unallocated] : []));
      let at = 0;
      const rows = r.heirs.map(e => {
        const mine = paisa.slice(at, at + e.count); at += e.count;
        const total = mine.reduce((a, b) => a + b, 0) / 100;
        return [e.label, e.count, show(e.share), show(e.each), L.pct(e.share.n / e.share.d * 100, 2), rs(mine[0] / 100), rs(total), e.rule];
      });
      if (r.unallocated.n) rows.push(['Left over (see note)', '—', show(r.unallocated), '—', L.pct(r.unallocated.n / r.unallocated.d * 100, 2), '—', rs(paisa[paisa.length - 1] / 100), 'Goes to distant kindred (such as a daughter\'s or sister\'s children, maternal uncles); if there are none, later Hanafi scholars return it to the spouse']);
      r.excluded.forEach(x => rows.push([x.label, x.count, '0', '0', '0.00%', rs(0), rs(0), x.reason]));
      const notes = [];
      if (bequest > cap) notes.push(`The bequest of ${rs(bequest)} is more than one third of ${rs(net)}, so only ${rs(cap)} is paid unless the adult heirs agree to more.`);
      if (r.kind === 'unallocated') notes.push(`${show(r.unallocated)} of the estate has no sharer or residuary among the heirs entered. In the Hanafi school it goes to distant kindred (dhawu al-arham), who this app does not cover; if there are none, it returns to the spouse.`);
      notes.push('Based on the Hanafi rules in Al-Sirajiyyah, as applied to Sunni Muslims in Pakistan under the Muslim Personal Law (Shariat) Application Act 1962. Not covered: grandchildren through a son or daughter who died first, distant kindred, missing persons, unborn children and people of another faith (who do not inherit). This is a study aid: confirm with a qualified mufti or the court before dividing a real estate.');
      return {
        items: [
          { label: 'Left for the heirs', value: rs(dist) },
          { label: 'Paid first', value: `funeral ${rs(funeral)}, debts ${rs(debts)}, bequest ${rs(wasiyyah)}` },
          { label: 'How it was divided', value: KIND[r.kind] },
          { label: 'Divide the estate into', value: `${L.fmt(parts, 0)} equal parts` },
          { label: 'Heirs who inherit', value: r.heirs.map(e => `${e.label}${e.count > 1 ? ' × ' + e.count : ''}: ${show(e.each)} each`).join('; ') }
        ],
        table: { caption: 'Shares of the estate left for the heirs', columns: ['Heir', 'Persons', 'Share (all of them)', 'Share (each)', 'Percent', 'Amount each', 'Amount (all of them)', 'Rule'], rows },
        bars: r.heirs.map(e => ({ label: e.label, value: e.share.n / e.share.d * 100, display: L.pct(e.share.n / e.share.d * 100, 1) })),
        barsMax: 100,
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, distribute, commonParts, splitPaisa, F, show };
});
