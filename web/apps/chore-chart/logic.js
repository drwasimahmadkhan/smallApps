(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'chore-chart', name: 'Chore Chart', tagline: 'Assign rotating household chores',
    features: ['Chores move one person along every day or every week, so nobody is stuck with the worst job',
      'Effort points per chore show how the load evens out over the plan', 'Shows who does what today or this week',
      'Printable chart per day or week, one column per person'] };

  const STEP = { week: 7, day: 1 };
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  /** Person index for chore i in period p: shift every chore one person along each period. */
  const assignee = (i, p, n) => ((i + p) % n + n) % n;

  function readPeople(text) {
    const people = String(text || '').split(/[,\n]/).map(s => s.trim()).filter(Boolean);
    if (people.length < 2) L.fail('Add at least two people, separated by commas.');
    if (people.length > 20) L.fail('Keep the chart to 20 people or fewer.');
    if (new Set(people.map(p => p.toLowerCase())).size !== people.length) L.fail('Each person needs a different name.');
    if (people.some(p => p.length > 40)) L.fail('Keep each name under 40 characters.');
    return people;
  }

  function readChores(rows) {
    const out = [];
    rows.forEach((r, i) => {
      const chore = str(r.chore);
      if (!chore && !str(r.effort)) return;
      if (!chore) L.fail(`Chore row ${i + 1}: type the chore.`);
      if (chore.length > 60) L.fail(`Chore row ${i + 1}: keep the name under 60 characters.`);
      const effort = str(r.effort) ? L.num(r.effort, `effort for ${chore}`, { integer: true, min: 1, max: 10 }) : 1;
      out.push({ chore, effort });
    });
    if (!out.length) L.fail('Add at least one chore.');
    if (out.length > 50) L.fail('Keep the chart to 50 chores or fewer.');
    return out;
  }

  function plan(people, chores, periods) {
    const load = people.map(() => 0);
    const rows = [];
    for (let p = 0; p < periods; p++) {
      const mine = people.map(() => []);
      chores.forEach((c, i) => { const k = assignee(i, p, people.length); mine[k].push(c.chore); load[k] += c.effort; });
      rows.push(mine);
    }
    return { rows, load };
  }

  const spec = {
    inputs: [
      { id: 'people', label: 'People (comma separated)', type: 'text', value: 'Ali, Sara, Bilal', wide: true },
      { id: 'chores', label: 'Chores', type: 'rows', rowName: 'chore', columns: [
        { id: 'chore', label: 'Chore', placeholder: 'Wash dishes' },
        { id: 'effort', label: 'Effort (1 easy to 10 hard)', type: 'number', value: '1' }],
        value: [{ chore: 'Dishes', effort: '3' }, { chore: 'Laundry', effort: '2' }, { chore: 'Take out trash', effort: '1' }, { chore: 'Clean bathroom', effort: '3' }] },
      { id: 'every', label: 'Rotate every', type: 'select', value: 'week', options: [{ value: 'week', label: 'Week' }, { value: 'day', label: 'Day' }] },
      { id: 'start', label: 'First day of the chart', type: 'date', value: '2026-12-21' },
      { id: 'periods', label: 'How many weeks or days to show', type: 'number', value: '3' },
      { id: 'today', label: 'Today (blank = this device\'s date)', type: 'date', value: '' }
    ],
    compute(v) {
      const len = L.choice(STEP, v.every || 'week', 'rotation');
      const unit = len === 7 ? 'week' : 'day';
      const people = readPeople(v.people);
      const chores = readChores(Array.isArray(v.chores) ? v.chores : []);
      const start = L.parseDate(v.start, 'the first day of the chart');
      const periods = L.num(v.periods, `how many ${unit}s`, { integer: true, min: 1, max: unit === 'week' ? 104 : 366 });
      const today = L.parseDate(str(v.today) || L.todayISO(), 'today');
      const { rows, load } = plan(people, chores, periods);
      const offset = L.daysBetween(start, today);
      const items = [];
      if (offset < 0) items.push({ label: `This ${unit}`, value: `The chart starts on ${L.longDate(start)}` });
      else {
        const p = Math.floor(offset / len);
        items.push({ label: `This ${unit}`, value: `${unit === 'week' ? 'Week' : 'Day'} ${p + 1}, from ${L.formatDate(L.addDays(start, p * len))}${p >= periods ? ' (past the printed chart; the rotation carries on)' : ''}` });
        people.forEach((name, k) => {
          const jobs = chores.filter((c, i) => assignee(i, p, people.length) === k).map(c => c.chore);
          items.push({ label: name, value: jobs.length ? jobs.join(', ') : 'Free' });
        });
      }
      const total = L.sum(load);
      const even = periods % people.length === 0;
      const label = p => (len === 7 ? `${L.formatDate(L.addDays(start, p * 7))} to ${L.formatDate(L.addDays(start, p * 7 + 6))}` : `${L.WEEKDAYS[L.addDays(start, p).getUTCDay()].slice(0, 3)} ${L.formatDate(L.addDays(start, p))}`);
      return {
        items,
        bars: people.map((name, k) => ({ label: name, value: load[k], display: `${load[k]} points (${L.fmt(load[k] / total * 100, 0)}%)` })),
        table: { caption: `Chore chart, one row per ${unit}`, columns: [unit === 'week' ? 'Week' : 'Day', ...people],
          rows: rows.map((mine, p) => [label(p), ...mine.map(j => j.length ? j.join(', ') : '—')]) },
        note: (even ? `Over ${periods} ${unit}s (a multiple of ${people.length} people) everyone does every chore equally often, so the effort is equal.`
          : `Show a multiple of ${people.length} ${unit}s for an exactly even share: over ${periods} ${unit}s the effort points differ.`) +
          ' Each chore moves to the next person in the list every ' + unit + '.'
      };
    }
  };
  return { meta, spec, plan, assignee };
});
