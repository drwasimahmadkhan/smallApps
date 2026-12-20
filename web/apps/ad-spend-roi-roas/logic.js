(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'ad-spend-roi-roas',
    name: 'Ad Spend ROI (ROAS)',
    tagline: 'Return on ad spend and cost per acquisition',
    features: ['ROAS, cost per acquisition and ROI for each campaign', 'Profit after product cost and ad spend', 'Break-even ROAS for your margin', 'Compare several campaigns side by side']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /** One campaign: spend, revenue, orders and gross margin (% of revenue). */
  function campaign(spend, revenue, orders, marginPct) {
    const gross = revenue * marginPct / 100;
    const profit = gross - spend;
    return {
      roas: spend > 0 ? revenue / spend : null,
      cpa: orders > 0 ? spend / orders : null,
      gross, profit,
      roi: spend > 0 ? profit / spend : null
    };
  }

  const x = n => n === null ? '—' : L.fmt(n, 2) + 'x';
  const orDash = (n, f) => (n === null ? '—' : f(n));

  const spec = {
    inputs: [
      { id: 'ads', label: 'Campaigns', type: 'rows', rowName: 'campaign', wide: true,
        columns: [{ id: 'name', label: 'Campaign' }, { id: 'spend', label: 'Ad spend', type: 'number' }, { id: 'revenue', label: 'Revenue from ads', type: 'number' }, { id: 'orders', label: 'Orders / customers', type: 'number' }],
        value: [{ name: 'Facebook', spend: '50,000', revenue: '200,000', orders: '40' }, { name: 'Google', spend: '30,000', revenue: '60,000', orders: '15' }] },
      { id: 'margin', label: 'Gross margin on sales (%)', type: 'number', value: '40', help: 'What is left of each sale after the product cost. Ads are paid from this.' },
      { id: 'fees', label: 'Agency or tool fees for the period (optional)', type: 'number', value: '0' }
    ],
    compute(v) {
      const margin = L.num(v.margin, 'Gross margin', { min: 0, max: 100 });
      const fees = blank(v.fees) ? 0 : L.num(v.fees, 'Agency fees', { min: 0, max: 1e12 });
      const list = [];
      (v.ads || []).forEach((r, i) => {
        if (['name', 'spend', 'revenue', 'orders'].every(k => blank(r[k]))) return;
        const name = String(r.name || '').trim() || `Campaign ${i + 1}`;
        const spend = L.num(r.spend, `${name} ad spend`, { min: 0, max: 1e12 });
        const revenue = L.num(r.revenue, `${name} revenue`, { min: 0, max: 1e13 });
        const orders = blank(r.orders) ? 0 : L.num(r.orders, `${name} orders`, { min: 0, max: 1e10, integer: true });
        if (revenue > 0 && orders === 0 && !blank(r.orders)) L.fail(`${name}: revenue is entered but orders are 0.`);
        list.push({ name, spend, revenue, orders, ordersKnown: !blank(r.orders), ...campaign(spend, revenue, orders, margin) });
      });
      if (!list.length) L.fail('Add at least one campaign with its spend and revenue.');
      const spend = L.sum(list.map(c => c.spend)), revenue = L.sum(list.map(c => c.revenue)), orders = L.sum(list.map(c => c.orders));
      const tot = campaign(spend + fees, revenue, orders, margin);
      // A campaign whose orders are left blank has unknown orders: its spend must not be
      // divided by other campaigns' orders, so CPA then covers only campaigns with orders.
      const known = list.filter(c => c.ordersKnown), allKnown = known.length === list.length;
      const cpaSpend = allKnown ? spend + fees : L.sum(known.map(c => c.spend));
      const cpaOrders = L.sum(known.map(c => c.orders));
      const cpa = cpaOrders > 0 ? cpaSpend / cpaOrders : null;
      const items = [
        { label: 'ROAS (revenue ÷ ad cost)', value: x(tot.roas) },
        { label: allKnown ? 'Cost per acquisition' : 'Cost per acquisition (only campaigns with orders, before fees)', value: orDash(cpa, L.fmt) },
        { label: tot.profit >= 0 ? 'Profit after ads' : 'Loss after ads', value: L.fmt(Math.abs(tot.profit)) },
        { label: 'ROI on ad cost', value: orDash(tot.roi, n => L.pct(n * 100)) },
        { label: 'Break-even ROAS at this margin', value: margin > 0 ? L.fmt(100 / margin, 2) + 'x' : 'never (no margin)' },
        { label: 'Total ad cost', value: L.fmt(spend + fees) + (fees ? ` (includes ${L.fmt(fees)} fees)` : '') }
      ];
      const rows = list.map(c => [c.name, L.fmt(c.spend), L.fmt(c.revenue), x(c.roas), orDash(c.cpa, L.fmt), L.fmt(c.profit), orDash(c.roi, n => L.pct(n * 100))]);
      return {
        items,
        table: { caption: 'By campaign (fees not split across campaigns)', columns: ['Campaign', 'Spend', 'Revenue', 'ROAS', 'CPA', 'Profit after ads', 'ROI'], rows },
        bars: list.map(c => ({ label: c.name, value: c.roas === null ? 0 : c.roas, display: x(c.roas) })),
        note: 'ROAS counts revenue, not profit. A campaign only pays for itself when ROAS is above the break-even ROAS (100 ÷ margin %). Profit after ads = revenue × margin − ad spend.'
      };
    }
  };
  return { meta, spec, campaign };
});
