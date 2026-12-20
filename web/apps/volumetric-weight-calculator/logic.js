(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'volumetric-weight-calculator', name: 'Volumetric Weight Calculator', tagline: 'Courier dimensional weight',
    features: ['Several box sizes with a quantity each', 'Sizes in centimetres or inches', 'Divisor 5000, 6000 or 4000 cm³ per kg', 'Chargeable weight per box or for the whole shipment, rounded up to 0.5 or 1 kg', 'Volume in cubic metres and weight in pounds too'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();
  const UNITS = { cm: 'Centimetres (cm)', in: 'Inches (in)' };
  const DIVISORS = { 5000: '5000 (DHL, FedEx, UPS international and most express)', 6000: '6000 (many domestic and economy services)', 4000: '4000 (some road freight)' };
  const ROUND = { '0.5': 'Up to the next 0.5 kg', 1: 'Up to the next 1 kg', none: 'Do not round' };
  const COMPARE = { box: 'Each box (actual or volumetric, whichever is higher)', shipment: 'The whole shipment' };
  const CM3_PER_IN3 = 16.387064, LB_PER_KG = 2.20462262;

  function boxes(rows, unit) {
    const list = (rows || []).filter(r => !['name', 'l', 'w', 'h', 'kg', 'qty'].every(k => blank(r[k])));
    if (!list.length) L.fail('Add at least one box.');
    if (list.length > 100) L.fail('Use at most 100 box lines.');
    const maxSide = unit === 'in' ? 200 : 500;
    return list.map((r, i) => {
      const n = `box ${i + 1}`;
      const side = k => L.num(r[k], `${n} ${k === 'l' ? 'length' : k === 'w' ? 'width' : 'height'}`, { positive: true, max: maxSide });
      const l = side('l'), w = side('w'), h = side('h');
      const kg = L.num(r.kg, `${n} actual weight (kg)`, { positive: true, max: 2000 });
      const qty = blank(r.qty) ? 1 : L.num(r.qty, `${n} quantity`, { integer: true, min: 1, max: 1000 });
      const cm3 = l * w * h * (unit === 'in' ? CM3_PER_IN3 : 1);
      return { name: clean(r.name).slice(0, 40) || `Box ${i + 1}`, l, w, h, kg, qty, cm3 };
    });
  }

  function weigh(v) {
    const unit = v.unit;
    L.choice(UNITS, unit, 'unit'); L.choice(DIVISORS, v.divisor, 'divisor'); L.choice(ROUND, v.round, 'rounding'); L.choice(COMPARE, v.compare, 'way to compare');
    const divisor = Number(v.divisor);
    const up = x => v.round === 'none' ? x : Math.ceil(x / Number(v.round) - 1e-9) * Number(v.round);
    const list = boxes(v.boxes, unit).map(b => {
      const vol = b.cm3 / divisor;
      return { ...b, vol, charge: up(Math.max(vol, b.kg)) };
    });
    const totalVol = list.reduce((a, b) => a + b.vol * b.qty, 0);
    const totalKg = list.reduce((a, b) => a + b.kg * b.qty, 0);
    const chargeable = v.compare === 'box' ? list.reduce((a, b) => a + b.charge * b.qty, 0) : up(Math.max(totalVol, totalKg));
    return { list, totalVol, totalKg, chargeable, m3: list.reduce((a, b) => a + b.cm3 * b.qty, 0) / 1e6, pieces: list.reduce((a, b) => a + b.qty, 0) };
  }

  const spec = {
    inputs: [
      { id: 'boxes', label: 'Boxes', type: 'rows', rowName: 'box', wide: true, columns: [
        { id: 'name', label: 'Box', placeholder: 'Carton A' }, { id: 'l', label: 'Length', type: 'number' }, { id: 'w', label: 'Width', type: 'number' },
        { id: 'h', label: 'Height', type: 'number' }, { id: 'kg', label: 'Actual kg (each)', type: 'number' }, { id: 'qty', label: 'How many', type: 'number', value: '1' }],
        value: [{ name: 'Carton A', l: '50', w: '40', h: '30', kg: '8', qty: '2' }, { name: 'Carton B', l: '30', w: '20', h: '15', kg: '3', qty: '1' }] },
      { id: 'unit', label: 'Sizes are in', type: 'select', value: 'cm', options: Object.keys(UNITS).map(k => ({ value: k, label: UNITS[k] })) },
      { id: 'divisor', label: 'Courier divisor (cm³ per kg)', type: 'select', value: '5000', options: ['5000', '6000', '4000'].map(k => ({ value: k, label: DIVISORS[k] })) },
      { id: 'round', label: 'Round chargeable weight', type: 'select', value: '0.5', options: ['0.5', '1', 'none'].map(k => ({ value: k, label: ROUND[k] })) },
      { id: 'compare', label: 'Compare actual and volumetric weight for', type: 'select', value: 'box', options: Object.keys(COMPARE).map(k => ({ value: k, label: COMPARE[k] })) }
    ],
    compute(v) {
      const r = weigh(v);
      const kg = n => L.fmtSmart(L.round(n, 3), 3) + ' kg';
      return {
        items: [{ label: 'Chargeable weight', value: kg(r.chargeable) + ` (${L.fmt(r.chargeable * LB_PER_KG, 2)} lb)`, highlight: true },
          { label: 'Volumetric weight', value: kg(r.totalVol) },
          { label: 'Actual weight', value: kg(r.totalKg) },
          { label: 'Charged by', value: r.chargeable > r.totalKg + 1e-9 ? 'Size (volumetric weight is higher)' : 'Actual weight' },
          { label: 'Volume', value: L.fmtSmart(r.m3, 4) + ' m³ in ' + r.pieces + ' piece' + (r.pieces === 1 ? '' : 's') }],
        table: { caption: 'Per box (one piece each)', columns: ['Box', 'Size', 'Actual', 'Volumetric', 'Charged each', 'How many'],
          rows: r.list.map(b => [b.name, `${L.fmtSmart(b.l, 2)} × ${L.fmtSmart(b.w, 2)} × ${L.fmtSmart(b.h, 2)} ${v.unit}`, kg(b.kg), kg(b.vol), kg(b.charge), String(b.qty)]) },
        note: `Volumetric weight = length × width × height in cm ÷ ${v.divisor}. Inches are converted to cm first. Check the divisor your courier uses.`
      };
    }
  };
  return { meta, spec, weigh };
});
