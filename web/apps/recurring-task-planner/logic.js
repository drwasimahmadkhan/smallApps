(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'recurring-task-planner', name: 'Recurring Task Planner', tagline: 'Tasks that repeat daily, weekly or monthly',
    features: ['Every N days, weeks or months from a first date', 'Monthly tasks on the 31st fall on the last day of shorter months, then return to the 31st', 'Day-by-day plan for up to a year, with the busiest days', 'Count and next date for each task; download as CSV'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const REPEAT = { daily: 'day', weekly: 'week', monthly: 'month' };
  function whole(value, label, min, max) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s === '') L.fail(`Enter ${label}.`);
    if (!/^\d+$/.test(s)) L.fail(`${label} must be a whole number.`);
    return L.num(s, label, { min, max, integer: true });
  }
  function date(value, label) {
    const d = L.parseDate(value, label);
    if (d.getUTCFullYear() < 1900 || d.getUTCFullYear() > 2200) L.fail(`${label} must be between the years 1900 and 2200.`);
    return d;
  }

  /** All dates of one task inside [from, to] (UTC dates). */
  function occurrences(task, from, to) {
    const out = [];
    if (task.repeat === 'monthly') {
      // Always count from the first date so 31 Jan -> 28 Feb -> 31 Mar (no drift to the 28th).
      const gap = (from.getUTCFullYear() - task.first.getUTCFullYear()) * 12 + from.getUTCMonth() - task.first.getUTCMonth();
      let k = Math.max(0, Math.floor(gap / task.every) - 1);
      for (;; k++) {
        const d = L.addMonths(task.first, k * task.every);
        if (d > to) break;
        if (d >= from) out.push(d);
      }
      return out;
    }
    const step = task.every * (task.repeat === 'weekly' ? 7 : 1);
    let k = from > task.first ? Math.ceil(L.daysBetween(task.first, from) / step) : 0;
    for (let d = L.addDays(task.first, k * step); d <= to; k++, d = L.addDays(task.first, k * step)) out.push(d);
    return out;
  }

  function plan(tasks, from, days) {
    const to = L.addDays(from, days - 1);
    const byDay = new Map();
    const perTask = tasks.map(t => {
      const occ = occurrences(t, from, to);
      occ.forEach(d => { const k = L.formatDate(d); if (!byDay.has(k)) byDay.set(k, []); byDay.get(k).push(t.name); });
      return { task: t, count: occ.length, next: occ[0] || null };
    });
    return { to, byDay, perTask };
  }

  const spec = {
    inputs: [
      { id: 'tasks', label: 'Tasks', type: 'rows', rowName: 'task', wide: true, columns: [
        { id: 'name', label: 'Task', placeholder: 'Pay rent' },
        { id: 'repeat', label: 'Repeats', type: 'select', value: 'weekly', options: [{ value: 'daily', label: 'Daily' }, { value: 'weekly', label: 'Weekly' }, { value: 'monthly', label: 'Monthly' }] },
        { id: 'every', label: 'Every (1 = each time)', type: 'number', value: '1' },
        { id: 'first', label: 'First date', type: 'date' }],
        value: [
          { name: 'Water the plants', repeat: 'daily', every: '2', first: '2026-12-01' },
          { name: 'Gym', repeat: 'weekly', every: '1', first: '2026-12-07' },
          { name: 'Pay rent', repeat: 'monthly', every: '1', first: '2026-10-31' },
          { name: 'Change water filter', repeat: 'monthly', every: '3', first: '2026-12-20' }] },
      { id: 'from', label: 'Plan from (blank = today)', type: 'date', value: '' },
      { id: 'days', label: 'Number of days to plan', type: 'number', value: '31' },
      { id: 'showAll', label: 'Show days with nothing due', type: 'checkbox', value: false }
    ],
    compute(v) {
      const rows = (v.tasks || []).map((t, i) => Object.assign({ row: i + 1 }, t)).filter(t => !blank(t.name) || !blank(t.first));
      if (!rows.length) L.fail('Add at least one task with a first date.');
      if (rows.length > 50) L.fail('Use at most 50 tasks.');
      const tasks = rows.map(t => {
        const name = blank(t.name) ? `Task ${t.row}` : String(t.name).trim();
        const repeat = String(t.repeat || 'weekly');
        if (!Object.hasOwn(REPEAT, repeat)) L.fail(`Row ${t.row} (${name}): choose daily, weekly or monthly.`);
        const every = blank(t.every) ? 1 : whole(t.every, `Row ${t.row} (${name}) repeat gap`, 1, 365);
        if (blank(t.first)) L.fail(`Row ${t.row} (${name}): enter the first date it is due.`);
        return { name, repeat, every, first: date(t.first, `Row ${t.row} (${name}) first date`) };
      });
      const from = blank(v.from) ? L.parseDate(L.todayISO()) : date(v.from, 'Plan from');
      const days = whole(v.days, 'Number of days to plan', 1, 366);
      const p = plan(tasks, from, days);
      const keys = [...p.byDay.keys()].sort();
      const total = p.perTask.reduce((a, t) => a + t.count, 0);
      const most = keys.reduce((m, k) => Math.max(m, p.byDay.get(k).length), 0);
      const busy = keys.filter(k => p.byDay.get(k).length === most);
      const rowsOut = [];
      for (let i = 0; i < days; i++) {
        const d = L.addDays(from, i), k = L.formatDate(d);
        const list = p.byDay.get(k);
        if (list || v.showAll === true) rowsOut.push([k, L.WEEKDAYS[d.getUTCDay()], list ? list.join(', ') : '-']);
      }
      const unit = t => t.every === 1 ? REPEAT[t.repeat] : `${t.every} ${REPEAT[t.repeat]}s`;
      const text = p.perTask.map(x => `${x.task.name} (every ${unit(x.task)}): ${x.count} time(s)` + (x.next ? `, next ${L.longDate(x.next)}` : ', not due in this period')).join('\n');
      return {
        items: [
          { label: 'Period', value: `${L.formatDate(from)} to ${L.formatDate(p.to)} (${days} day(s))` },
          { label: 'Tasks due in total', value: String(total) },
          { label: 'Days with something due', value: String(keys.length) },
          { label: 'Busiest day', value: most ? `${busy[0]}: ${most} task(s)` + (busy.length > 1 ? ` (and ${busy.length - 1} other day(s) with ${most})` : '') : 'Nothing due' }
        ],
        table: { columns: ['Date', 'Day', 'Due'], rows: rowsOut },
        text,
        note: 'A monthly task started on the 29th, 30th or 31st falls on the last day of shorter months, then goes back to its own day. Weekly tasks keep the weekday of their first date.'
      };
    }
  };
  return { meta, spec, occurrences, plan };
});
