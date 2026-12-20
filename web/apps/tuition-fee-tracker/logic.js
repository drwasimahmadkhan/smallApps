(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'tuition-fee-tracker', name: 'Tuition Fee Tracker', tagline: 'Track tutor payments',
    features: ['Tutors paid a fixed monthly fee, per class or per hour', 'Fee due, paid and balance for each tutor, carried over the months', 'What is due and paid in any one month', 'Real cost per class, even for a fixed monthly fee']
  };

  const BASIS = { monthly: 'Fixed monthly fee', class: 'Per class', hour: 'Per hour' };
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  const rs = n => 'Rs ' + L.fmt(n, 0);
  function monthOk(s, label) {
    const m = /^(\d{4})-(\d{2})$/.exec(String(s || '').trim());
    if (!m || +m[2] < 1 || +m[2] > 12 || +m[1] < 1950 || +m[1] > 2200) L.fail(`Enter ${label} as YYYY-MM, for example 2026-12.`);
    return m[0];
  }

  const spec = {
    inputs: [
      { id: 'log', label: 'Tutor fees by month', type: 'rows', rowName: 'month', columns: [
        { id: 'month', label: 'Month (YYYY-MM)', placeholder: '2026-12' },
        { id: 'tutor', label: 'Tutor / subject', placeholder: 'Sir Usman (Maths)' },
        { id: 'basis', label: 'Paid', type: 'select', value: 'monthly', options: Object.keys(BASIS).map(k => ({ value: k, label: BASIS[k] })) },
        { id: 'rate', label: 'Fee (Rs)', type: 'number' },
        { id: 'classes', label: 'Classes or hours taken', type: 'number' },
        { id: 'paid', label: 'Paid (Rs)', type: 'number', value: '0' }],
        value: [
          { month: '2026-11', tutor: 'Sir Usman (Maths)', basis: 'monthly', rate: '8000', classes: '16', paid: '8000' },
          { month: '2026-11', tutor: 'Miss Hina (Quran)', basis: 'class', rate: '500', classes: '20', paid: '10000' },
          { month: '2026-12', tutor: 'Sir Usman (Maths)', basis: 'monthly', rate: '8000', classes: '14', paid: '0' },
          { month: '2026-12', tutor: 'Miss Hina (Quran)', basis: 'class', rate: '500', classes: '18', paid: '5000' },
          { month: '2026-12', tutor: 'Physics academy', basis: 'hour', rate: '1200', classes: '10', paid: '12000' }] },
      { id: 'show', label: 'Month to show (YYYY-MM, blank = latest)', type: 'text', value: '' }
    ],
    compute(v) {
      const rows = (v.log || []).filter(r => ['month', 'tutor', 'rate', 'classes', 'paid'].some(k => !blank(r[k]) && !(k === 'paid' && String(r[k]).trim() === '0')));
      if (!rows.length) L.fail('Add at least one tutor with a month and a fee.');
      if (rows.length > 3000) L.fail('Enter at most 3,000 rows.');
      const tutors = new Map(), seen = new Set();
      const entries = rows.map((r, i) => {
        const n = i + 1, month = monthOk(r.month, `the month on row ${n}`);
        const name = String(r.tutor || '').trim();
        if (!name) L.fail(`Row ${n} needs the tutor\u2019s name.`);
        const key = name.toLowerCase();
        if (seen.has(month + '|' + key)) L.fail(`${name} appears twice for ${month}. Use one row per tutor per month.`);
        seen.add(month + '|' + key);
        const basis = L.choice(BASIS, blank(r.basis) ? 'monthly' : String(r.basis), `way ${name} is paid`);
        const rate = L.num(r.rate, `the fee for ${name} in ${month}`, { min: 0, max: 1e7 });
        const unit = basis === BASIS.hour ? 'hours' : 'classes';
        const classes = blank(r.classes) ? (basis === BASIS.monthly ? null : L.fail(`Enter the ${unit} ${name} took in ${month}.`))
          : L.num(r.classes, `the ${unit} for ${name} in ${month}`, { min: 0, max: 744 });
        if (classes !== null && basis !== BASIS.hour && !Number.isInteger(classes)) L.fail(`The classes for ${name} in ${month} must be a whole number.`);
        const due = basis === BASIS.monthly ? rate : rate * classes;
        const paid = L.num(blank(r.paid) ? '0' : r.paid, `the amount paid to ${name} in ${month}`, { min: 0, max: 1e8 });
        if (!tutors.has(key)) tutors.set(key, { name, due: 0, paid: 0, classes: 0, months: new Set(), counted: 0 });
        const t = tutors.get(key);
        t.due += due; t.paid += paid; t.months.add(month);
        if (classes !== null) { t.classes += classes; t.counted += due; }
        return { month, key, name, due, paid };
      });
      const months = [...new Set(entries.map(e => e.month))].sort();
      const show = blank(v.show) ? months[months.length - 1] : monthOk(v.show, 'the month to show');
      const now = entries.filter(e => e.month === show);
      const list = [...tutors.values()];
      const owed = L.sum(list.map(t => Math.max(0, t.due - t.paid))), ahead = L.sum(list.map(t => Math.max(0, t.paid - t.due)));
      const owing = list.filter(t => t.due - t.paid > 0.5);
      const items = [
        { label: 'Still to pay tutors (all months)', value: rs(owed) + (owing.length ? ` to ${owing.map(t => t.name).join(', ')}` : '') },
        { label: `Fees for ${show}`, value: rs(L.sum(now.map(e => e.due))) },
        { label: `Paid for ${show}`, value: rs(L.sum(now.map(e => e.paid))) },
        { label: 'Spent on tuition so far', value: `${rs(L.sum(list.map(t => t.paid)))} over ${months.length} month${months.length === 1 ? '' : 's'}` }
      ];
      if (ahead > 0.5) items.push({ label: 'Paid in advance', value: rs(ahead) });
      const status = t => { const b = t.due - t.paid; return Math.abs(b) < 0.5 ? 'Paid up' : b > 0 ? `Owe ${rs(b)}` : `${rs(-b)} in advance`; };
      return {
        items,
        bars: list.map(t => ({ label: t.name, value: L.round(t.due, 0), display: rs(t.due) })),
        table: { caption: 'Each tutor, all months', columns: ['Tutor', 'Months', 'Classes/hours', 'Fees due', 'Paid', 'Status', 'Cost per class/hour'],
          rows: list.map(t => [t.name, String(t.months.size), t.classes ? L.fmtSmart(t.classes, 2) : '—', rs(t.due), rs(t.paid), status(t), t.classes ? rs(t.counted / t.classes) : '—']) },
        note: 'A fixed monthly fee is due in full for the month whatever the number of classes. Cost per class divides fees by the classes you recorded.'
      };
    }
  };
  return { meta, spec };
});
