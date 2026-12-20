(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'shipping-cost-calculator', name: 'Shipping Cost Calculator', tagline: 'Cost by weight and dimensions',
    features: ['Charges the higher of actual and volumetric weight, as couriers do', 'Your courier\'s rate card: price for the first weight, then per extra step', 'Rounds weight up to the next 0.5 kg or 1 kg', 'Fuel surcharge, fixed charges and tax on top', 'Several identical parcels in one go'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const DIVISORS = { 5000: '5000 (most express couriers)', 6000: '6000', 4000: '4000' };
  const STEPS = { '0.5': '0.5 kg', 1: '1 kg' };
  const upTo = (x, step) => Math.ceil(x / step - 1e-9) * step;

  function quote(v) {
    const actual = L.num(v.weight, 'Actual weight (kg)', { positive: true, max: 1000 });
    const l = L.num(v.length, 'Length (cm)', { positive: true, max: 500 });
    const w = L.num(v.width, 'Width (cm)', { positive: true, max: 500 });
    const h = L.num(v.height, 'Height (cm)', { positive: true, max: 500 });
    L.choice(DIVISORS, v.divisor, 'volumetric divisor');
    L.choice(STEPS, v.step, 'weight step');
    const divisor = Number(v.divisor), step = Number(v.step);
    const parcels = blank(v.parcels) ? 1 : L.num(v.parcels, 'Number of parcels', { integer: true, min: 1, max: 1000 });
    const firstKg = L.num(v.firstKg, 'Weight included in the first price (kg)', { positive: true, max: 100 });
    const firstPrice = L.num(v.firstPrice, 'Price for the first weight', { min: 0, max: 1e7 });
    const stepPrice = L.num(v.stepPrice, 'Price per extra step', { min: 0, max: 1e7 });
    const fuelPct = blank(v.fuel) ? 0 : L.num(v.fuel, 'Fuel surcharge (%)', { min: 0, max: 100 });
    const other = blank(v.other) ? 0 : L.num(v.other, 'Other fixed charges', { min: 0, max: 1e7 });
    const taxPct = blank(v.tax) ? 0 : L.num(v.tax, 'Tax (%)', { min: 0, max: 100 });
    const volumetric = l * w * h / divisor;
    const billed = Math.max(firstKg, upTo(Math.max(actual, volumetric), step));
    const extraSteps = Math.max(0, Math.round((billed - firstKg) / step * 1e6) / 1e6);
    const steps = Math.ceil(extraSteps - 1e-9);
    const perParcel = Math.round((firstPrice + steps * stepPrice) * 100);
    const freight = perParcel * parcels;
    const fuel = Math.round(freight * fuelPct / 100);
    const otherP = Math.round(other * 100);
    const beforeTax = freight + fuel + otherP;
    const tax = Math.round(beforeTax * taxPct / 100);
    return { actual, volumetric, billed, byVolume: volumetric > actual, parcels, steps, perParcel, freight, fuel, other: otherP, tax, taxPct, fuelPct, total: beforeTax + tax };
  }

  const spec = {
    inputs: [
      { id: 'weight', label: 'Actual weight per parcel (kg)', type: 'number', value: '4.2' },
      { id: 'length', label: 'Length (cm)', type: 'number', value: '40' },
      { id: 'width', label: 'Width (cm)', type: 'number', value: '30' },
      { id: 'height', label: 'Height (cm)', type: 'number', value: '25' },
      { id: 'parcels', label: 'Number of identical parcels', type: 'number', value: '1' },
      { id: 'divisor', label: 'Volumetric divisor (cm³ per kg)', type: 'select', value: '5000', options: Object.keys(DIVISORS).map(k => ({ value: k, label: DIVISORS[k] })) },
      { id: 'firstKg', label: 'Weight included in the first price (kg)', type: 'number', value: '0.5' },
      { id: 'firstPrice', label: 'Price for the first weight', type: 'number', value: '200' },
      { id: 'step', label: 'Then charged per', type: 'select', value: '0.5', options: Object.keys(STEPS).sort().map(k => ({ value: k, label: STEPS[k] })) },
      { id: 'stepPrice', label: 'Price per extra step', type: 'number', value: '100', help: 'Example rate card. Copy the prices from your courier for the route you are sending.' },
      { id: 'fuel', label: 'Fuel surcharge (%)', type: 'number', value: '0' },
      { id: 'other', label: 'Other fixed charges (packing, COD fee)', type: 'number', value: '0' },
      { id: 'tax', label: 'Tax on the charges (%)', type: 'number', value: '0', help: 'Some couriers add sales tax on services; check your receipt.' }
    ],
    compute(v) {
      const q = quote(v);
      const m = p => 'Rs ' + L.fmt(p / 100);
      const kg = n => L.fmtSmart(n, 3) + ' kg';
      const all = q.billed * q.parcels;
      return {
        items: [{ label: 'Total shipping cost', value: m(q.total), highlight: true },
          { label: 'Charged weight per parcel', value: `${kg(q.billed)} (${q.byVolume ? 'by size' : 'by actual weight'})` },
          { label: 'Volumetric weight per parcel', value: kg(L.round(q.volumetric, 3)) + ' vs actual ' + kg(q.actual) },
          { label: 'Price per parcel', value: m(q.perParcel) },
          { label: 'Cost per charged kg', value: m(Math.round(q.total / all)) }],
        table: { caption: 'Breakdown', columns: ['Charge', 'Amount'], rows: [
          [`Freight: ${q.parcels} × ${m(q.perParcel)}`, L.fmt(q.freight / 100)],
          [`Fuel surcharge ${L.fmtSmart(q.fuelPct, 2)}%`, L.fmt(q.fuel / 100)],
          ['Other fixed charges', L.fmt(q.other / 100)],
          [`Tax ${L.fmtSmart(q.taxPct, 2)}%`, L.fmt(q.tax / 100)],
          ['Total', L.fmt(q.total / 100)]] },
        note: q.byVolume ? 'This parcel is charged by its size. A smaller box would cost less.' : 'Volumetric weight = length × width × height ÷ divisor.'
      };
    }
  };
  return { meta, spec, quote };
});
