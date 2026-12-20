(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'rent-vs-buy-comparator',
    name: 'Rent vs Buy Comparator',
    tagline: 'Total cost of renting versus buying over the years you stay',
    features: ['Loan payments, upkeep, buying and selling costs, rising rent and home value', 'Fair comparison: whoever pays less each month invests the difference',
      'Year-by-year costs and the year buying starts to win', 'Works for cash purchases too (100% down payment)']
  };

  const m12 = pct => Math.pow(1 + pct / 100, 1 / 12) - 1;

  /**
   * Both choices start with the same cash (down payment + buying costs) and
   * spend the same each month (the larger of the two monthly outgoings); the
   * cheaper side invests what it saves. Cost of a choice = all money put in
   * minus what you own at the end (home equity after selling costs, plus
   * investments). With a 0% investment return this is simply rent paid versus
   * cash paid for the home minus the equity you sell.
   */
  function compare(p) {
    const down = p.price * p.downPct / 100;
    const loan0 = p.price - down;
    const n = p.loanYears * 12, r = p.loanRate / 1200;
    const emi = loan0 > 0 ? L.pmt(r, n, loan0) : 0;
    const jg = m12(p.growth), ji = m12(p.invest);
    const cash0 = down + p.price * p.buyCostPct / 100;
    let value = p.price, loan = loan0, buyInv = 0, rentInv = cash0, putIn = cash0, rentPaid = 0, buyPaid = cash0;
    let rent = p.rent, upkeep = 0;
    const years = [];
    for (let t = 1; t <= p.stay * 12; t++) {
      if (t % 12 === 1) {
        if (t > 1) rent *= 1 + p.rentGrowth / 100;
        upkeep = value * p.upkeepPct / 100 / 12;
      }
      let pay = 0;
      if (loan > 0.005) { const int = loan * r; pay = Math.min(emi, loan + int); loan = loan + int - pay; }
      const buyOut = pay + upkeep;
      const budget = Math.max(buyOut, rent);
      buyInv = buyInv * (1 + ji) + (budget - buyOut);
      rentInv = rentInv * (1 + ji) + (budget - rent);
      value *= 1 + jg;
      putIn += budget; rentPaid += rent; buyPaid += buyOut;
      if (t % 12 === 0) {
        const equity = value * (1 - p.sellCostPct / 100) - Math.max(0, loan);
        const buyWealth = equity + buyInv, rentWealth = rentInv;
        years.push({ year: t / 12, rentCost: putIn - rentWealth, buyCost: putIn - buyWealth, buyWealth, rentWealth, value, loan: Math.max(0, loan), rentPaid, buyPaid, equity });
      }
    }
    return { down, loan0, emi, cash0, years, last: years[years.length - 1] };
  }

  const money = x => (x < 0 ? '−Rs ' : 'Rs ') + L.fmt(Math.abs(x), 0);

  const spec = {
    inputs: [
      { id: 'price', label: 'Home price (Rs)', type: 'number', value: '15,000,000' },
      { id: 'downPct', label: 'Down payment (% of price)', type: 'number', value: '30', help: '100 for a cash purchase.' },
      { id: 'loanRate', label: 'Loan interest rate (% per year)', type: 'number', value: '14', help: 'Example figure. Use the rate your bank quotes.' },
      { id: 'loanYears', label: 'Loan term (years)', type: 'number', value: '20' },
      { id: 'rent', label: 'Monthly rent for a similar home (Rs)', type: 'number', value: '60,000' },
      { id: 'rentGrowth', label: 'Rent increase per year (%)', type: 'number', value: '10' },
      { id: 'growth', label: 'Home value growth per year (%)', type: 'number', value: '8' },
      { id: 'upkeepPct', label: 'Upkeep, tax and insurance per year (% of home value)', type: 'number', value: '1' },
      { id: 'buyCostPct', label: 'Buying costs (% of price: transfer, stamp duty, agent)', type: 'number', value: '4' },
      { id: 'sellCostPct', label: 'Selling costs when you leave (% of value)', type: 'number', value: '2' },
      { id: 'invest', label: 'Return on money you invest instead (% per year)', type: 'number', value: '10' },
      { id: 'stay', label: 'Years you will stay', type: 'number', value: '10' }
    ],
    compute(v) {
      const p = {
        price: L.num(v.price, 'Home price', { positive: true, max: 1e13 }),
        downPct: L.num(v.downPct, 'Down payment', { min: 0, max: 100 }),
        loanRate: L.num(v.loanRate, 'Loan interest rate', { min: 0, max: 60 }),
        loanYears: L.num(v.loanYears, 'Loan term', { integer: true, min: 1, max: 40 }),
        rent: L.num(v.rent, 'Monthly rent', { min: 0, max: 1e11 }),
        rentGrowth: L.num(v.rentGrowth, 'Rent increase', { min: -50, max: 100 }),
        growth: L.num(v.growth, 'Home value growth', { min: -50, max: 100 }),
        upkeepPct: L.num(v.upkeepPct, 'Upkeep', { min: 0, max: 20 }),
        buyCostPct: L.num(v.buyCostPct, 'Buying costs', { min: 0, max: 50 }),
        sellCostPct: L.num(v.sellCostPct, 'Selling costs', { min: 0, max: 50 }),
        invest: L.num(v.invest, 'Investment return', { min: -50, max: 100 }),
        stay: L.num(v.stay, 'Years you will stay', { integer: true, min: 1, max: 50 })
      };
      const r = compare(p);
      const x = r.last;
      const diff = x.rentCost - x.buyCost;
      const even = r.years.find(y => y.buyCost <= y.rentCost);
      return {
        items: [
          { label: `Over ${p.stay} years`, value: Math.abs(diff) < 0.5 ? 'Renting and buying cost the same' : diff > 0 ? `Buying is cheaper by Rs ${L.fmt(diff, 0)}` : `Renting is cheaper by Rs ${L.fmt(-diff, 0)}`, highlight: true },
          { label: 'Total cost of renting', value: money(x.rentCost) },
          { label: 'Total cost of buying', value: money(x.buyCost) },
          { label: 'You end up with if you rent (investments)', value: money(x.rentWealth) },
          { label: 'You end up with if you buy (equity + investments)', value: money(x.buyWealth) },
          { label: 'Rent paid', value: money(x.rentPaid) },
          { label: 'Cash paid for the home (down, costs, loan, upkeep)', value: money(x.buyPaid) },
          { label: 'Home equity when you sell', value: money(x.equity) + ` (home worth ${money(x.value)}, loan left ${money(x.loan)})` },
          { label: 'Monthly loan payment', value: money(r.emi) },
          { label: 'Buying starts to win', value: even ? `in year ${even.year}` : `not within ${p.stay} years` }
        ],
        table: { caption: 'Cost so far if you leave at the end of each year', columns: ['Year', 'Cost of renting', 'Cost of buying', 'Cheaper'],
          rows: r.years.map(y => [y.year, money(y.rentCost), money(y.buyCost), Math.abs(y.rentCost - y.buyCost) < 0.5 ? 'Same' : y.buyCost < y.rentCost ? 'Buy' : 'Rent']) },
        note: 'Cost = all money put in minus what you own at the end. Both sides start with the down payment and buying costs; each month the side that pays less invests the difference at your investment return. A negative cost means you end up with more than you put in. Growth rates are your assumptions, not forecasts; tax on gains is not included.'
      };
    }
  };
  return { meta, spec, compare };
});
