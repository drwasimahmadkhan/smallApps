(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'shoe-size-converter', name: 'Shoe Size Converter', tagline: 'US, UK, EU and PK shoe sizes',
    features: ['Adult men\'s and women\'s sizes', 'UK, US, EU (Paris point) and Pakistani shop sizes', 'From your foot length in cm', 'A chart of the sizes either side'] };

  // Standard shoe-last formulas: UK = 3 x last length (inches) - 25 (barleycorn scale);
  // EU = 1.5 x last length (cm) (Paris points of 2/3 cm). US men = UK + 1, US women = UK + 2 (usual retail charts).
  // The foot is about 2/3 inch (2 barleycorns) shorter than the last.
  const SYSTEMS = {
    uk: { label: 'UK', toUK: (x) => x },
    pk: { label: 'Pakistan shop size (UK numbering)', toUK: (x) => x },
    us: { label: 'US', toUK: (x, women) => x - (women ? 2 : 1) },
    eu: { label: 'EU', toUK: (x) => x / 1.27 - 25 },
    cm: { label: 'Foot length (cm, heel to longest toe)', toUK: (x) => x / 2.54 * 3 - 23 }
  };
  const half = x => Math.round(x * 2) / 2;
  /** Every size for one exact UK size. */
  function fromUK(uk, women) {
    return { uk, us: uk + (women ? 2 : 1), eu: 1.27 * (uk + 25), cm: (uk + 23) / 3 * 2.54 };
  }
  function convert(value, from, women) {
    const s = L.choice(SYSTEMS, from, 'size system');
    return fromUK(s.toUK(value, women), women);
  }
  const sz = x => L.fmtSmart(half(x), 1);

  const spec = {
    inputs: [
      { id: 'size', label: 'Size', type: 'number', value: '8' },
      { id: 'from', label: 'Size system', type: 'select', value: 'uk', options: Object.keys(SYSTEMS).map(k => ({ value: k, label: SYSTEMS[k].label })) },
      { id: 'who', label: 'Shoes for', type: 'select', value: 'men', options: [{ value: 'men', label: 'Men' }, { value: 'women', label: 'Women' }] }
    ],
    compute(v) {
      const women = L.choice({ men: false, women: true }, v.who, 'men or women');
      const x = L.num(v.size, v.from === 'cm' ? 'Foot length' : 'Size', { positive: true, max: 100 });
      const r = convert(x, v.from, women);
      if (r.uk < 0.5 || r.uk > 16) L.fail('That is outside adult sizes (about UK 1 to 15, EU 33 to 52, foot 20 to 33 cm). Children\'s sizes use a different scale.');
      const ukR = half(r.uk);
      const rows = [];
      for (let k = -2; k <= 2; k++) {
        const u = ukR + k;
        if (u < 1 || u > 15.5) continue;
        const s = fromUK(u, women);
        rows.push([sz(s.uk), sz(s.us), sz(s.eu), L.fmt(s.cm, 1)]);
      }
      return {
        items: [
          { label: 'UK', value: sz(r.uk), highlight: true },
          { label: women ? 'US (women)' : 'US (men)', value: sz(r.us) },
          { label: 'EU', value: sz(r.eu) },
          { label: 'Pakistan shop size', value: women ? `UK ${sz(r.uk)} or EU ${L.fmtSmart(Math.round(r.eu), 0)} (brands differ)` : `${sz(r.uk)} (UK numbering)` },
          { label: 'Foot length', value: L.fmt(r.cm, 1) + ' cm' }
        ],
        table: { caption: (women ? 'Women' : 'Men') + ': sizes either side', columns: ['UK / PK', women ? 'US women' : 'US men', 'EU', 'Foot (cm)'], rows },
        note: 'Sizes are rounded to the nearest half size. Most Pakistani brands number men\'s shoes in UK sizes; women\'s brands use UK or EU sizes. Brands fit differently, so if your foot is between sizes, try the larger one.'
      };
    }
  };
  return { meta, spec, convert, fromUK };
});
