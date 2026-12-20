(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'gift-ideas-tracker', name: 'Gift Ideas Tracker', tagline: 'Gift ideas per person',
    features: ['Keep gift ideas for each person and occasion (Eid, birthdays, weddings)', 'Mark each idea as an idea, bought or given',
      'Warns when an idea was already given to that person before, or is listed twice', 'What is left to buy against your budget', 'Per-person summary and a shopping list'] };

  const STATUS = { idea: 'Idea', bought: 'Bought, not given yet', given: 'Given before' };
  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const key = s => String(s).trim().toLowerCase().replace(/\s+/g, ' ');
  const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;

  const spec = {
    inputs: [
      { id: 'gifts', label: 'Gift ideas', type: 'rows', rowName: 'idea', columns: [
        { id: 'person', label: 'For' }, { id: 'occasion', label: 'Occasion' }, { id: 'idea', label: 'Idea' }, { id: 'price', label: 'Price (Rs)', type: 'number' },
        { id: 'status', label: 'Status', type: 'select', value: 'idea', options: Object.keys(STATUS).map(k => ({ value: k, label: STATUS[k] })) }],
        value: [
          { person: 'Ammi', occasion: 'Eid', idea: 'Shawl', price: '3000', status: 'bought' },
          { person: 'Ammi', occasion: 'Eid', idea: 'Perfume', price: '4500', status: 'idea' },
          { person: 'Ali', occasion: 'Birthday', idea: 'Watch', price: '6000', status: 'idea' },
          { person: 'Ali', occasion: 'Birthday 2025', idea: 'Book', price: '1200', status: 'given' },
          { person: 'Ali', occasion: 'Birthday', idea: 'book', price: '1500', status: 'idea' },
          { person: 'Sara', occasion: 'Eid', idea: 'Bangles', price: '2000', status: 'idea' }] },
      { id: 'budget', label: 'Budget for gifts still to give (Rs, optional)', type: 'number', value: '20000' },
      { id: 'only', label: 'Show only this person (optional)', type: 'text', value: '' }
    ],
    compute(v) {
      const rows = (v.gifts || []).filter(g => !['person', 'occasion', 'idea', 'price'].every(k => blank(g[k])));
      if (!rows.length) L.fail('Add at least one gift idea with who it is for.');
      if (rows.length > 2000) L.fail('Enter at most 2,000 ideas.');
      const gifts = rows.map((g, i) => {
        const n = `Row ${i + 1}`;
        if (blank(g.person)) L.fail(`${n}: who is the gift for?`);
        if (blank(g.idea)) L.fail(`${n}: write the gift idea.`);
        const status = String(g.status || 'idea');
        L.choice(STATUS, status, `${n} status`);
        return { person: String(g.person).trim(), occasion: String(g.occasion || '').trim(), idea: String(g.idea).trim(), status,
          price: blank(g.price) ? null : L.num(g.price, `${n} price`, { min: 0, max: 1e9 }) };
      });
      const budget = blank(v.budget) ? null : L.num(v.budget, 'Budget', { min: 0, max: 1e10 });
      const only = key(v.only || '');
      if (only && !gifts.some(g => key(g.person) === only)) L.fail(`No gift ideas for "${String(v.only).trim()}". Check the spelling or clear the box.`);
      const rs = x => 'Rs ' + L.fmtLakh(x, 0);

      // Warnings: an open idea that was already given to the same person, or the same open idea listed twice.
      const warnings = [];
      const seen = new Map();
      for (const g of gifts) {
        if (g.status === 'given') continue;
        const k = key(g.person) + '|' + key(g.idea);
        const before = gifts.find(x => x.status === 'given' && key(x.person) === key(g.person) && key(x.idea) === key(g.idea));
        if (before) warnings.push(`${g.idea} for ${g.person}: already given before${before.occasion ? ' (' + before.occasion + ')' : ''}`);
        if (seen.has(k)) warnings.push(`${g.idea} for ${g.person} is listed twice`);
        seen.set(k, true);
      }

      const view = only ? gifts.filter(g => key(g.person) === only) : gifts;
      const open = view.filter(g => g.status !== 'given');
      const toBuy = view.filter(g => g.status === 'idea');
      const bought = view.filter(g => g.status === 'bought');
      const sum = list => list.reduce((a, g) => a + (g.price || 0), 0);
      const noPrice = open.filter(g => g.price === null).length;
      const people = [];
      for (const g of view) if (!people.some(p => key(p) === key(g.person))) people.push(g.person);

      const items = [
        { label: 'Still to buy', value: `${plural(toBuy.length, 'idea')}, ${rs(sum(toBuy))}` + (noPrice ? ` (${noPrice} without a price)` : ''), highlight: true },
        { label: 'Bought, waiting to give', value: `${plural(bought.length, 'gift')}, ${rs(sum(bought))}` },
        { label: 'People', value: String(people.length) }
      ];
      if (budget !== null && !only) {
        const left = budget - sum(open);
        items.push({ label: left >= 0 ? 'Budget left if you buy every idea' : 'Over budget if you buy every idea', value: rs(Math.abs(left)) + ` (${rs(sum(open))} of ${rs(budget)})`, highlight: left < 0 });
      }
      if (warnings.length) items.push({ label: 'Check', value: warnings.join('; '), highlight: true });

      const text = people.map(p => {
        const mine = view.filter(g => key(g.person) === key(p));
        return [`${p}`].concat(mine.map(g => `  ${g.status === 'given' ? '✓ given' : g.status === 'bought' ? '■ bought' : '□ idea'}  ${g.idea}${g.occasion ? ' (' + g.occasion + ')' : ''}${g.price === null ? '' : ' — ' + rs(g.price)}`)).join('\n');
      }).join('\n\n');
      return {
        items,
        table: { caption: 'By person', columns: ['Person', 'Ideas to buy', 'Cost to buy', 'Bought', 'Given before'],
          rows: people.map(p => { const mine = view.filter(g => key(g.person) === key(p)); const ib = mine.filter(g => g.status === 'idea');
            return [p, String(ib.length), rs(sum(ib)), String(mine.filter(g => g.status === 'bought').length), String(mine.filter(g => g.status === 'given').length)]; }) },
        text,
        filename: 'gift-ideas.txt',
        note: 'Keep given gifts in the list: they stop you giving the same thing twice.'
      };
    }
  };
  return { meta, spec };
});
