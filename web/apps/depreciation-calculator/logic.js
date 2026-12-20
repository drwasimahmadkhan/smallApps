(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'depreciation-calculator',
    name: 'Depreciation Calculator',
    tagline: 'Straight-line and declining balance depreciation schedules',
    features: ['Straight-line', 'Double (200%) and 150% declining balance, switching to straight-line so the asset ends at its salvage value',
      'Written-down value at a fixed % a year', 'Year-by-year schedule with CSV export']
  };

  // L.num also reads 0x/0b forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  const METHODS = {
    sl: 'Straight-line',
    ddb: 'Double declining balance (200%)',
    db150: '150% declining balance',
    wdv: 'Written-down value at a fixed %'
  };

  /** Year-by-year schedule. Depreciation never takes the value below salvage. */
  function schedule(cost, salvage, life, method, wdvPct) {
    const rows = [];
    let bv = cost;
    const rate = Math.min(1, method === 'ddb' ? 2 / life : method === 'db150' ? 1.5 / life : method === 'wdv' ? wdvPct / 100 : 1 / life);
    let switched = 0;
    for (let y = 1; y <= life; y++) {
      const room = Math.max(0, bv - salvage);
      let d, how;
      if (method === 'sl') { d = (cost - salvage) / life; how = 'straight-line'; }
      else if (method === 'wdv') { d = bv * rate; how = L.fmtSmart(rate * 100, 4) + '% of value'; }
      else {
        // Switch to straight-line on what is left when it gives more (as Excel VDB does).
        const db = bv * rate, sl = room / (life - y + 1);
        if (sl > db + 1e-9) { d = sl; how = 'straight-line on the rest'; if (!switched) switched = y; }
        else { d = db; how = L.fmtSmart(rate * 100, 4) + '% of value'; }
      }
      if (d > room - 1e-6) { if (d > room + 1e-6) how = 'limited to salvage value'; d = room; }
      const open = bv;
      bv -= d;
      rows.push({ year: y, open, dep: d, acc: cost - bv, close: bv, how });
    }
    return { rows, rate, switched };
  }

  const spec = {
    inputs: [
      { id: 'cost', label: 'Asset cost', type: 'number', value: '100,000' },
      { id: 'salvage', label: 'Salvage (scrap) value at the end', type: 'number', value: '10,000' },
      { id: 'life', label: 'Useful life (years)', type: 'number', value: '5' },
      { id: 'method', label: 'Method', type: 'select', value: 'ddb', options: Object.keys(METHODS).map(k => ({ value: k, label: METHODS[k] })) },
      { id: 'wdv', label: 'Fixed rate % a year (written-down value only)', type: 'number', value: '15' }
    ],
    compute(v) {
      const cost = num(v.cost, 'Asset cost', { positive: true, max: 1e13 });
      const salvage = String(v.salvage === undefined ? '' : v.salvage).trim() === '' ? 0 : num(v.salvage, 'Salvage value', { min: 0 });
      if (salvage >= cost) L.fail('The salvage value must be less than the cost.');
      const life = num(v.life, 'Useful life', { integer: true, min: 1, max: 100 });
      if (!METHODS[v.method]) L.fail('Choose a depreciation method.');
      const wdv = v.method === 'wdv' ? num(v.wdv, 'Fixed rate', { positive: true, max: 100 }) : 0;
      const s = schedule(cost, salvage, life, v.method, wdv);
      const last = s.rows[s.rows.length - 1];
      const total = last.acc;
      const items = [
        { label: 'Year 1 depreciation', value: L.fmt(s.rows[0].dep) },
        { label: `Total over ${life} year${life > 1 ? 's' : ''}`, value: L.fmt(total) },
        { label: 'Book value at the end', value: L.fmt(last.close) },
        { label: 'Rate', value: v.method === 'sl' ? L.fmt(100 / life) + '% of (cost − salvage) a year' : L.fmt(s.rate * 100) + '% of book value a year' }
      ];
      let note = '';
      if (v.method === 'wdv' && last.close - salvage > 0.005) note = `At ${L.fmtSmart(wdv, 4)}% a year the asset is not written down to its salvage value in ${life} years; ${L.fmt(last.close - salvage)} is left. A fixed-rate method keeps going until the asset is sold or scrapped.`;
      else if (v.method === 'ddb' || v.method === 'db150') {
        note = 'Declining balance charges more in early years. ' + (s.switched ? `From year ${s.switched} the straight-line amount on what is left is larger, so the schedule switches to it.` : '');
      }
      note += ' Full-year depreciation in each year; tax rules (initial allowances, half-year rules) differ by country.';
      return {
        items,
        table: { caption: METHODS[v.method], columns: ['Year', 'Opening value', 'Depreciation', 'Accumulated', 'Closing value', 'Worked out as'],
          rows: s.rows.map(r => [r.year, L.fmt(r.open), L.fmt(r.dep), L.fmt(r.acc), L.fmt(r.close), r.how]) },
        note: note.trim()
      };
    }
  };
  return { meta, spec, schedule };
});
