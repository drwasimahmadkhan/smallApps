(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'bill-reminder-planner', name: 'Bill Reminder Planner', tagline: 'List recurring bills with due dates and a monthly calendar',
    features: ['Bills that repeat monthly, every 2, 3 or 6 months, yearly or once', 'Calendar of the month with every due day marked', 'Reminder date a set number of days before each bill', 'Total due this month and the average to set aside each month', 'A bill due on the 31st falls on the last day of shorter months']
  };

  const NUM_RE = /^[-+]?(\d[\d,]*\.?\d*|\.\d+)$/;
  function dec(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !NUM_RE.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, opts);
  }

  const REPEATS = { '1': 'Monthly', '2': 'Every 2 months', '3': 'Every 3 months', '6': 'Every 6 months', '12': 'Yearly', '0': 'Once' };
  const SHORT = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  /** Date the bill falls due in month (y, m0), or null. Counted from the first due date so 31st stays 31st where it can. */
  function dueIn(bill, y, m0) {
    const f = bill.first;
    const d = (y * 12 + m0) - (f.getUTCFullYear() * 12 + f.getUTCMonth());
    if (d < 0) return null;
    if (bill.every === 0) return d === 0 ? f : null;
    if (d % bill.every !== 0) return null;
    return L.addMonths(f, d);
  }

  /** Text calendar of the month. `marks` maps day number -> marker character. */
  function calendar(y, m0, marks, mondayFirst) {
    const days = L.daysInMonth(y, m0);
    const firstDow = new Date(Date.UTC(y, m0, 1)).getUTCDay();
    const offset = mondayFirst ? (firstDow + 6) % 7 : firstDow;
    const order = mondayFirst ? [1, 2, 3, 4, 5, 6, 0] : [0, 1, 2, 3, 4, 5, 6];
    const lines = [`${L.MONTHS[m0]} ${y}`, order.map(i => SHORT[i].padStart(4)).join('')];
    let row = '    '.repeat(offset);
    for (let d = 1; d <= days; d++) {
      row += (String(d) + (marks[d] || ' ')).padStart(4);
      if ((offset + d) % 7 === 0 || d === days) { lines.push(row.replace(/\s+$/, '')); row = ''; }
    }
    return lines.join('\n');
  }

  const spec = {
    inputs: [
      { id: 'bills', label: 'Bills', type: 'rows', rowName: 'bill', columns: [
        { id: 'name', label: 'Bill', placeholder: 'K-Electric' },
        { id: 'amount', label: 'Amount', type: 'number' },
        { id: 'first', label: 'First due date (YYYY-MM-DD)', placeholder: '2026-01-10' },
        { id: 'every', label: 'Repeats', type: 'select', value: '1', options: Object.keys(REPEATS).map(k => ({ value: k, label: REPEATS[k] })) }],
        value: [
          { name: 'K-Electric', amount: '8000', first: '2026-01-10', every: '1' },
          { name: 'Sui gas', amount: '2500', first: '2026-01-15', every: '1' },
          { name: 'PTCL internet', amount: '3500', first: '2026-01-05', every: '1' },
          { name: 'School fee', amount: '15000', first: '2026-01-10', every: '1' },
          { name: 'Water board', amount: '1800', first: '2026-01-20', every: '3' },
          { name: 'Car insurance', amount: '45000', first: '2026-03-01', every: '12' }] },
      { id: 'month', label: 'Month to show (YYYY-MM)', type: 'text', value: () => L.todayISO().slice(0, 7) },
      { id: 'remind', label: 'Remind me this many days before', type: 'number', value: '3' },
      { id: 'weekStart', label: 'Week starts on', type: 'select', value: 'mon', options: [{ value: 'mon', label: 'Monday' }, { value: 'sun', label: 'Sunday' }] }
    ],
    compute(v) {
      const mm = /^(\d{4})-(\d{2})$/.exec(String(v.month || '').trim());
      if (!mm || +mm[2] < 1 || +mm[2] > 12) L.fail('Enter the month as YYYY-MM, for example 2026-12.');
      const y = +mm[1], m0 = +mm[2] - 1;
      if (y < 1900 || y > 2200) L.fail('Choose a year between 1900 and 2200.');
      const remind = dec(v.remind === '' ? '0' : v.remind, 'Reminder days', { min: 0, max: 60, integer: true });
      const rows = (v.bills || []).filter(b => ['name', 'amount', 'first'].some(k => String(b[k] === undefined ? '' : b[k]).trim() !== ''));
      if (!rows.length) L.fail('Add at least one bill with an amount and a first due date.');
      if (rows.length > 200) L.fail('Enter at most 200 bills.');
      const bills = rows.map((b, i) => {
        const name = String(b.name || '').trim() || `Bill ${i + 1}`;
        const every = String(b.every === undefined || b.every === '' ? '1' : b.every);
        if (!Object.prototype.hasOwnProperty.call(REPEATS, every)) L.fail(`${name}: choose how often it repeats.`);
        return { name, amount: dec(b.amount, `${name} amount`, { min: 0, max: 1e12 }), first: L.parseDate(b.first, `${name} first due date`), every: Number(every) };
      });
      const due = bills.map(b => ({ b, date: dueIn(b, y, m0) })).filter(x => x.date).sort((a, c) => a.date - c.date || a.b.name.localeCompare(c.b.name));
      const total = L.sum(due.map(x => x.b.amount));
      const setAside = L.sum(bills.filter(b => b.every > 0).map(b => b.amount / b.every));
      const marks = {};
      for (const x of due) marks[x.date.getUTCDate()] = '*';
      const biggest = due.reduce((a, x) => (!a || x.b.amount > a.b.amount ? x : a), null);
      const once = bills.filter(b => b.every === 0).length;
      return {
        items: [
          { label: `Total due in ${L.MONTHS[m0]} ${y}`, value: L.fmt(total) },
          { label: 'Bills due this month', value: String(due.length) },
          { label: 'Set aside each month (average of repeating bills)', value: L.fmt(setAside) + (once ? ` (excludes ${once} one-time bill${once === 1 ? '' : 's'})` : '') },
          { label: 'Biggest bill this month', value: biggest ? `${biggest.b.name}: ${L.fmt(biggest.b.amount)} on ${biggest.date.getUTCDate()} ${L.MONTHS[m0]}` : 'none' }
        ],
        text: calendar(y, m0, marks, v.weekStart !== 'sun') + '\n\n* = a bill is due' + (due.length ? '\n\n' + due.map(x => `${String(x.date.getUTCDate()).padStart(2)}  ${x.b.name}: ${L.fmt(x.b.amount)}`).join('\n') : '\n\nNo bills due this month.'),
        filename: `bills-${mm[1]}-${mm[2]}.txt`,
        table: due.length ? {
          caption: 'Bills due this month',
          columns: ['Due date', 'Day', 'Bill', 'Amount', 'Repeats', 'Remind on'],
          rows: due.map(x => [L.formatDate(x.date), L.WEEKDAYS[x.date.getUTCDay()], x.b.name, L.fmt(x.b.amount), REPEATS[String(x.b.every)], L.formatDate(L.addDays(x.date, -remind))])
        } : undefined
      };
    }
  };
  return { meta, spec, dueIn, calendar };
});
