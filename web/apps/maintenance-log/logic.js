(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'maintenance-log', name: 'Maintenance Log', tagline: 'Home and car service history',
    features: ['One log for the car, bike, AC, generator, UPS, water tank and more', 'Repeat every so many months and/or kilometres',
      'What is overdue or due soon, by date or by odometer', 'Spending in the last 12 months and per item', 'Full history grouped by item, ready to print or copy'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const key = s => String(s).trim().toLowerCase().replace(/\s+/g, ' ');
  const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
  const kmText = n => L.fmt(n, 0) + ' km';

  /** "Car: 46,500" lines -> Map(item key -> km). */
  function readOdometers(text) {
    const out = new Map();
    L.lines(text).map(s => s.trim()).filter(Boolean).forEach((line, i) => {
      const m = /^(.+?)\s*[:=]\s*(.+)$/.exec(line);
      if (!m) L.fail(`Odometer line ${i + 1} should look like "Car: 46,500".`);
      out.set(key(m[1]), L.num(m[2].replace(/\s*km$/i, ''), `the odometer for ${m[1].trim()}`, { min: 0, max: 1e7 }));
    });
    return out;
  }

  const spec = {
    inputs: [
      { id: 'log', label: 'Service history', type: 'rows', rowName: 'record', columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'item', label: 'Item', placeholder: 'Car, AC, Generator' }, { id: 'work', label: 'Work done', placeholder: 'Oil change' },
        { id: 'cost', label: 'Cost (Rs)', type: 'number' }, { id: 'odo', label: 'Odometer km (vehicles)', type: 'number' },
        { id: 'months', label: 'Repeat every (months)', type: 'number' }, { id: 'km', label: 'Repeat every (km)', type: 'number' }],
        value: [
          { date: '2026-04-01', item: 'Car', work: 'Oil change', cost: '9000', odo: '35500', months: '4', km: '5000' },
          { date: '2026-08-01', item: 'Car', work: 'Oil change', cost: '9500', odo: '40000', months: '4', km: '5000' },
          { date: '2026-04-10', item: 'AC', work: 'Service', cost: '3500', odo: '', months: '6', km: '' },
          { date: '2026-11-20', item: 'Generator', work: 'Service', cost: '6000', odo: '', months: '3', km: '' },
          { date: '2025-11-01', item: 'Car', work: 'Tyres', cost: '48000', odo: '20000', months: '', km: '40000' },
          { date: '2026-12-05', item: 'Water tank', work: 'Cleaning', cost: '2000', odo: '', months: '6', km: '' }] },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'odos', label: 'Odometer now (one per line, Item: km)', type: 'textarea', rows: 3, value: 'Car: 46,500', help: 'Used for services that repeat by kilometres.' },
      { id: 'soon', label: 'Call it "due soon" within (days)', type: 'number', value: '30' }
    ],
    compute(v) {
      const today = L.parseDate(v.today, 'today', { minYear: 1950, maxYear: 2200 });
      const soon = L.num(v.soon, 'Due soon days', { integer: true, min: 0, max: 365 });
      const odos = readOdometers(v.odos);
      const rows = (v.log || []).filter(r => !['date', 'item', 'work', 'cost', 'odo', 'months', 'km'].every(k => blank(r[k])));
      if (!rows.length) L.fail('Add at least one service record.');
      if (rows.length > 2000) L.fail('Enter at most 2,000 records.');
      const recs = rows.map((r, i) => {
        const n = `Row ${i + 1}`;
        if (blank(r.item)) L.fail(`${n}: name the item (car, AC, generator...).`);
        const date = L.parseDate(r.date, `${n} date`, { minYear: 1950, maxYear: 2200 });
        if (date > today) L.fail(`${n}: the date is after today. Log work once it is done.`);
        return {
          date, item: String(r.item).trim(), work: String(r.work || '').trim() || 'Service',
          cost: blank(r.cost) ? 0 : L.num(r.cost, `${n} cost`, { min: 0, max: 1e9 }),
          odo: blank(r.odo) ? null : L.num(r.odo, `${n} odometer`, { min: 0, max: 1e7 }),
          months: blank(r.months) ? null : L.num(r.months, `${n} repeat every (months)`, { integer: true, min: 1, max: 240 }),
          km: blank(r.km) ? null : L.num(r.km, `${n} repeat every (km)`, { min: 1, max: 1e6 })
        };
      }).sort((a, b) => a.date - b.date);

      // The latest record of each item + work decides when it is next due.
      const latest = new Map();
      for (const r of recs) latest.set(key(r.item) + '|' + key(r.work), r);
      const due = [];
      for (const r of latest.values()) {
        if (r.months === null && r.km === null) continue;
        if (r.km !== null && r.odo === null) L.fail(`${r.item} ${r.work} repeats every ${kmText(r.km)}, so its latest record (${L.formatDate(r.date)}) needs the odometer reading.`);
        const d = { r, date: r.months !== null ? L.addMonths(r.date, r.months) : null, atKm: r.km !== null ? r.odo + r.km : null };
        d.days = d.date ? L.daysBetween(today, d.date) : null;
        const now = odos.get(key(r.item));
        if (now !== undefined && d.atKm !== null && now < r.odo) L.fail(`The odometer for ${r.item} (${kmText(now)}) is lower than the reading logged on ${L.formatDate(r.date)} (${kmText(r.odo)}).`);
        d.kmLeft = d.atKm !== null && now !== undefined ? d.atKm - now : null;
        const kmSoon = r.km !== null ? Math.max(500, r.km * 0.1) : 0;
        d.rank = (d.days !== null && d.days < 0) || (d.kmLeft !== null && d.kmLeft < 0) ? 0 : (d.days !== null && d.days <= soon) || (d.kmLeft !== null && d.kmLeft <= kmSoon) ? 1 : 2;
        due.push(d);
      }
      due.sort((a, b) => a.rank - b.rank || (a.days === null ? 1e9 : a.days) - (b.days === null ? 1e9 : b.days));
      const status = d => {
        const parts = [];
        if (d.days !== null) parts.push(d.days < 0 ? `${plural(-d.days, 'day')} late` : d.days === 0 ? 'due today' : `in ${plural(d.days, 'day')}`);
        if (d.kmLeft !== null) parts.push(d.kmLeft < 0 ? `${kmText(-d.kmLeft)} over` : `${kmText(d.kmLeft)} to go`);
        else if (d.atKm !== null) parts.push('add today\'s odometer to check km');
        return (d.rank === 0 ? 'OVERDUE: ' : d.rank === 1 ? 'Due soon: ' : '') + parts.join(', ');
      };

      const yearAgo = L.addMonths(today, -12);
      const total = recs.reduce((a, r) => a + r.cost, 0);
      const lastYear = recs.filter(r => r.date > yearAgo).reduce((a, r) => a + r.cost, 0);
      const rs = x => 'Rs ' + L.fmtLakh(x, 0);
      const overdue = due.filter(d => d.rank === 0), dueSoon = due.filter(d => d.rank === 1);
      const items = [
        { label: 'Overdue', value: overdue.length ? overdue.map(d => `${d.r.item} ${d.r.work.toLowerCase()}`).join(', ') : 'nothing', highlight: overdue.length > 0 },
        { label: `Due within ${plural(soon, 'day')}`, value: dueSoon.length ? dueSoon.map(d => `${d.r.item} ${d.r.work.toLowerCase()}`).join(', ') : 'nothing' },
        { label: 'Spent in the last 12 months', value: rs(lastYear) },
        { label: 'Spent in all records', value: `${rs(total)} on ${plural(recs.length, 'job')}` }
      ];
      const byItem = [];
      for (const r of recs) { const k = key(r.item); let g = byItem.find(x => x.k === k); if (!g) { g = { k, name: r.item, list: [] }; byItem.push(g); } g.list.push(r); }
      const text = byItem.map(g => `${g.name} (${rs(g.list.reduce((a, r) => a + r.cost, 0))})\n` +
        g.list.slice().reverse().map(r => `  ${L.formatDate(r.date)}  ${r.work}${r.odo !== null ? ' at ' + kmText(r.odo) : ''} — ${rs(r.cost)}`).join('\n')).join('\n\n');
      return {
        items,
        table: { caption: 'Next service', columns: ['Item', 'Work', 'Last done', 'Next due', 'Status'],
          rows: due.map(d => [d.r.item, d.r.work, L.formatDate(d.r.date) + (d.r.odo !== null ? ' at ' + kmText(d.r.odo) : ''),
            [d.date ? L.formatDate(d.date) : '', d.atKm !== null ? kmText(d.atKm) : ''].filter(Boolean).join(' or '), status(d)]) },
        text,
        filename: 'maintenance-log.txt',
        note: 'A job is due at whichever comes first, the date or the kilometres. By km it counts as due soon within 10% of the interval (at least 500 km).'
      };
    }
  };
  return { meta, spec, readOdometers };
});
