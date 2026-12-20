(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'employee-leave-tracker', name: 'Employee Leave Tracker', tagline: 'Leave balance per employee',
    features: ['Annual, casual and sick leave allowance per employee, with annual leave carried forward', 'Leave records from one date to another, or half days', 'Counts only working days: Monday to Friday, Monday to Saturday, or every day', 'Skips public holidays you list and days outside the leave year', 'Flags anyone over their allowance and overlapping records'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();
  const WEEK = { monfri: 'Monday to Friday', monsat: 'Monday to Saturday', all: 'Every day (calendar days)' };
  const TYPES = { annual: 'Annual', casual: 'Casual', sick: 'Sick', unpaid: 'Unpaid' };
  const PART = { full: 'Full day(s)', half: 'Half day' };

  function days(x, label) {
    const n = L.num(x, label, { min: 0, max: 366 });
    if (Math.abs(n * 2 - Math.round(n * 2)) > 1e-9) L.fail(`${L.sentence(label)} must be whole or half days.`);
    return n;
  }

  function isWorkday(d, week, holidays) {
    const w = d.getUTCDay();
    if (week === 'monfri' && (w === 0 || w === 6)) return false;
    if (week === 'monsat' && w === 0) return false;
    return !holidays.has(L.formatDate(d));
  }

  /** Leave used and left for each employee in the leave year. */
  function balances(v) {
    const year = L.num(v.year, 'Leave year', { integer: true, min: 2000, max: 2100 });
    L.choice(WEEK, v.week, 'working week');
    const start = L.parseDate(`${year}-01-01`), end = L.parseDate(`${year}-12-31`);
    const holidays = new Set(String(v.holidays || '').split(/[\s,;]+/).filter(Boolean).map(h => L.formatDate(L.parseDate(h, `holiday "${h}"`))));
    if (holidays.size > 100) L.fail('List at most 100 holidays.');
    const staff = (v.employees || []).filter(r => !['name', 'annual', 'casual', 'sick', 'carried'].every(k => blank(r[k])));
    if (!staff.length) L.fail('Add at least one employee.');
    if (staff.length > 300) L.fail('Use at most 300 employees.');
    const byName = new Map();
    const people = staff.map((r, i) => {
      const name = clean(r.name);
      if (!name) L.fail(`Employee line ${i + 1}: enter a name.`);
      if (name.length > 60) L.fail(`Employee line ${i + 1}: keep the name under 60 characters.`);
      if (byName.has(name.toLowerCase())) L.fail(`"${name}" is listed twice in the employees.`);
      const p = { name, allow: { annual: days(r.annual || 0, `${name}'s annual leave`) + (blank(r.carried) ? 0 : days(r.carried, `${name}'s carried forward days`)), casual: days(r.casual || 0, `${name}'s casual leave`), sick: days(r.sick || 0, `${name}'s sick leave`) },
        used: { annual: 0, casual: 0, sick: 0, unpaid: 0 }, taken: new Map() };
      byName.set(name.toLowerCase(), p);
      return p;
    });
    const recs = (v.leaves || []).filter(r => !['employee', 'from', 'to'].every(k => blank(r[k])));
    if (recs.length > 3000) L.fail('Use at most 3,000 leave records.');
    let counted = 0;
    recs.forEach((r, i) => {
      const n = `Leave line ${i + 1}`;
      const p = byName.get(clean(r.employee).toLowerCase());
      if (!p) L.fail(`${n}: "${clean(r.employee)}" is not in the employee list.`);
      const type = r.type || 'annual';
      L.choice(TYPES, type, `leave type on line ${i + 1}`);
      L.choice(PART, r.part || 'full', `full or half day on line ${i + 1}`);
      const from = L.parseDate(r.from, `the start date on leave line ${i + 1}`);
      const to = blank(r.to) ? from : L.parseDate(r.to, `the end date on leave line ${i + 1}`);
      if (to < from) L.fail(`${n}: the end date is before the start date.`);
      if (L.daysBetween(from, to) > 365) L.fail(`${n}: a leave longer than a year needs checking.`);
      if (r.part === 'half' && to > from) L.fail(`${n}: a half day must start and end on the same date.`);
      const weight = r.part === 'half' ? 0.5 : 1;
      for (let d = from; d <= to; d = L.addDays(d, 1)) {
        if (d < start || d > end || !isWorkday(d, v.week, holidays)) continue;
        const key = L.formatDate(d);
        const before = p.taken.get(key) || 0;
        if (before + weight > 1) L.fail(`${p.name} has more than one leave record on ${key} (${n}).`);
        p.taken.set(key, before + weight);
        p.used[type] += weight;
        counted += weight;
      }
    });
    return { year, people, counted };
  }

  const spec = {
    inputs: [
      { id: 'year', label: 'Leave year', type: 'number', value: () => L.todayISO().slice(0, 4) },
      { id: 'week', label: 'Working days', type: 'select', value: 'monfri', options: Object.keys(WEEK).map(k => ({ value: k, label: WEEK[k] })) },
      { id: 'holidays', label: 'Public holidays (YYYY-MM-DD, separated by commas)', type: 'textarea', rows: 2, value: '2026-02-05, 2026-03-23, 2026-05-01, 2026-08-14, 2026-11-09, 2026-12-25',
        help: 'Leave days on these dates are not counted. Example list; add Eid and other holidays as announced.' },
      { id: 'employees', label: 'Employees and yearly allowance (days)', type: 'rows', rowName: 'employee', wide: true, columns: [
        { id: 'name', label: 'Name' }, { id: 'annual', label: 'Annual', type: 'number', value: '14' }, { id: 'casual', label: 'Casual', type: 'number', value: '10' },
        { id: 'sick', label: 'Sick', type: 'number', value: '8' }, { id: 'carried', label: 'Annual carried forward', type: 'number', value: '0' }],
        value: [{ name: 'Ali Hassan', annual: '14', casual: '10', sick: '8', carried: '2' }, { name: 'Sara Javed', annual: '14', casual: '10', sick: '8', carried: '0' }] },
      { id: 'leaves', label: 'Leave taken', type: 'rows', rowName: 'leave', wide: true, columns: [
        { id: 'employee', label: 'Employee' }, { id: 'type', label: 'Type', type: 'select', value: 'annual', options: Object.keys(TYPES).map(k => ({ value: k, label: TYPES[k] })) },
        { id: 'from', label: 'From', type: 'date' }, { id: 'to', label: 'To (blank = same day)', type: 'date' },
        { id: 'part', label: 'Full or half', type: 'select', value: 'full', options: Object.keys(PART).map(k => ({ value: k, label: PART[k] })) }],
        value: [{ employee: 'Ali Hassan', type: 'annual', from: '2026-03-19', to: '2026-03-25', part: 'full' }, { employee: 'Ali Hassan', type: 'casual', from: '2026-05-04', to: '', part: 'half' },
          { employee: 'Sara Javed', type: 'sick', from: '2026-06-01', to: '2026-06-03', part: 'full' }] }
    ],
    compute(v) {
      const { year, people, counted } = balances(v);
      const f = n => L.fmtSmart(n, 1);
      const cell = (p, k) => `${f(p.used[k])} used, ${f(p.allow[k] - p.used[k])} left`;
      const over = [];
      for (const p of people) for (const k of ['annual', 'casual', 'sick']) if (p.used[k] > p.allow[k]) over.push(`${p.name} (${TYPES[k].toLowerCase()}, ${f(p.used[k] - p.allow[k])} over)`);
      const unpaid = people.reduce((a, p) => a + p.used.unpaid, 0);
      return {
        items: [{ label: 'Over their allowance', value: over.length ? over.join('; ') : 'No one', highlight: true },
          { label: `Leave days counted in ${year}`, value: f(counted) + ` (${WEEK[v.week]}, holidays skipped)` },
          { label: 'Unpaid leave days', value: f(unpaid) },
          { label: 'Employees', value: String(people.length) }],
        table: { caption: `Leave balances for ${year}. A minus "left" means more leave was taken than allowed.`, columns: ['Employee', 'Annual', 'Casual', 'Sick', 'Unpaid'],
          rows: people.map(p => [p.name, cell(p, 'annual'), cell(p, 'casual'), cell(p, 'sick'), f(p.used.unpaid)]) },
        bars: people.map(p => ({ label: p.name + ' annual left', value: p.allow.annual - p.used.annual, max: p.allow.annual || undefined, display: f(p.allow.annual - p.used.annual) + ' of ' + f(p.allow.annual) }))
      };
    }
  };
  return { meta, spec, balances };
});
