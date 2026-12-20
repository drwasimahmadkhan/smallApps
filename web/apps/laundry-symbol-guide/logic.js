(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'laundry-symbol-guide', name: 'Laundry Symbol Guide', tagline: 'Meaning of care label symbols',
    features: ['Pick what you see on the label (tub, triangle, square, iron, circle) and get plain care instructions',
      'Every common symbol described in words: dots, bars, crosses, lines and letters',
      'Covers the international (ISO 3758 / GINETEX) and American (ASTM) styles',
      'Search the full list, for example "two dots", "triangle" or "shade"',
      'Temperatures in °C with °F, and which fabrics usually take each iron setting']
  };

  // [what the symbol looks like, what it means, short summary for the one-line care text]
  const GROUPS = {
    wash: { title: 'Washing (tub)', list: {
      w95: ['Tub with 95 or 6 dots', 'Machine wash, up to 95 °C (200 °F), normal cycle. Whites and cotton that can be boiled.', 'wash up to 95 °C'],
      w70: ['Tub with 70 or 5 dots', 'Machine wash, up to 70 °C (160 °F), normal cycle.', 'wash up to 70 °C'],
      w60: ['Tub with 60 or 4 dots', 'Machine wash, up to 60 °C (140 °F), normal cycle.', 'wash up to 60 °C'],
      w60m: ['Tub with 60 or 4 dots and one bar under it', 'Up to 60 °C on a mild (synthetics / permanent press) cycle: less spinning.', 'wash up to 60 °C on a mild cycle'],
      w50: ['Tub with 50 or 3 dots', 'Machine wash, up to 50 °C (120 °F), normal cycle.', 'wash up to 50 °C'],
      w50m: ['Tub with 50 or 3 dots and one bar', 'Up to 50 °C on a mild (synthetics) cycle.', 'wash up to 50 °C on a mild cycle'],
      w40: ['Tub with 40 or 2 dots', 'Machine wash, up to 40 °C (105 °F), normal cycle.', 'wash up to 40 °C'],
      w40m: ['Tub with 40 or 2 dots and one bar', 'Up to 40 °C on a mild (synthetics / permanent press) cycle.', 'wash up to 40 °C on a mild cycle'],
      w40vm: ['Tub with 40 or 2 dots and two bars', 'Up to 40 °C on a very mild (wool / delicates) cycle: little movement and spin.', 'wash up to 40 °C on a very gentle (wool) cycle'],
      w30: ['Tub with 30 or 1 dot', 'Machine wash cold to warm, up to 30 °C (85 °F), normal cycle.', 'wash up to 30 °C'],
      w30m: ['Tub with 30 or 1 dot and one bar', 'Up to 30 °C on a mild cycle.', 'wash up to 30 °C on a mild cycle'],
      w30vm: ['Tub with 30 or 1 dot and two bars', 'Up to 30 °C on a very mild (wool / delicates) cycle.', 'wash up to 30 °C on a very gentle cycle'],
      hand: ['Tub with a hand in it', 'Hand wash only, up to 40 °C. Do not rub hard or wring; squeeze gently.', 'hand wash only (up to 40 °C)'],
      nowash: ['Tub with a cross through it', 'Do not wash with water at home. Usually means dry clean.', 'do not wash']
    } },
    bleach: { title: 'Bleaching (triangle)', list: {
      any: ['Empty triangle', 'Any bleach may be used, chlorine or oxygen (non-chlorine).', 'any bleach is fine'],
      oxygen: ['Triangle with two slanting lines inside', 'Only oxygen / non-chlorine (colour-safe) bleach. No chlorine bleach.', 'only non-chlorine (colour-safe) bleach'],
      cl: ['Triangle with "Cl" inside (older labels)', 'Chlorine bleach may be used.', 'chlorine bleach allowed'],
      no: ['Triangle with a cross through it (often filled black)', 'Do not bleach.', 'no bleach']
    } },
    tumble: { title: 'Tumble drying (square with a circle)', list: {
      normal: ['Square with an empty circle', 'Tumble dry allowed, normal heat.', 'tumble dry'],
      low: ['Square with a circle and 1 dot', 'Tumble dry on low heat (exhaust up to 60 °C).', 'tumble dry low'],
      medium: ['Square with a circle and 2 dots', 'Tumble dry on normal heat (exhaust up to 80 °C).', 'tumble dry normal heat'],
      noheat: ['Square with a filled black circle (American labels)', 'Tumble dry with no heat (air only).', 'tumble dry with no heat'],
      no: ['Square with a circle and a cross through it', 'Do not tumble dry.', 'do not tumble dry']
    } },
    natural: { title: 'Natural drying (square with lines)', list: {
      line: ['Square with one vertical line, or with a curved line at the top', 'Hang to dry on a line or hanger.', 'hang to dry'],
      drip: ['Square with two or three vertical lines', 'Drip dry: hang up soaking wet, do not wring or spin.', 'drip dry without wringing'],
      flat: ['Square with one horizontal line in the middle', 'Dry flat: lay it out flat (keeps knitwear in shape).', 'dry flat'],
      dripflat: ['Square with two horizontal lines', 'Drip flat dry: lay flat while still wet, without wringing.', 'dry flat while wet, without wringing'],
      shade: ['Any drying square with two short slanting lines in the top-left corner', 'Dry in the shade, out of direct sun (colours fade).', 'dry in the shade']
    } },
    iron: { title: 'Ironing (iron)', list: {
      i1: ['Iron with 1 dot', 'Iron on low, up to 110 °C (230 °F). For nylon, acrylic and other synthetics. Steam may damage it.', 'iron on low (110 °C)'],
      i2: ['Iron with 2 dots', 'Iron on medium, up to 150 °C (300 °F). For polyester, wool and silk.', 'iron on medium (150 °C)'],
      i3: ['Iron with 3 dots', 'Iron on high, up to 200 °C (390 °F). For cotton and linen.', 'iron on high (200 °C)'],
      any: ['Iron with no dots', 'Ironing is fine at any setting the fabric takes.', 'iron as needed'],
      nosteam: ['Iron with crossed lines below it', 'Iron without steam.', 'iron without steam'],
      no: ['Iron with a cross through it', 'Do not iron.', 'do not iron']
    } },
    pro: { title: 'Professional cleaning (circle)', list: {
      any: ['Empty circle', 'Can be dry cleaned (any usual solvent).', 'can be dry cleaned'],
      p: ['Circle with the letter P', 'Dry clean with perchloroethylene or hydrocarbon solvents (normal process).', 'dry clean (P)'],
      pmild: ['Circle with P and a bar under it', 'Dry clean with P solvents on a mild process.', 'dry clean (P, mild)'],
      f: ['Circle with the letter F', 'Dry clean with hydrocarbon (petroleum) solvents only.', 'dry clean with hydrocarbon solvent only (F)'],
      fmild: ['Circle with F and a bar under it', 'Hydrocarbon solvents only, on a mild process.', 'dry clean (F, mild)'],
      w: ['Circle with the letter W', 'Professional wet cleaning is allowed.', 'professional wet clean allowed'],
      no: ['Circle with a cross through it', 'Do not dry clean.', 'do not dry clean'],
      nowet: ['Circle with W and a cross through it', 'Do not professionally wet clean.', 'no professional wet cleaning']
    } }
  };
  const NONE = 'none';
  const opts = g => [{ value: NONE, label: 'Not on the label' }].concat(Object.keys(GROUPS[g].list).map(k => ({ value: k, label: GROUPS[g].list[k][0] })));

  /** Every symbol whose look or meaning contains all the search words. */
  function search(q) {
    const words = String(q || '').toLowerCase().replace(/[^a-z0-9°\s]/g, ' ').split(/\s+/).filter(Boolean)
      .map(w => ({ one: '1', two: '2', three: '3', four: '4', five: '5', six: '6', dots: 'dot', lines: 'line', bars: 'bar' }[w] || w));
    // a number matches only as a whole number ("3" not "30"); a word matches the start of a word ("dot" -> "dots")
    const tests = w => /^\d+$/.test(w) ? new RegExp(`(^|\\D)${w}(\\D|$)`) : new RegExp(`(^|[^a-z])${w.replace(/[^a-z0-9°]/g, '')}`);
    const out = [];
    for (const g of Object.keys(GROUPS)) for (const k of Object.keys(GROUPS[g].list)) {
      const [look, mean] = GROUPS[g].list[k];
      const hay = `${GROUPS[g].title} ${look} ${mean}`.toLowerCase();
      if (words.every(w => tests(w).test(hay))) out.push([GROUPS[g].title, look, mean]);
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'wash', label: 'Tub (washing)', type: 'select', value: 'w40', options: opts('wash') },
      { id: 'bleach', label: 'Triangle (bleach)', type: 'select', value: 'no', options: opts('bleach') },
      { id: 'tumble', label: 'Square with circle (tumble dryer)', type: 'select', value: 'low', options: opts('tumble') },
      { id: 'natural', label: 'Square with lines (drying)', type: 'select', value: NONE, options: opts('natural') },
      { id: 'iron', label: 'Iron', type: 'select', value: 'i2', options: opts('iron') },
      { id: 'pro', label: 'Circle (dry cleaning)', type: 'select', value: NONE, options: opts('pro') },
      { id: 'q', label: 'Search all symbols (for example "two dots" or "shade")', type: 'text', value: '', wide: true }
    ],
    compute(v) {
      const picked = [];
      for (const g of Object.keys(GROUPS)) {
        const key = String(v[g] === undefined ? NONE : v[g]);
        if (key === NONE) continue;
        picked.push({ g, entry: L.choice(GROUPS[g].list, key, `${GROUPS[g].title.toLowerCase()} symbol`) });
      }
      const q = String(v.q || '').trim();
      if (q.length > 60) L.fail('Keep the search under 60 characters.');
      const found = search(q);
      if (q && !found.length) L.fail(`No symbol matches "${q}". Try a shorter word, like "dot", "triangle", "iron" or "shade".`);
      const summary = picked.length ? picked.map(p => p.entry[2]).join(', ') : '';
      const items = picked.length
        ? [{ label: 'In short', value: summary.charAt(0).toUpperCase() + summary.slice(1) + '.' }].concat(picked.map(p => ({ label: `${GROUPS[p.g].title}: ${p.entry[0].toLowerCase()}`, value: p.entry[1] })))
        : [{ label: 'In short', value: 'Pick the symbols you see on the label above.' }];
      const warn = [];
      if (v.wash === 'nowash' && v.pro === 'no') warn.push('The label says do not wash and do not dry clean: ask a specialist cleaner, or spot-clean only.');
      if (v.tumble && v.tumble !== NONE && v.tumble !== 'no' && v.natural === 'flat') warn.push('Tumble drying and "dry flat" both appear: dry flat is the gentler choice.');
      return {
        items,
        table: { caption: q ? `Symbols matching "${q}" (${found.length})` : `All ${found.length} symbols`, columns: ['Group', 'Symbol', 'Meaning'], rows: found },
        note: (warn.length ? warn.join(' ') + ' ' : '') + 'Symbols are described in words. Labels follow ISO 3758 (Europe, Asia) or ASTM D5489 (USA); dots mean the same in both: more dots, more heat. When unsure, wash cooler and gentler.'
      };
    }
  };
  return { meta, spec, GROUPS, search };
});
