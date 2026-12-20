(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'break-even-calculator', name: 'Break-even Calculator', tagline: 'Units and revenue needed to cover fixed costs',
    features: ['Break-even units and sales value', 'Units needed for a target profit', 'Contribution margin per unit', 'Profit and margin of safety at your expected sales', 'Accepts 3,50,000 or 350,000 style amounts'] };
  function breakEven(fixed, price, variable, target) {
    const cm = price - variable;
    if (cm <= 0) L.fail('The price must be higher than the cost per unit, or you lose money on every sale.');
    const units = (fixed + (target || 0)) / cm;
    return { cm, units, revenue: units * price, ratio: cm / price };
  }
  // Plain decimals with optional thousands or lakh commas (3,50,000 or 350,000). L.num alone would read
  // 0x10 as 16 and turn a typo like 1,2 into 12.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !/^\+?(?:\d{1,3}(?:,\d{2,3})*|\d+)?(?:\.\d*)?$/.test(s.replace(/^-/, ''))) L.fail(`Enter a valid number for ${label} (like 350000 or 3,50,000).`);
    return L.num(s, label, opts);
  }
  const spec = {
    inputs: [
      { id: 'fixed', label: 'Fixed costs per month (rent, salaries)', type: 'number', value: '350,000' },
      { id: 'price', label: 'Selling price per unit', type: 'number', value: '1,200' },
      { id: 'variable', label: 'Cost per unit (materials, packing, commission)', type: 'number', value: '700' },
      { id: 'target', label: 'Target profit (optional)', type: 'number', value: '100,000' },
      { id: 'expected', label: 'Units you expect to sell (optional)', type: 'number', value: '800' }
    ],
    compute(v) {
      const f = num(v.fixed, 'Fixed costs', { min: 0, max: 1e15 }), p = num(v.price, 'Price', { positive: true, max: 1e15 }), c = num(v.variable, 'Cost per unit', { min: 0, max: 1e15 });
      const b = breakEven(f, p, c, 0);
      const whole = u => Math.max(0, Math.ceil(u - 1e-9));
      const items = [{ label: 'Break-even units', value: L.fmt(whole(b.units), 0), highlight: true }, { label: 'Break-even sales', value: L.fmt(whole(b.units) * p) },
        { label: 'Margin per unit', value: `${L.fmt(b.cm)} (${L.pct(b.ratio * 100, 1)})` }];
      const opt = (x, label) => (x === undefined || x === null || String(x).trim() === '') ? 0 : num(x, label, { min: 0, max: 1e15 });
      const t = opt(v.target, 'Target profit');
      if (t > 0) items.push({ label: `Units for ${L.fmt(t)} profit`, value: L.fmt(whole(breakEven(f, p, c, t).units), 0) });
      const ex = opt(v.expected, 'Expected units');
      if (ex > 0) {
        const pr = ex * b.cm - f;
        items.push({ label: `${pr >= 0 ? 'Profit' : 'Loss'} at ${L.fmtSmart(ex, 2)} units`, value: L.fmt(Math.abs(pr)) });
        // Margin of safety: how far expected sales can fall before you stop making a profit.
        items.push({ label: 'Margin of safety', value: ex >= b.units ? `${L.fmtSmart(ex - whole(b.units), 2)} units (${L.pct((ex - whole(b.units)) / ex * 100, 1)} of expected sales)` : `none: ${L.fmtSmart(whole(b.units) - ex, 2)} more units needed to break even` });
      }
      return { items };
    }
  };
  return { meta, spec, breakEven };
});
