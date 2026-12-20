(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'gold-price-calculator', name: 'Gold Price Calculator', tagline: 'Price of gold by weight, karat and rate per tola or gram',
    features: ['Weight in tola, masha, ratti, grams or troy ounces', 'Rate per tola, per 10 grams, per gram or per ounce of 24K gold', 'Any karat from 10K to 24K: pure gold content and value', 'Making charges (banwai) as a percent, per gram, per tola or a fixed amount', 'Value of the same weight in every common karat']
  };

  // Grams in each unit. 1 tola = 180 grains = 11.6638038 g; 12 masha = 1 tola; 8 ratti = 1 masha.
  const TOLA_G = 11.6638038;
  const UNITS = {
    tola: { label: 'Tola', g: TOLA_G },
    masha: { label: 'Masha', g: TOLA_G / 12 },
    ratti: { label: 'Ratti', g: TOLA_G / 96 },
    gram: { label: 'Gram', g: 1 },
    ozt: { label: 'Troy ounce', g: 31.1034768 }
  };
  const RATE_BASIS = {
    tola: { label: 'per tola', g: TOLA_G },
    g10: { label: 'per 10 grams', g: 10 },
    gram: { label: 'per gram', g: 1 },
    ozt: { label: 'per troy ounce', g: 31.1034768 }
  };
  const KARATS = ['24', '22', '21', '20', '18', '14', '12', '10'];

  /** Accept plain decimals ("1,234.5") only; refuse 0x/0b/0o forms and words. */
  function dec(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !/^[-+]?(\d[\d,]*\.?\d*|\.\d+)$/.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, opts);
  }

  /**
   * Price of gold. weightG in grams, karat 1..24, rate24PerGram = price of one
   * gram of 24K. Making charge depends on its basis.
   */
  function price(weightG, karat, rate24PerGram, making, makingBasis) {
    const purity = karat / 24;
    const pureG = weightG * purity;
    const goldValue = pureG * rate24PerGram;
    let charge = 0;
    if (makingBasis === 'pct') charge = goldValue * making / 100;
    else if (makingBasis === 'gram') charge = weightG * making;
    else if (makingBasis === 'tola') charge = weightG / TOLA_G * making;
    else if (makingBasis === 'fixed') charge = making;
    return { purity, pureG, goldValue, charge, total: goldValue + charge };
  }

  /** Grams as "T tola M masha R ratti" (ratti to one decimal). */
  function tolaMashaRatti(g) {
    const ratti = Math.round(g / UNITS.ratti.g * 10) / 10;
    const t = Math.floor(ratti / 96), m = Math.floor((ratti - t * 96) / 8);
    const r = Math.round((ratti - t * 96 - m * 8) * 10) / 10;
    return `${t.toLocaleString('en-US')} tola ${m} masha ${L.fmtSmart(r, 1)} ratti`;
  }

  const spec = {
    inputs: [
      { id: 'weight', label: 'Weight', type: 'number', value: '2' },
      { id: 'unit', label: 'Weight unit', type: 'select', value: 'tola', options: Object.keys(UNITS).map(k => ({ value: k, label: UNITS[k].label })) },
      { id: 'karat', label: 'Karat', type: 'select', value: '22', options: KARATS.map(k => ({ value: k, label: `${k}K (${L.fmt(Number(k) / 24 * 100, 1)}% pure)` })) },
      { id: 'rate', label: 'Rate of 24K gold', type: 'number', value: '250,000', help: 'Example rate only. Enter today\'s 24K rate from your jeweller or the Sarafa association.' },
      { id: 'rateBasis', label: 'Rate is', type: 'select', value: 'tola', options: Object.keys(RATE_BASIS).map(k => ({ value: k, label: RATE_BASIS[k].label })) },
      { id: 'making', label: 'Making charges (banwai)', type: 'number', value: '10' },
      { id: 'makingBasis', label: 'Making charges are', type: 'select', value: 'pct', options: [
        { value: 'pct', label: '% of gold value' }, { value: 'gram', label: 'Amount per gram' }, { value: 'tola', label: 'Amount per tola' }, { value: 'fixed', label: 'Fixed amount' }, { value: 'none', label: 'None (gold value only)' }] }
    ],
    compute(v) {
      const u = Object.prototype.hasOwnProperty.call(UNITS, v.unit) ? UNITS[v.unit] : null;
      if (!u) L.fail('Choose a weight unit.');
      const rb = Object.prototype.hasOwnProperty.call(RATE_BASIS, v.rateBasis) ? RATE_BASIS[v.rateBasis] : null;
      if (!rb) L.fail('Choose what the rate is quoted per.');
      if (!KARATS.includes(String(v.karat))) L.fail('Choose a karat.');
      const karat = Number(v.karat);
      const w = dec(v.weight, 'Weight', { positive: true, max: 1e6 });
      const weightG = w * u.g;
      if (weightG > 1e7) L.fail('Weight is too large. Enter at most 10,000 kg.');
      const rate = dec(v.rate, 'Rate', { positive: true, max: 1e10 });
      const basis = ['pct', 'gram', 'tola', 'fixed', 'none'].includes(v.makingBasis) ? v.makingBasis : L.fail('Choose how making charges are given.');
      const making = basis === 'none' ? 0 : dec(v.making, 'Making charges', { min: 0, max: basis === 'pct' ? 100 : 1e12 });
      const perGram = rate / rb.g;
      const p = price(weightG, karat, perGram, making, basis);
      return {
        items: [
          { label: 'Total price', value: L.fmt(p.total) },
          { label: `Gold value (${karat}K)`, value: L.fmt(p.goldValue) },
          { label: 'Making charges', value: L.fmt(p.charge) },
          { label: 'Weight', value: `${L.fmtSmart(weightG, 3)} g = ${tolaMashaRatti(weightG)}` },
          { label: 'Pure gold in it', value: `${L.fmtSmart(p.pureG, 3)} g (${L.fmt(p.purity * 100, 2)}%)` },
          { label: `${karat}K rate`, value: `${L.fmt(perGram * p.purity * TOLA_G)} per tola, ${L.fmt(perGram * p.purity * 10)} per 10 g, ${L.fmt(perGram * p.purity)} per gram` }
        ],
        table: {
          caption: `Gold value of ${L.fmtSmart(weightG, 3)} g in each karat (without making charges)`,
          columns: ['Karat', 'Purity', 'Rate per tola', 'Rate per 10 g', 'Value'],
          rows: KARATS.map(k => { const q = Number(k) / 24; return [`${k}K`, L.fmt(q * 100, 2) + '%', L.fmt(perGram * q * TOLA_G), L.fmt(perGram * q * 10), L.fmt(weightG * q * perGram)]; })
        },
        note: '1 tola = 11.6638 g = 12 masha = 96 ratti. Karat value assumes the jeweller prices by purity (karat ÷ 24). When selling, jewellers often deduct for impurity (khot) and do not pay making charges.'
      };
    }
  };
  return { meta, spec, price, tolaMashaRatti, UNITS, TOLA_G };
});
