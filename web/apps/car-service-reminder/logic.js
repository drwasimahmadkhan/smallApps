(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'car-service-reminder', name: 'Car Service Reminder', tagline: 'Oil change and service intervals',
    features: ['Each item is due after so many km or so many months, whichever comes first',
      'Uses your average driving per month to estimate the date the km limit will be reached',
      'Overdue, due soon and OK at a glance, soonest first',
      'Example intervals for engine oil, filters, brake fluid, coolant, spark plugs and tyre rotation (change them to match your manual)',
      'Works for cars and motorbikes; saved in this browser only']
  };

  const DAYS_PER_MONTH = 365.25 / 12;

  function opt(value, label, o) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    return s === '' ? null : L.num(s, label, o);
  }

  /** When one item falls due. kmPerDay > 0 to estimate a date for the km limit. */
  function dueOf(item, odo, today, kmPerDay) {
    let kmLeft = null, kmDate = null, timeDate = null;
    if (item.everyKm !== null) {
      kmLeft = item.lastKm + item.everyKm - odo;
      if (kmLeft <= 0) kmDate = today;
      else if (kmPerDay > 0) kmDate = L.addDays(today, Math.floor(kmLeft / kmPerDay));
    }
    if (item.everyMonths !== null) timeDate = L.addMonths(item.lastDate, item.everyMonths);
    const dates = [kmDate, timeDate].filter(Boolean);
    const date = dates.length ? new Date(Math.min(...dates.map(d => d.getTime()))) : null;
    const by = !timeDate ? 'km' : !kmDate ? 'time' : kmDate.getTime() <= timeDate.getTime() ? 'km' : 'time';
    return { kmLeft, kmDate, timeDate, date, by };
  }

  const spec = {
    inputs: [
      { id: 'odo', label: 'Odometer now (km)', type: 'number', value: '45000' },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'perMonth', label: 'Average km you drive per month', type: 'number', value: '1000', help: 'Used to guess the date a km limit is reached. 0 if unknown.' },
      { id: 'warnDays', label: 'Warn me this many days before', type: 'number', value: '30' },
      { id: 'warnKm', label: 'Warn me this many km before', type: 'number', value: '500' },
      { id: 'items', label: 'Service items (example intervals: follow your owner\'s manual)', type: 'rows', rowName: 'item', columns: [
        { id: 'name', label: 'Item', placeholder: 'Engine oil' },
        { id: 'lastKm', label: 'Last done at (km)', type: 'number' },
        { id: 'lastDate', label: 'Last done on (YYYY-MM-DD)', placeholder: '2026-06-01' },
        { id: 'everyKm', label: 'Every (km)', type: 'number' },
        { id: 'everyMonths', label: 'Every (months)', type: 'number' }],
        value: [
          { name: 'Engine oil and oil filter', lastKm: '41000', lastDate: '2026-09-10', everyKm: '5000', everyMonths: '6' },
          { name: 'Air filter', lastKm: '34000', lastDate: '2026-03-01', everyKm: '10000', everyMonths: '12' },
          { name: 'Tyre rotation and balancing', lastKm: '38000', lastDate: '2026-05-20', everyKm: '10000', everyMonths: '12' },
          { name: 'Spark plugs', lastKm: '27000', lastDate: '2025-08-15', everyKm: '20000', everyMonths: '24' },
          { name: 'Brake fluid', lastKm: '20000', lastDate: '2025-01-05', everyKm: '40000', everyMonths: '24' },
          { name: 'Coolant', lastKm: '20000', lastDate: '2024-11-20', everyKm: '40000', everyMonths: '24' }] }
    ],
    compute(v) {
      const odo = L.num(v.odo, 'the odometer reading', { min: 0, max: 2000000 });
      const today = L.parseDate(v.today, 'today', { minYear: 1950, maxYear: 2200 });
      const perMonth = L.num(v.perMonth === '' ? '0' : v.perMonth, 'km per month', { min: 0, max: 50000 });
      const warnDays = L.num(v.warnDays === '' ? '0' : v.warnDays, 'warning days', { min: 0, max: 365, integer: true });
      const warnKm = L.num(v.warnKm === '' ? '0' : v.warnKm, 'warning km', { min: 0, max: 50000 });
      const kmPerDay = perMonth / DAYS_PER_MONTH;
      const rows = (v.items || []).filter(r => ['name', 'lastKm', 'lastDate', 'everyKm', 'everyMonths'].some(k => String(r[k] === undefined ? '' : r[k]).trim() !== ''));
      if (!rows.length) L.fail('Add at least one service item.');
      if (rows.length > 50) L.fail('Enter at most 50 service items.');
      const items = rows.map((r, i) => {
        const name = String(r.name || '').trim().slice(0, 60) || `Item ${i + 1}`;
        const everyKm = opt(r.everyKm, `${name}: every (km)`, { positive: true, max: 500000 });
        const everyMonths = opt(r.everyMonths, `${name}: every (months)`, { positive: true, max: 240, integer: true });
        if (everyKm === null && everyMonths === null) L.fail(`${name}: enter how often it is due, in km, months or both.`);
        const lastKm = opt(r.lastKm, `${name}: last done at (km)`, { min: 0, max: 2000000 });
        if (everyKm !== null && lastKm === null) L.fail(`${name}: enter the km reading when it was last done.`);
        if (lastKm !== null && lastKm > odo) L.fail(`${name}: last done at ${L.fmt(lastKm, 0)} km, which is more than the odometer now (${L.fmt(odo, 0)} km).`);
        const dateText = String(r.lastDate || '').trim();
        const lastDate = dateText ? L.parseDate(dateText, `${name}: last done on`, { minYear: 1950, maxYear: 2200 }) : null;
        if (everyMonths !== null && !lastDate) L.fail(`${name}: enter the date it was last done.`);
        if (lastDate && lastDate > today) L.fail(`${name}: the last service date is after today.`);
        return { name, everyKm, everyMonths, lastKm, lastDate };
      });
      const out = items.map(it => {
        const d = dueOf(it, odo, today, kmPerDay);
        const daysLeft = d.date ? L.daysBetween(today, d.date) : null;
        const overdue = (d.kmLeft !== null && d.kmLeft <= 0) || (d.timeDate && d.timeDate <= today);
        const soon = !overdue && ((d.kmLeft !== null && d.kmLeft <= warnKm) || (daysLeft !== null && daysLeft <= warnDays));
        return Object.assign({ it, daysLeft, status: overdue ? 'Overdue' : soon ? 'Due soon' : 'OK' }, d);
      });
      const rank = { Overdue: 0, 'Due soon': 1, OK: 2 };
      out.sort((a, b) => rank[a.status] - rank[b.status] || (a.date && b.date ? a.date - b.date : a.date ? -1 : b.date ? 1 : 0) || (a.kmLeft === null ? Infinity : a.kmLeft) - (b.kmLeft === null ? Infinity : b.kmLeft));
      const kmText = x => x.kmLeft === null ? '—' : x.kmLeft === 0 ? 'due now' : x.kmLeft < 0 ? `${L.fmt(-x.kmLeft, 0)} km over` : `${L.fmt(x.kmLeft, 0)} km`;
      const dateText = x => {
        if (!x.date) return 'set km per month to estimate';
        const est = x.by === 'km' && x.kmLeft > 0 ? ' (estimate)' : '';
        return L.formatDate(x.date) + est;
      };
      const first = out[0];
      const firstText = first.status === 'Overdue'
        ? `${first.it.name}: overdue${first.kmLeft !== null && first.kmLeft < 0 ? ` by ${L.fmt(-first.kmLeft, 0)} km` : first.kmLeft === 0 ? ' (km limit reached)' : ''}${first.timeDate && first.timeDate <= today ? `${first.kmLeft !== null && first.kmLeft <= 0 ? ' and' : ''} since ${L.longDate(first.timeDate)}` : ''}`
        : `${first.it.name}: ` + [first.date ? `by ${L.longDate(first.date)}${first.by === 'km' ? ' (estimated from your driving)' : ''}` : '', first.kmLeft !== null ? `in ${L.fmt(first.kmLeft, 0)} km` : ''].filter(Boolean).join(', or ');
      const n = s => out.filter(x => x.status === s).length;
      return {
        items: [
          { label: 'Next due', value: firstText },
          { label: 'Overdue', value: String(n('Overdue')) },
          { label: 'Due soon', value: `${n('Due soon')} (within ${warnDays} days or ${L.fmt(warnKm, 0)} km)` },
          { label: 'Odometer now', value: `${L.fmt(odo, 0)} km` }
        ],
        table: {
          caption: 'Service items, soonest first',
          columns: ['Item', 'Due at (km)', 'Km left', 'Due by date', 'Days left', 'Status'],
          rows: out.map(x => [x.it.name, x.it.everyKm === null ? '—' : L.fmt(x.it.lastKm + x.it.everyKm, 0), kmText(x), dateText(x), x.daysLeft === null ? '—' : String(x.daysLeft), x.status])
        },
        note: 'Each item is due at the km limit or the time limit, whichever comes first. The intervals given are common examples, not your car\'s: use the owner\'s manual or your mechanic\'s advice. Dates from km are estimates from your average driving.'
      };
    }
  };
  return { meta, spec, dueOf };
});
