(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'pet-care-tracker', name: 'Pet Care Tracker', tagline: 'Feeding, vaccines and vet visits',
    features: ['Feeding: grams a day, how long a bag of food lasts, when it runs out and the food cost per month',
      'Vaccines, deworming, flea and tick treatment, vet visits and grooming for each pet', 'Repeat every so many months: shows what is overdue and what is due in the next 2 weeks',
      'Care spending in the last 12 months', 'History for each pet to show the vet'] };

  const KINDS = { vaccine: 'Vaccine', deworm: 'Deworming', flea: 'Flea / tick', vet: 'Vet visit', groom: 'Grooming', other: 'Other' };
  const SOON = 14;
  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const key = s => String(s).trim().toLowerCase().replace(/\s+/g, ' ');
  const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;

  /** How long a bag lasts: grams per day and whole days of food. */
  function feeding(gramsPerMeal, meals, pets, bagKg) {
    const perDay = gramsPerMeal * meals * pets;
    return { perDay, days: Math.floor(bagKg * 1000 / perDay + 1e-9) };
  }

  const spec = {
    inputs: [
      { id: 'grams', label: 'Food per meal per pet (grams)', type: 'number', value: '100', help: 'The bag\'s feeding chart gives grams for your pet\'s weight.' },
      { id: 'meals', label: 'Meals per day', type: 'number', value: '2' },
      { id: 'pets', label: 'Pets eating this food', type: 'number', value: '1' },
      { id: 'bag', label: 'Bag size (kg)', type: 'number', value: '3' },
      { id: 'price', label: 'Bag price (Rs)', type: 'number', value: '4500' },
      { id: 'opened', label: 'Bag opened on (optional)', type: 'date', value: '2026-12-10' },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'care', label: 'Care records', type: 'rows', rowName: 'record', columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'pet', label: 'Pet' },
        { id: 'kind', label: 'Type', type: 'select', value: 'vaccine', options: Object.keys(KINDS).map(k => ({ value: k, label: KINDS[k] })) },
        { id: 'what', label: 'Details', placeholder: 'Rabies, checkup' }, { id: 'every', label: 'Repeat every (months)', type: 'number' }, { id: 'cost', label: 'Cost (Rs)', type: 'number' }],
        value: [
          { date: '2025-12-20', pet: 'Bruno', kind: 'vaccine', what: 'Rabies', every: '12', cost: '2500' },
          { date: '2026-09-01', pet: 'Bruno', kind: 'deworm', what: '', every: '3', cost: '600' },
          { date: '2026-11-25', pet: 'Bruno', kind: 'flea', what: 'Spot-on', every: '1', cost: '1200' },
          { date: '2026-10-15', pet: 'Mano', kind: 'vet', what: 'Checkup', every: '', cost: '2000' },
          { date: '2026-06-10', pet: 'Mano', kind: 'vaccine', what: 'FVRCP', every: '12', cost: '3000' }] }
    ],
    compute(v) {
      const today = L.parseDate(v.today, 'today', { minYear: 1950, maxYear: 2200 });
      const grams = L.num(v.grams, 'Food per meal', { positive: true, max: 5000 });
      const meals = L.num(v.meals, 'Meals per day', { integer: true, min: 1, max: 10 });
      const pets = L.num(v.pets, 'Pets eating this food', { integer: true, min: 1, max: 100 });
      const bag = L.num(v.bag, 'Bag size', { positive: true, max: 100 });
      const price = blank(v.price) ? null : L.num(v.price, 'Bag price', { min: 0, max: 1e7 });
      const f = feeding(grams, meals, pets, bag);
      if (f.days < 1) L.fail(`A ${L.fmtSmart(bag, 2)} kg bag is less than one day of food at ${L.fmt(f.perDay, 0)} g a day. Check the grams and the bag size.`);
      const rs = x => 'Rs ' + L.fmtLakh(x, 0);
      const items = [
        { label: 'Food a day', value: `${L.fmtSmart(f.perDay, 1)} g (${meals} × ${L.fmtSmart(grams, 1)} g${pets > 1 ? ` × ${pets} pets` : ''})` },
        { label: 'One bag lasts', value: plural(f.days, 'day') }
      ];
      if (!blank(v.opened)) {
        const opened = L.parseDate(v.opened, 'the date the bag was opened', { minYear: 1950, maxYear: 2200 });
        if (opened > today) L.fail('The bag was opened after today? Check the date.');
        const out = L.addDays(opened, f.days);
        const left = L.daysBetween(today, out);
        items.push({ label: 'Food runs out', value: left > 0 ? `${L.formatDate(out)}, in ${plural(left, 'day')}` : left === 0 ? 'today: buy a new bag' : `${L.formatDate(out)}: the bag should be empty already (${plural(-left, 'day')} ago)`, highlight: left <= 3 });
      }
      if (price !== null) items.push({ label: 'Food cost', value: `${rs(price * f.perDay / (bag * 1000))} a day, ${rs(price * f.perDay / (bag * 1000) * 30)} per 30 days` });

      const rows = (v.care || []).filter(r => !['date', 'pet', 'what', 'every', 'cost'].every(k => blank(r[k])));
      if (rows.length > 2000) L.fail('Enter at most 2,000 care records.');
      const recs = rows.map((r, i) => {
        const n = `Care row ${i + 1}`;
        if (blank(r.pet)) L.fail(`${n}: which pet?`);
        const kind = String(r.kind || 'other');
        L.choice(KINDS, kind, `${n} type`);
        const date = L.parseDate(r.date, `${n} date`, { minYear: 1950, maxYear: 2200 });
        if (date > today) L.fail(`${n}: the date is after today. Add care once it is done.`);
        return { date, pet: String(r.pet).trim(), kind, what: String(r.what || '').trim(),
          every: blank(r.every) ? null : L.num(r.every, `${n} repeat every (months)`, { integer: true, min: 1, max: 60 }),
          cost: blank(r.cost) ? 0 : L.num(r.cost, `${n} cost`, { min: 0, max: 1e8 }) };
      }).sort((a, b) => a.date - b.date);
      const latest = new Map();
      for (const r of recs) latest.set([key(r.pet), r.kind, key(r.what)].join('|'), r);
      const due = [...latest.values()].filter(r => r.every !== null).map(r => {
        const next = L.addMonths(r.date, r.every);
        return { r, next, days: L.daysBetween(today, next) };
      }).sort((a, b) => a.days - b.days);
      const label = r => `${r.pet}: ${KINDS[r.kind].toLowerCase()}${r.what ? ' (' + r.what + ')' : ''}`;
      const overdue = due.filter(d => d.days < 0), soon = due.filter(d => d.days >= 0 && d.days <= SOON);
      const yearAgo = L.addMonths(today, -12);
      items.push({ label: 'Overdue care', value: overdue.length ? overdue.map(d => label(d.r)).join(', ') : 'nothing', highlight: overdue.length > 0 });
      items.push({ label: `Due in the next ${SOON} days`, value: soon.length ? soon.map(d => `${label(d.r)} on ${L.formatDate(d.next)}`).join(', ') : 'nothing' });
      items.push({ label: 'Care spending, last 12 months', value: rs(recs.filter(r => r.date > yearAgo).reduce((a, r) => a + r.cost, 0)) });

      const petsSeen = [];
      for (const r of recs) if (!petsSeen.some(p => key(p) === key(r.pet))) petsSeen.push(r.pet);
      const text = petsSeen.map(p => `${p}\n` + recs.filter(r => key(r.pet) === key(p)).slice().reverse()
        .map(r => `  ${L.formatDate(r.date)}  ${KINDS[r.kind]}${r.what ? ': ' + r.what : ''}${r.cost ? ' — ' + rs(r.cost) : ''}`).join('\n')).join('\n\n');
      return {
        items,
        table: { caption: 'Next care due', columns: ['Pet', 'Care', 'Last done', 'Next due', 'Status'],
          rows: due.map(d => [d.r.pet, KINDS[d.r.kind] + (d.r.what ? ': ' + d.r.what : ''), L.formatDate(d.r.date), L.formatDate(d.next),
            d.days < 0 ? `OVERDUE by ${plural(-d.days, 'day')}` : d.days === 0 ? 'due today' : d.days <= SOON ? `soon: in ${plural(d.days, 'day')}` : `in ${plural(d.days, 'day')}`]) },
        text: text || 'No care records yet.',
        filename: 'pet-care-history.txt',
        note: 'Follow your vet\'s schedule: puppies and kittens need boosters weeks apart, which you can log as they happen.'
      };
    }
  };
  return { meta, spec, feeding };
});
