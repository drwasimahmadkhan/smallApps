(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'land-area-calculator-marla-kanal', name: 'Land Area Calculator (Marla/Kanal)', tagline: 'Plot size and area in marla, kanal and acres',
    features: ['Marla size of 225, 250 or 272.25 sq ft', 'Kanal, acre, murabba, square yard, square metre', 'Plot size from length and width', 'All units at once'] };
  // Sizes in square feet. A kanal is always 20 marla; an acre is 8 kanal in the revenue system.
  function units(marlaSqft) {
    const m = marlaSqft;
    return [
      { id: 'sqft', label: 'Square feet', factor: 1 }, { id: 'sqyd', label: 'Square yards (gaz)', factor: 9 }, { id: 'sqm', label: 'Square metres', factor: 10.763910416709722 },
      { id: 'sarsai', label: 'Sarsai', factor: m / 9 }, { id: 'marla', label: 'Marla', factor: m }, { id: 'kanal', label: 'Kanal', factor: m * 20 },
      { id: 'acre_rev', label: 'Acre (8 kanal, revenue)', factor: m * 160 }, { id: 'murabba', label: 'Murabba (25 revenue acres)', factor: m * 160 * 25 },
      { id: 'acre', label: 'Acre (international, 43,560 sq ft)', factor: 43560 }, { id: 'hectare', label: 'Hectare', factor: 107639.10416709722 }];
  }
  const MARLA_SIZES = ['225', '250', '272.25'];
  const PLOT_UNITS = { ft: 1, yd: 9, m: 10.763910416709722 }; // square of one unit, in sq ft
  /** Area in marla as "K kanal M marla S sarsai" (9 sarsai = 1 marla), sarsai to one decimal. */
  function kanalMarlaSarsai(marla) {
    const sarsai = Math.round(marla * 9 * 10) / 10;
    const k = Math.floor(sarsai / 180), m = Math.floor((sarsai - k * 180) / 9);
    const s = Math.round((sarsai - k * 180 - m * 9) * 10) / 10;
    return k.toLocaleString('en-US') + ' kanal ' + m + ' marla ' + L.fmtSmart(s, 1) + ' sarsai';
  }
  const spec = {
    inputs: [
      { id: 'mode', label: 'Enter', type: 'select', value: 'area', options: [{ value: 'area', label: 'An area' }, { value: 'plot', label: 'Plot length and width' }] },
      { id: 'value', label: 'Area', type: 'number', value: '10' },
      { id: 'from', label: 'Unit', type: 'select', value: 'marla', options: units(225).map(u => ({ value: u.id, label: u.label })) },
      { id: 'len', label: 'Length', type: 'number', value: '35' },
      { id: 'wid', label: 'Width', type: 'number', value: '70' },
      { id: 'plotUnit', label: 'Plot sides measured in', type: 'select', value: 'ft', options: [{ value: 'ft', label: 'Feet' }, { value: 'yd', label: 'Yards (gaz)' }, { value: 'm', label: 'Metres' }] },
      { id: 'marla', label: 'Marla size', type: 'select', value: '225', options: [{ value: '225', label: '225 sq ft (standard, most housing schemes)' }, { value: '250', label: '250 sq ft (some schemes, e.g. older DHA)' }, { value: '272.25', label: '272.25 sq ft (revenue record, 30.25 sq yd)' }] }
    ],
    compute(v) {
      const size = v.marla === undefined || v.marla === '' ? '225' : String(v.marla);
      if (!MARLA_SIZES.includes(size)) L.fail('Choose a marla size.');
      const m = Number(size), U = units(m);
      let x = 0, from = v.from;
      if (v.mode === 'plot') {
        const pu = v.plotUnit || 'ft';
        if (!PLOT_UNITS[pu]) L.fail('Choose feet, yards or metres for the plot sides.');
        x = L.num(v.len, 'Length', { min: 0.1, max: 1e6 }) * L.num(v.wid, 'Width', { min: 0.1, max: 1e6 }) * PLOT_UNITS[pu]; from = 'sqft';
      } else if (v.mode === 'area' || v.mode === undefined) x = L.num(v.value, 'Area', { min: 0, max: 1e12 });
      else L.fail('Choose whether to enter an area or a plot size.');
      const rows = L.convertUnits(U, x, from), get = id => rows.find(r => r.id === id).value;
      return {
        items: [{ label: 'Marla', value: L.fmtSmart(get('marla'), 4), highlight: true }, { label: 'Kanal, marla, sarsai', value: kanalMarlaSarsai(get('marla')) },
          { label: 'Kanal', value: L.fmtSmart(get('kanal'), 4) }, { label: 'Square feet', value: L.fmtSmart(get('sqft'), 2) }, { label: 'Square yards (gaz)', value: L.fmtSmart(get('sqyd'), 2) }, { label: 'Square metres', value: L.fmtSmart(get('sqm'), 2) }],
        table: { caption: `All units (1 marla = ${L.fmtSmart(m)} sq ft)`, columns: ['Unit', 'Value'], rows: rows.map(r => [r.label, L.fmtSmart(r.value, Math.abs(r.value) < 0.001 && r.value !== 0 ? 9 : Math.abs(r.value) < 1 ? 6 : 4)]) },
        note: 'Marla size differs between housing schemes and the revenue record. Check the size used in your plot\'s papers before you buy or sell.'
      };
    }
  };
  return { meta, spec, units, kanalMarlaSarsai };
});
