(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'clothing-size-converter', name: 'Clothing Size Converter', tagline: 'International clothing sizes',
    features: ['Women\'s tops and dresses: US, UK, EU, France, Italy, Australia, Japan and letter sizes',
      'Men\'s shirts (collar), suits and jackets (chest) and trousers (waist)',
      'Letter sizes (S, M, L) show every number size they cover',
      'Men: find your size from a tape measurement in cm', 'The whole chart with your size marked'] };

  const SYS = {
    US: 'US', UK: 'UK', EU: 'EU (Germany and most of Europe)', FR: 'France, Spain, Belgium', IT: 'Italy',
    AU: 'Australia / NZ', JP: 'Japan', INT: 'Letter (XS to XXL)'
  };

  // Women: the usual retail chart. US = UK - 4, EU (DE) = UK + 26, FR = UK + 28, IT = UK + 32, AU = UK, JP = US + 5.
  const LETTER_W = ['XS', 'XS', 'S', 'S', 'M', 'M', 'L', 'L', 'XL', 'XL', 'XXL'];
  const women = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20].map((us, i) => ({
    US: us, UK: us + 4, EU: us + 30, FR: us + 32, IT: us + 36, AU: us + 4, JP: us + 5, INT: LETTER_W[i] }));
  // Men's shirts: the collar size is the neck in inches (US and UK); EU is the same neck in whole cm.
  const shirtLetters = ['S', 'S', 'M', 'M', 'L', 'L', 'XL', 'XL', 'XXL', 'XXL'];
  const shirts = [14, 14.5, 15, 15.5, 16, 16.5, 17, 17.5, 18, 18.5].map((n, i) => ({ US: n, UK: n, EU: Math.round(n * 2.54), INT: shirtLetters[i] }));
  // Men's suits and jackets: chest in inches (US, UK); EU, FR and IT number = chest + 10.
  const suitLetters = ['S', 'S', 'M', 'M', 'L', 'L', 'XL', 'XL', 'XXL'];
  const suits = [34, 36, 38, 40, 42, 44, 46, 48, 50].map((n, i) => ({ US: n, UK: n, EU: n + 10, FR: n + 10, IT: n + 10, INT: suitLetters[i] }));
  // Men's trousers: waist in inches (US, UK, jeans W size); EU = waist + 16.
  const trouserLetters = ['S', 'S', 'M', 'M', 'L', 'L', 'XL', 'XL', 'XXL'];
  const trousers = [28, 30, 32, 34, 36, 38, 40, 42, 44].map((n, i) => ({ US: n, UK: n, EU: n + 16, FR: n + 16, IT: n + 16, INT: trouserLetters[i] }));

  const CATS = {
    women: { label: 'Women: tops, dresses, coats', systems: ['US', 'UK', 'EU', 'FR', 'IT', 'AU', 'JP', 'INT'], rows: women },
    shirts: { label: 'Men: shirts (collar size)', systems: ['US', 'UK', 'EU', 'INT'], rows: shirts, measure: 'neck', step: 0.5 },
    suits: { label: 'Men: suits and jackets (chest)', systems: ['US', 'UK', 'EU', 'FR', 'IT', 'INT'], rows: suits, measure: 'chest', step: 2 },
    trousers: { label: 'Men: trousers and jeans (waist)', systems: ['US', 'UK', 'EU', 'FR', 'IT', 'INT'], rows: trousers, measure: 'waist', step: 2 }
  };
  const ALIAS = { '2XL': 'XXL', XXXL: '3XL', SMALL: 'S', MEDIUM: 'M', LARGE: 'L', 'X-LARGE': 'XL', 'EXTRA LARGE': 'XL', 'X-SMALL': 'XS', 'EXTRA SMALL': 'XS' };

  function show(x) { return typeof x === 'number' ? L.fmtSmart(x, 1) : x; }

  /** Rows of the chart whose size in system `from` matches the typed size. */
  function lookup(catKey, from, size) {
    const cat = L.choice(CATS, catKey, 'clothing type');
    L.choice(SYS, from, 'size system');
    if (cat.systems.indexOf(from) === -1) {
      L.fail(`${cat.label} have no ${SYS[from]} sizes. Choose ${cat.systems.map(s => SYS[s]).join(', ')}.`);
    }
    let s = String(size === undefined || size === null ? '' : size).trim().toUpperCase().replace(/\s*½$/, '.5');
    if (!s) L.fail('Enter a size, like 10, 15.5 or M.');
    s = L.own(ALIAS, s, s);
    const valid = cat.rows.map(r => r[from]).filter((x, i, a) => a.indexOf(x) === i);
    let rows;
    if (from === 'INT') {
      if (!/^[A-Z0-9-]+$/.test(s)) L.fail('Enter a letter size such as XS, S, M, L, XL or XXL.');
      rows = cat.rows.filter(r => r.INT === s);
    } else {
      const n = L.num(s.replace(/\s/g, ''), 'the size', { min: 0, max: 200 });
      rows = cat.rows.filter(r => r[from] === n);
    }
    if (!rows.length) L.fail(`${size} is not a ${SYS[from]} size in this chart (${cat.label.toLowerCase()}). Sizes: ${valid.map(show).join(', ')}.`);
    return rows;
  }

  /** A man's size from a tape measurement: the next chart size up (clothes are cut to the body size or a little above). */
  function fromMeasure(catKey, cm) {
    const cat = L.choice(CATS, catKey, 'clothing type');
    if (!cat.measure) return null;
    const inches = cm / 2.54;
    const size = Math.ceil(inches / cat.step - 1e-9) * cat.step;
    const row = cat.rows.find(r => r.US === size);
    if (!row) {
      const lo = cat.rows[0].US, hi = cat.rows[cat.rows.length - 1].US;
      L.fail(`A ${cat.measure} of ${L.fmtSmart(cm, 1)} cm (${L.fmt(inches, 1)} in) is outside this chart, which runs from ${show(lo)} to ${show(hi)} inches.`);
    }
    return { inches, row };
  }

  function range(vals) {
    const u = vals.filter((x, i, a) => a.indexOf(x) === i);
    return u.length === 1 ? show(u[0]) : `${show(u[0])} to ${show(u[u.length - 1])}`;
  }

  const spec = {
    inputs: [
      { id: 'cat', label: 'Clothing', type: 'select', value: 'women', options: Object.keys(CATS).map(k => ({ value: k, label: CATS[k].label })) },
      { id: 'from', label: 'Your size is in', type: 'select', value: 'UK', options: Object.keys(SYS).map(k => ({ value: k, label: SYS[k] })) },
      { id: 'size', label: 'Size', type: 'text', value: '12', placeholder: 'e.g. 12, 15.5 or M' },
      { id: 'measure', label: 'Or, for men: neck, chest or waist in cm (optional)', type: 'number', value: '',
        help: 'Shirts use the neck, suits the chest, trousers the waist. Measure over a thin shirt with the tape snug, not tight.' }
    ],
    compute(v) {
      const catKey = v.cat;
      const cat = L.choice(CATS, catKey, 'clothing type');
      const measureText = String(v.measure === undefined || v.measure === null ? '' : v.measure).trim();
      const items = [];
      let rows, note = 'A typical retail chart: brands and countries cut differently, so check the brand\'s own chart when you can. ' +
        'Pakistani brands mostly use letter sizes (S, M, L) or UK numbers.';
      if (measureText) {
        if (!cat.measure) L.fail('A measurement can be converted only for men\'s shirts, suits and trousers, where the size is the body measurement itself. For women\'s clothes, clear the measurement and enter a size; brands\' bust charts differ too much to guess.');
        const cm = L.num(measureText, 'the measurement in cm', { positive: true, max: 300 });
        const m = fromMeasure(catKey, cm);
        rows = [m.row];
        items.push({ label: `Your ${cat.measure}`, value: `${L.fmt(cm, 1)} cm = ${L.fmt(m.inches, 2)} in, so size ${show(m.row.US)} (the next size up)`, highlight: true });
      } else {
        rows = lookup(catKey, v.from, v.size);
      }
      for (const s of cat.systems) {
        if (!measureText && s === v.from) continue;
        if (s === 'UK' && cat.systems.indexOf('US') !== -1 && cat !== CATS.women) continue; // men: UK = US
        const label = cat !== CATS.women && s === 'US' ? 'US / UK' : SYS[s];
        items.push({ label, value: range(rows.map(r => r[s])) });
      }
      if (rows.length > 1) note = `${String(v.size).toUpperCase()} covers ${rows.length} number sizes, so try both. ` + note;
      const shown = cat.systems.filter(s => !(s === 'UK' && cat !== CATS.women));
      return {
        items,
        table: {
          caption: cat.label,
          columns: shown.map(s => (cat !== CATS.women && s === 'US' ? 'US / UK' : s === 'INT' ? 'Letter' : s)).concat(['']),
          rows: cat.rows.map(r => shown.map(s => show(r[s])).concat([rows.indexOf(r) !== -1 ? '◀ yours' : '']))
        },
        note
      };
    }
  };
  return { meta, spec, lookup, fromMeasure, CATS };
});
