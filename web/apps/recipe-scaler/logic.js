(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'recipe-scaler', name: 'Recipe Scaler', tagline: 'Scale recipe quantities for servings',
    features: ['Paste the ingredient list as it is: 2 cups flour, 1 1/2 kg chicken, ½ tsp salt, 2-3 green chillies', 'Scales whole numbers, decimals, fractions, mixed numbers and ranges',
      'Kitchen-friendly fractions (halves, thirds, quarters, eighths) for cups and spoons, decimals for grams and millilitres', 'Lines with no amount, like "salt to taste", are kept as they are'] };

  const UNI = { '½': 1 / 2, '⅓': 1 / 3, '⅔': 2 / 3, '¼': 1 / 4, '¾': 3 / 4, '⅛': 1 / 8, '⅜': 3 / 8, '⅝': 5 / 8, '⅞': 7 / 8, '⅕': 1 / 5 };
  const UNI_CLASS = Object.keys(UNI).join('');
  const INT = '\\d{1,3}(?:,\\d{3})+|\\d+';
  // One amount: "1 1/2", "1½", "1/2", "½", "1.5" or "3".
  const AMOUNT = `(?:(?:${INT})\\s*[${UNI_CLASS}]|(?:${INT})\\s+\\d+\\/\\d+|\\d+\\/\\d+|[${UNI_CLASS}]|(?:${INT})(?:\\.\\d+)?|\\.\\d+)`;
  const LINE = new RegExp(`^(\\s*(?:[-•*]\\s*)?)(${AMOUNT})(?:(\\s*(?:-|–|to)\\s*)(${AMOUNT}))?(?=\\s|\\(|$|(?:g|gm|kg|mg|ml|l|ltr|oz|lb|lbs|tsp|tbsp|cups?)\\b)(.*)$`);
  const METRIC = /^\s*(g|gm|gms|grams?|kg|kgs|kilograms?|mg|ml|millilit(?:er|re)s?|l|lit(?:er|re)s?|ltr)\b/i;

  /** Value of one amount string, refusing a zero denominator. */
  function amount(s, n) {
    const t = s.trim();
    let m = new RegExp(`^(${INT})\\s*([${UNI_CLASS}])$`).exec(t);
    if (m) return L.num(m[1], `Line ${n}`) + UNI[m[2]];
    m = new RegExp(`^(?:(${INT})\\s+)?(\\d+)\\/(\\d+)$`).exec(t);
    if (m) {
      if (+m[3] === 0) L.fail(`Line ${n}: ${t} is not a quantity (division by zero).`);
      return (m[1] ? L.num(m[1], `Line ${n}`) : 0) + +m[2] / +m[3];
    }
    if (L.hasOwn(UNI, t)) return UNI[t];
    return L.num(t, `the amount on line ${n}`);
  }

  /** Nearest kitchen fraction (halves, thirds, quarters, eighths) as "2 1/4". */
  function fraction(x) {
    if (x > 0 && x < 1 / 16) return L.fmtSmart(x, 3);
    let whole = Math.floor(x + 1e-9), frac = x - whole, best = [0, 1, frac];
    for (const d of [2, 3, 4, 8]) {
      const k = Math.round(frac * d), err = Math.abs(frac - k / d);
      if (err < best[2] - 1e-9) best = [k, d, err];
    }
    let [k, d] = best;
    if (best[2] > 0.05 * x) return L.fmtSmart(x, 2); // no kitchen fraction within 5%: show the decimal instead
    if (k === d) { whole++; k = 0; }
    if (k === 0) return String(whole);
    return (whole ? whole + ' ' : '') + k + '/' + d;
  }

  function scaleLine(line, factor, mode, n) {
    const m = LINE.exec(line);
    if (!m) return { text: line, scaled: false };
    const rest = m[5];
    const metric = METRIC.test(rest);
    const show = x => mode === 'decimal' || metric ? L.fmtSmart(x, metric && x >= 10 ? 0 : 2) : fraction(x);
    const a = amount(m[2], n) * factor;
    const b = m[4] ? amount(m[4], n) * factor : null;
    return { text: m[1] + show(a) + (b === null ? '' : m[3] + show(b)) + rest, scaled: true };
  }

  const spec = {
    inputs: [
      { id: 'from', label: 'Recipe serves', type: 'number', value: '4' },
      { id: 'to', label: 'I want to serve', type: 'number', value: '6' },
      { id: 'mode', label: 'Show amounts as', type: 'select', value: 'fraction', options: [{ value: 'fraction', label: 'Kitchen fractions (grams and ml as decimals)' }, { value: 'decimal', label: 'Decimals' }] },
      { id: 'text', label: 'Ingredients (one per line)', type: 'textarea', rows: 9, wide: true,
        value: '1 1/2 kg chicken\n250 g yoghurt\n2 cups rice\n½ tsp salt\n3 eggs\n2-3 green chillies\n⅓ cup oil\nSalt to taste' }
    ],
    compute(v) {
      const from = L.num(v.from, 'Recipe serves', { positive: true, max: 1000 });
      const to = L.num(v.to, 'Servings wanted', { positive: true, max: 1000 });
      const mode = L.choice({ fraction: 'fraction', decimal: 'decimal' }, v.mode, 'display');
      const lines = L.lines(v.text).map(s => s.replace(/\s+$/, ''));
      while (lines.length && !lines[lines.length - 1]) lines.pop();
      if (!lines.some(Boolean)) L.fail('Paste the ingredient list, one ingredient per line.');
      if (lines.length > 300) L.fail('Paste at most 300 lines.');
      const factor = to / from;
      const out = lines.map((l, i) => l ? scaleLine(l, factor, mode, i + 1) : { text: '', scaled: false });
      const scaled = out.filter(o => o.scaled).length;
      return {
        items: [
          { label: 'Scale factor', value: `× ${L.fmtSmart(factor, 3)} (${L.fmtSmart(from, 2)} → ${L.fmtSmart(to, 2)} servings)`, highlight: true },
          { label: 'Lines scaled', value: String(scaled) },
          { label: 'Lines kept as written', value: String(lines.filter(Boolean).length - scaled) }
        ],
        text: out.map(o => o.text).join('\n'),
        table: { caption: 'Before and after', columns: ['Original', 'Scaled'], rows: lines.map((l, i) => [l, out[i].text]).filter(r => r[0]) },
        note: 'Spices, salt and baking powder often need less than a straight scale-up: add to taste. Cooking times change less than amounts, so check as you go. Round eggs to whole ones.'
      };
    }
  };
  return { meta, spec, scaleLine, fraction, amount };
});
