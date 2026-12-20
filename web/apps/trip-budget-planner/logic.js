(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'trip-budget-planner', name: 'Trip Budget Planner', tagline: 'Plan costs per day of a trip',
    features: ['Costs per person per day, per day, per night, per person or once', 'A day-by-day plan with dates and a running total', 'Total, per person and per day, with a safety buffer', 'Compares the plan with your budget']
  };

  const BASIS = { ppd: 'Per person per day', day: 'Per day (whole group)', night: 'Per night', pp: 'Per person (once)', once: 'Once (whole group)' };
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  const rs = n => 'Rs ' + L.fmt(n, 0);

  const spec = {
    inputs: [
      { id: 'start', label: 'First day of the trip', type: 'date', value: () => L.todayISO() },
      { id: 'days', label: 'Days', type: 'number', value: '5' },
      { id: 'nights', label: 'Nights in a hotel (blank = days - 1)', type: 'number', value: '' },
      { id: 'people', label: 'Travellers', type: 'number', value: '4' },
      { id: 'costs', label: 'Costs', type: 'rows', rowName: 'cost', columns: [
        { id: 'item', label: 'Cost', placeholder: 'Hotel room' },
        { id: 'amount', label: 'Amount (Rs)', type: 'number' },
        { id: 'qty', label: 'Qty', type: 'number', value: '1' },
        { id: 'basis', label: 'Counted', type: 'select', value: 'ppd', options: Object.keys(BASIS).map(k => ({ value: k, label: BASIS[k] })) }],
        value: [
          { item: 'Hotel rooms', amount: '8000', qty: '2', basis: 'night' },
          { item: 'Food', amount: '2500', qty: '1', basis: 'ppd' },
          { item: 'Car with driver', amount: '12000', qty: '1', basis: 'day' },
          { item: 'Fuel', amount: '30000', qty: '1', basis: 'once' },
          { item: 'Entry tickets and jeep ride', amount: '3000', qty: '1', basis: 'pp' }] },
      { id: 'buffer', label: 'Safety buffer (%)', type: 'number', value: '10' },
      { id: 'budget', label: 'Your budget (Rs, optional)', type: 'number', value: '250000' }
    ],
    compute(v) {
      const start = L.parseDate(v.start, 'the first day', { minYear: 1900, maxYear: 2200 });
      const days = L.num(v.days, 'days', { min: 1, max: 365, integer: true });
      const nights = blank(v.nights) ? days - 1 : L.num(v.nights, 'nights', { min: 0, max: 365, integer: true });
      if (nights > days) L.fail(`A ${days}-day trip can have at most ${days} nights.`);
      const people = L.num(v.people, 'travellers', { min: 1, max: 500, integer: true });
      const buffer = L.num(blank(v.buffer) ? '0' : v.buffer, 'the safety buffer', { min: 0, max: 100 });
      const budget = blank(v.budget) ? null : L.num(v.budget, 'your budget', { positive: true, max: 1e10 });
      const rows = (v.costs || []).filter(r => !blank(r.item) || !blank(r.amount));
      if (!rows.length) L.fail('Add at least one cost with an amount.');
      if (rows.length > 200) L.fail('Enter at most 200 costs.');
      const costs = rows.map((r, i) => {
        const item = String(r.item || '').trim() || `Cost ${i + 1}`;
        const amount = L.num(r.amount, `the amount for ${item}`, { min: 0, max: 1e9 });
        const qty = L.num(blank(r.qty) ? '1' : r.qty, `the quantity for ${item}`, { min: 0, max: 1000 });
        const basis = L.choice(BASIS, blank(r.basis) ? 'ppd' : String(r.basis), `way ${item} is counted`);
        const unit = amount * qty;
        const perDay = basis === BASIS.ppd ? unit * people : basis === BASIS.day ? unit : 0;
        const perNight = basis === BASIS.night ? unit : 0;
        const once = basis === BASIS.pp ? unit * people : basis === BASIS.once ? unit : 0;
        return { item, basis, perDay, perNight, once, total: perDay * days + perNight * nights + once };
      });
      const daily = L.sum(costs.map(c => c.perDay)), nightly = L.sum(costs.map(c => c.perNight)), once = L.sum(costs.map(c => c.once));
      const sub = L.sum(costs.map(c => c.total)), total = sub * (1 + buffer / 100);
      let run = 0;
      const plan = [];
      for (let d = 1; d <= days; d++) {
        const day = daily + (d <= nights ? nightly : 0) + (d === 1 ? once : 0);
        run += day;
        const dt = L.addDays(start, d - 1);
        plan.push([String(d), `${L.WEEKDAYS[dt.getUTCDay()].slice(0, 3)} ${L.formatDate(dt)}`, L.fmt(daily, 0), L.fmt(d <= nights ? nightly : 0, 0), L.fmt(d === 1 ? once : 0, 0), L.fmt(day, 0), L.fmt(run, 0)]);
      }
      const top = costs.slice().sort((a, b) => b.total - a.total)[0];
      const items = [
        { label: buffer ? `Trip total with ${L.fmtSmart(buffer)}% buffer` : 'Trip total', value: rs(total) + (buffer ? ` (plan ${rs(sub)} + buffer ${rs(total - sub)})` : '') },
        { label: 'Per person', value: rs(total / people) },
        { label: 'Per day', value: `${rs(total / days)} (${rs(total / days / people)} per person)` },
        { label: 'Dates', value: `${L.longDate(start)} to ${L.longDate(L.addDays(start, days - 1))}, ${nights} night${nights === 1 ? '' : 's'}` },
        { label: 'Biggest cost', value: sub ? `${top.item}: ${rs(top.total)} (${L.fmt(top.total / sub * 100, 0)}%)` : '—' }
      ];
      if (budget !== null) items.push({ label: total <= budget ? 'Left in your budget' : 'Over your budget', value: rs(Math.abs(budget - total)) + (total > budget ? `; cut about ${rs((total - budget) / days)} a day to fit` : '') });
      return {
        items,
        bars: costs.slice().sort((a, b) => b.total - a.total).map(c => ({ label: c.item, value: L.round(c.total, 0), display: rs(c.total) })),
        table: { caption: 'Day by day (before the buffer; one-off costs on day 1)', columns: ['Day', 'Date', 'Daily costs', 'Night', 'One-off', 'Day total', 'Running total'], rows: plan },
        note: 'A night is counted on the day you check in. Per person costs are multiplied by the number of travellers.'
      };
    }
  };
  return { meta, spec };
});
