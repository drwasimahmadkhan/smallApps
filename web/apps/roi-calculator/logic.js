(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'roi-calculator', name: 'ROI Calculator', tagline: 'Return on investment and annualized return between two dates',
    features: ['Profit and ROI in one place', 'Counts extra income like rent or dividends and costs like fees', 'Annualized return when you give the dates', 'Works for property, shares or a business'] };
  function roi(invested, returned, income, costs) {
    const cost = invested + costs, gain = returned + income - cost;
    return { gain, roi: gain / cost };
  }
  const spec = {
    inputs: [
      { id: 'invested', label: 'Amount invested', type: 'number', value: '2,000,000' },
      { id: 'returned', label: 'Value now / sale price', type: 'number', value: '2,600,000' },
      { id: 'income', label: 'Income received meanwhile (rent, dividends)', type: 'number', value: '180,000' },
      { id: 'costs', label: 'Extra costs (fees, taxes, repairs)', type: 'number', value: '90,000' },
      { id: 'from', label: 'Bought on (optional)', type: 'date', value: '' },
      { id: 'to', label: 'Sold / valued on (optional)', type: 'date', value: '' }
    ],
    compute(v) {
      const opt = (x, label) => (x === undefined || x === null || String(x).trim() === '') ? 0 : L.num(x, label, { min: 0, max: 1e15 });
      const inv = L.num(v.invested, 'Amount invested', { positive: true, max: 1e15 });
      const ret = L.num(v.returned, 'Value now', { min: 0, max: 1e15 });
      const r = roi(inv, ret, opt(v.income, 'Income received'), opt(v.costs, 'Extra costs'));
      const items = [{ label: 'ROI', value: L.pct(r.roi * 100), highlight: true }, { label: r.gain >= 0 ? 'Profit' : 'Loss', value: L.fmt(Math.abs(r.gain)) },
        { label: 'Total put in (invested + costs)', value: L.fmt(inv + opt(v.costs, 'Extra costs')) }];
      let note = '';
      if (!!String(v.from || '').trim() !== !!String(v.to || '').trim()) L.fail('Enter both dates for an annualized return, or leave both empty.');
      if (String(v.from || '').trim() && String(v.to || '').trim()) {
        const a = L.parseDate(v.from, 'Bought on'), b = L.parseDate(v.to, 'Sold on');
        if (b <= a) L.fail('The sale date must be after the purchase date.');
        const days = L.daysBetween(a, b), yrs = days / 365.2425;
        if (1 + r.roi <= 0) items.push({ label: 'Per year (annualized)', value: 'not meaningful: the whole amount was lost' });
        else {
          const yearly = (Math.pow(1 + r.roi, 1 / yrs) - 1) * 100;
          // compounding a short period over a whole year explodes (10% in a day is over 10^17% a year)
          items.push({ label: 'Per year (annualized)', value: Number.isFinite(yearly) && yearly <= 10000 ? L.pct(yearly) : 'over 10,000%: the period is too short to turn into a yearly rate' });
        }
        items.push({ label: 'Held for', value: yrs < 1 ? days + (days === 1 ? ' day' : ' days') : L.fmt(yrs, 2) + ' years' });
        if (yrs < 1) note = 'Held for less than a year: the yearly rate assumes the same pace for a full year, which rarely happens.';
      }
      return note ? { items, note } : { items };
    }
  };
  return { meta, spec, roi };
});
