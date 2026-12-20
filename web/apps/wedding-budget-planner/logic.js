(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'wedding-budget-planner',
    name: 'Wedding Budget Planner',
    tagline: 'Plan and track wedding costs by category',
    features: ['Your own categories with planned and paid amounts', 'Catering worked out from guests × cost per head',
      'Money left in the budget, paid so far and still to pay', 'Flags categories that went over plan and the cost per guest']
  };

  // L.num also reads 0x/0b forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
  const amount = (x, label) => blank(x) ? 0 : num(x, label, { min: 0, max: 1e12 });

  function totals(lines) {
    const planned = L.sum(lines.map(l => l.planned)), paid = L.sum(lines.map(l => l.paid));
    return { planned, paid, due: L.sum(lines.map(l => Math.max(l.planned, l.paid) - l.paid)) };
  }

  const spec = {
    inputs: [
      { id: 'budget', label: 'Total budget', type: 'number', value: '2,500,000' },
      { id: 'guests', label: 'Number of guests', type: 'number', value: '300' },
      { id: 'perHead', label: 'Catering cost per head', type: 'number', value: '2,000' },
      { id: 'cateringPaid', label: 'Catering paid so far', type: 'number', value: '0' },
      { id: 'items', label: 'Other costs', type: 'rows', rowName: 'category', columns: [
        { id: 'item', label: 'Category', placeholder: 'Venue' },
        { id: 'planned', label: 'Planned', type: 'number' },
        { id: 'paid', label: 'Paid so far', type: 'number', value: '0' }],
        value: [
          { item: 'Venue / marquee', planned: '300,000', paid: '100,000' },
          { item: 'Bridal dress', planned: '250,000', paid: '250,000' },
          { item: 'Jewellery', planned: '500,000', paid: '0' },
          { item: 'Mehndi event', planned: '150,000', paid: '0' },
          { item: 'Photography and video', planned: '120,000', paid: '30,000' },
          { item: 'Decor and flowers', planned: '100,000', paid: '0' },
          { item: 'Invitation cards', planned: '30,000', paid: '0' },
          { item: 'Transport', planned: '40,000', paid: '0' }
        ] }
    ],
    compute(v) {
      const budget = num(v.budget, 'Total budget', { positive: true, max: 1e12 });
      const guests = blank(v.guests) ? 0 : num(v.guests, 'Number of guests', { integer: true, min: 0, max: 100000 });
      const perHead = amount(v.perHead, 'Catering cost per head');
      const cateringPaid = amount(v.cateringPaid, 'Catering paid so far');
      const lines = [];
      if (guests > 0 && perHead > 0) lines.push({ item: `Catering (${guests} × ${L.fmt(perHead, 0)})`, planned: guests * perHead, paid: cateringPaid });
      else if (cateringPaid > 0) L.fail('Enter the number of guests and the cost per head to track catering payments.');
      (v.items || []).forEach((r, i) => {
        if (blank(r.item) && blank(r.planned) && blank(r.paid)) return;
        const name = String(r.item || '').trim() || `Row ${i + 1}`;
        lines.push({ item: name, planned: amount(r.planned, `${name} planned`), paid: amount(r.paid, `${name} paid`) });
      });
      if (!lines.length) L.fail('Add at least one cost, or guests and a cost per head.');
      const t = totals(lines);
      const left = budget - t.planned;
      const over = lines.filter(l => l.paid > l.planned + 0.005);
      const biggest = lines.reduce((a, b) => (b.planned > a.planned ? b : a));
      const items = [
        left >= 0 ? { label: 'Left in the budget', value: L.fmt(left, 0) + ` (${L.fmt(left / budget * 100, 1)}%)`, highlight: true }
          : { label: 'Over budget by', value: L.fmt(-left, 0), highlight: true },
        { label: 'Planned spending', value: L.fmt(t.planned, 0) },
        { label: 'Paid so far', value: L.fmt(t.paid, 0) },
        { label: 'Still to pay', value: L.fmt(t.due, 0) },
        { label: 'Cost per guest', value: guests > 0 ? L.fmt(t.planned / guests, 0) : 'Enter the number of guests' },
        { label: 'Biggest cost', value: `${biggest.item}: ${L.fmt(biggest.planned, 0)} (${L.fmt(biggest.planned / t.planned * 100 || 0, 1)}%)` }
      ];
      if (over.length) items.push({ label: 'Paid more than planned', value: over.map(l => `${l.item} by ${L.fmt(l.paid - l.planned, 0)}`).join(', ') });
      const notes = [];
      if (left < 0) notes.push('Planned costs are more than the budget: trim a category or raise the budget.');
      else if (left < budget * 0.1) notes.push('Less than 10% of the budget is unplanned; weddings usually run over, so keep a buffer.');
      return {
        items,
        table: { caption: 'By category', columns: ['Category', 'Planned', 'Paid', 'Still to pay', 'Share of budget'],
          rows: lines.map(l => [l.item, L.fmt(l.planned, 0), L.fmt(l.paid, 0), L.fmt(Math.max(l.planned, l.paid) - l.paid, 0), L.fmt(l.planned / budget * 100, 1) + '%'])
            .concat([['Total', L.fmt(t.planned, 0), L.fmt(t.paid, 0), L.fmt(t.due, 0), L.fmt(t.planned / budget * 100, 1) + '%']]) },
        bars: lines.slice().sort((a, b) => b.planned - a.planned).map(l => ({ label: l.item, value: l.planned, display: L.fmt(l.planned, 0) })),
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, totals };
});
