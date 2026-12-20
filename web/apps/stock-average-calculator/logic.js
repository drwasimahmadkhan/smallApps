(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'stock-average-calculator',
    name: 'Stock Average Calculator',
    tagline: 'Average buy price after multiple purchases',
    features: ['Average cost per share including commission and fees', 'Sells use the average-cost method and show realised profit',
      'Current value and unrealised profit at today\'s price', 'Shares to buy now to bring your average down (or up) to a target']
  };

  function isBlank(x) { return String(x === undefined || x === null ? '' : x).trim() === ''; }

  /** Average-cost ledger. Buys add shares and cost (with fees); sells remove shares at the average cost. */
  function ledger(trades) {
    let shares = 0, cost = 0, realised = 0, bought = 0, boughtCost = 0;
    const rows = [];
    trades.forEach((t, i) => {
      if (t.type === 'sell') {
        if (t.shares > shares + 1e-9) L.fail(`Row ${i + 1}: you cannot sell ${L.fmtSmart(t.shares, 4)} shares when you hold ${L.fmtSmart(shares, 4)}.`);
        const avg = cost / shares;
        const gain = t.shares * t.price - t.fee - t.shares * avg;
        realised += gain;
        cost -= t.shares * avg; shares -= t.shares;
        if (shares < 1e-9) { shares = 0; cost = 0; }
        rows.push({ n: i + 1, type: 'Sell', shares: t.shares, price: t.price, holding: shares, avg: shares ? cost / shares : 0, gain });
      } else {
        shares += t.shares; cost += t.shares * t.price + t.fee;
        bought += t.shares; boughtCost += t.shares * t.price + t.fee;
        rows.push({ n: i + 1, type: 'Buy', shares: t.shares, price: t.price, holding: shares, avg: cost / shares, gain: null });
      }
    });
    return { shares, cost, avg: shares ? cost / shares : 0, realised, rows, bought, boughtCost };
  }

  /** Shares to buy at price p to move the average to target T: (C + n p) / (S + n) = T. */
  function sharesForTarget(shares, cost, p, T) {
    if (!shares) return { ok: false, why: 'You hold no shares yet.' };
    const avg = cost / shares;
    if (Math.abs(T - avg) < 1e-9) return { ok: true, n: 0 };
    if (!((p < T && T < avg) || (p > T && T > avg))) {
      return { ok: false, why: `A target of ${L.fmt(T)} cannot be reached by buying at ${L.fmt(p)}: the target must lie between the buy price and your average (${L.fmt(avg)}).` };
    }
    return { ok: true, n: (cost - T * shares) / (T - p) };
  }

  const spec = {
    inputs: [
      { id: 'trades', label: 'Your trades, in the order you made them', type: 'rows', rowName: 'trade', columns: [
        { id: 'type', label: 'Buy or sell', type: 'select', value: 'buy', options: [{ value: 'buy', label: 'Buy' }, { value: 'sell', label: 'Sell' }] },
        { id: 'shares', label: 'Shares', type: 'number' },
        { id: 'price', label: 'Price per share', type: 'number' },
        { id: 'fee', label: 'Commission and fees (total)', type: 'number', value: '' }],
        value: [{ type: 'buy', shares: '100', price: '250', fee: '' }, { type: 'buy', shares: '200', price: '205', fee: '' }, { type: 'buy', shares: '100', price: '180', fee: '' }] },
      { id: 'market', label: 'Current market price (optional)', type: 'number', value: '190' },
      { id: 'target', label: 'Target average price (optional)', type: 'number', value: '205', help: 'Shows how many shares to buy at the current price to reach this average.' }
    ],
    compute(v) {
      const trades = (v.trades || []).filter(t => !isBlank(t.shares) || !isBlank(t.price)).map((t, i) => {
        if (t.type !== undefined && t.type !== 'buy' && t.type !== 'sell') L.fail(`Row ${i + 1}: choose buy or sell.`);
        return { type: t.type === 'sell' ? 'sell' : 'buy',
          shares: L.num(t.shares, `Row ${i + 1} shares`, { positive: true, max: 1e12 }),
          price: L.num(t.price, `Row ${i + 1} price`, { min: 0, max: 1e9 }),
          fee: isBlank(t.fee) ? 0 : L.num(t.fee, `Row ${i + 1} fees`, { min: 0, max: 1e12 }) };
      });
      if (!trades.some(t => t.type === 'buy')) L.fail('Add at least one purchase with shares and a price.');
      const r = ledger(trades);
      const items = [
        { label: 'Average buy price', value: r.shares ? L.fmt(r.avg, 4).replace(/(\.\d\d)00$/, '$1') : 'No shares held' , highlight: true },
        { label: 'Shares held', value: L.fmtSmart(r.shares, 6) },
        { label: 'Total cost of shares held', value: L.fmt(r.cost) }
      ];
      if (trades.some(t => t.type === 'sell')) items.push({ label: 'Realised profit from sales', value: (r.realised < 0 ? '−' : '') + L.fmt(Math.abs(r.realised)) });
      let market = null;
      if (!isBlank(v.market)) {
        market = L.num(v.market, 'Current market price', { min: 0, max: 1e9 });
        if (r.shares) {
          const value = r.shares * market, pl = value - r.cost;
          items.push({ label: 'Current value', value: L.fmt(value) });
          items.push({ label: pl >= 0 ? 'Unrealised profit' : 'Unrealised loss', value: L.fmt(Math.abs(pl)) + (r.cost ? ` (${L.fmt(Math.abs(pl) / r.cost * 100, 2)}%)` : '') });
          items.push({ label: 'Price needed to break even', value: L.fmt(r.avg, 2) });
        }
      }
      if (!isBlank(v.target)) {
        const T = L.num(v.target, 'Target average price', { positive: true, max: 1e9 });
        if (market === null) L.fail('Enter the current market price to work out shares for a target average.');
        const s = sharesForTarget(r.shares, r.cost, market, T);
        items.push({ label: `Shares to buy at ${L.fmt(market)} for a ${L.fmt(T)} average`, value: s.ok ? `${L.fmt(Math.ceil(s.n - 1e-9), 0)} shares (costing ${L.fmt(Math.ceil(s.n - 1e-9) * market)})` : s.why });
      }
      return {
        items,
        table: { caption: 'Running average after each trade', columns: ['#', 'Trade', 'Shares', 'Price', 'Holding', 'Average', 'Realised'],
          rows: r.rows.map(x => [x.n, x.type, L.fmtSmart(x.shares, 6), L.fmt(x.price), L.fmtSmart(x.holding, 6), x.holding ? L.fmt(x.avg, 4) : '—', x.gain === null ? '' : L.fmt(x.gain)]) },
        note: 'Fees on buys are added to the cost; fees on sells reduce the sale proceeds. Selling does not change the average price of the shares you keep (average-cost method). Taxes on gains are not included.'
      };
    }
  };
  return { meta, spec, ledger, sharesForTarget };
});
