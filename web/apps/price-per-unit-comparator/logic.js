(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'price-per-unit-comparator',
    name: 'Price per Unit Comparator',
    tagline: 'Compare pack sizes to find the cheapest per unit',
    features: ['Grams, kilograms, millilitres, litres, pieces and dozens', 'Multi-packs such as 6 × 250 ml',
      'Price per kg, litre or piece and per 100 g or 100 ml', 'How much dearer each option is than the cheapest']
  };

  // L.num also reads 0x/0b forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  // factor = how many base units one unit is. Base: kg, litre, piece.
  const UNITS = {
    g: { kind: 'weight', factor: 0.001, label: 'g' }, kg: { kind: 'weight', factor: 1, label: 'kg' },
    ml: { kind: 'volume', factor: 0.001, label: 'ml' }, l: { kind: 'volume', factor: 1, label: 'litre' },
    pcs: { kind: 'count', factor: 1, label: 'pieces' }, dozen: { kind: 'count', factor: 12, label: 'dozen' }
  };
  const BASE = { weight: ['kg', '100 g', 0.1], volume: ['litre', '100 ml', 0.1], count: ['piece', '10 pieces', 10] };

  /** Price per base unit (kg, litre or piece). */
  function perUnit(price, size, unit, packs) {
    const u = UNITS[unit];
    if (!u) L.fail('Choose a unit.');
    return price / (size * packs * u.factor);
  }

  const spec = {
    inputs: [
      { id: 'options', label: 'Options to compare', type: 'rows', rowName: 'option', columns: [
        { id: 'name', label: 'Name', placeholder: 'Brand / size' },
        { id: 'price', label: 'Price', type: 'number' },
        { id: 'size', label: 'Size of one pack', type: 'number' },
        { id: 'unit', label: 'Unit', type: 'select', value: 'g', options: [{ value: 'g', label: 'g' }, { value: 'kg', label: 'kg' }, { value: 'ml', label: 'ml' }, { value: 'l', label: 'litre' }, { value: 'pcs', label: 'pieces' }, { value: 'dozen', label: 'dozen' }] },
        { id: 'packs', label: 'Packs for this price', type: 'number', value: '1' }],
        value: [
          { name: 'Rice 1 kg', price: '450', size: '1', unit: 'kg', packs: '1' },
          { name: 'Rice 500 g', price: '250', size: '500', unit: 'g', packs: '1' },
          { name: 'Rice 5 kg bag', price: '2,100', size: '5', unit: 'kg', packs: '1' }
        ] }
    ],
    compute(v) {
      const rows = (v.options || []).filter(o => !['price', 'size'].every(k => String(o[k] === undefined ? '' : o[k]).trim() === ''));
      if (rows.length < 2) L.fail('Enter at least two options with a price and a size.');
      if (rows.length > 20) L.fail('Compare at most 20 options at a time.');
      const list = rows.map((o, i) => {
        const name = String(o.name || '').trim() || `Option ${i + 1}`;
        const price = num(o.price, `${name} price`, { positive: true, max: 1e10 });
        const size = num(o.size, `${name} size`, { positive: true, max: 1e7 });
        const packs = String(o.packs === undefined ? '' : o.packs).trim() === '' ? 1 : num(o.packs, `${name} packs`, { integer: true, min: 1, max: 10000 });
        const unit = o.unit || 'g';
        if (!UNITS[unit]) L.fail(`${name}: choose a unit.`);
        return { name, price, size, packs, unit, kind: UNITS[unit].kind, per: perUnit(price, size, unit, packs) };
      });
      const kinds = [...new Set(list.map(o => o.kind))];
      if (kinds.length > 1) L.fail('All options must be measured the same way: weight (g, kg), volume (ml, litre) or count (pieces, dozen).');
      const [base, small, smallF] = BASE[kinds[0]];
      const sorted = list.slice().sort((a, b) => a.per - b.per);
      const best = sorted[0], worst = sorted[sorted.length - 1];
      const ties = sorted.filter(o => Math.abs(o.per - best.per) < 1e-9 * best.per);
      const dp = best.per < 1 ? 4 : 2;
      const items = [
        { label: 'Cheapest per ' + base, value: ties.length > 1 ? ties.map(o => o.name).join(' = ') + ` (${L.fmt(best.per, dp)} per ${base})` : `${best.name} (${L.fmt(best.per, dp)} per ${base})`, highlight: true },
        { label: 'Dearest per ' + base, value: `${worst.name} (${L.fmt(worst.per, dp)} per ${base})` },
        { label: `Dearest costs more than cheapest by`, value: L.fmt((worst.per / best.per - 1) * 100, 1) + '%' }
      ];
      for (const o of list) items.push({ label: o.name, value: `${L.fmt(o.per, dp)} per ${base} · ${L.fmt(o.per * smallF, dp)} per ${small}` });
      return {
        items,
        table: { caption: 'Cheapest first', columns: ['Option', 'Total quantity', 'Price', `Per ${base}`, `Per ${small}`, 'More than cheapest'],
          rows: sorted.map(o => [o.name, `${L.fmtSmart(o.size * o.packs, 3)} ${UNITS[o.unit].label}`, L.fmt(o.price), L.fmt(o.per, dp), L.fmt(o.per * smallF, dp),
            o === best || Math.abs(o.per - best.per) < 1e-9 * best.per ? 'cheapest' : '+' + L.fmt((o.per / best.per - 1) * 100, 1) + '%']) },
        bars: sorted.map(o => ({ label: o.name, value: o.per, display: L.fmt(o.per, dp) })),
        note: 'A bigger pack is only cheaper if you will use it all before it spoils or expires.'
      };
    }
  };
  return { meta, spec, perUnit };
});
