(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'event-planner', name: 'Event Planner', tagline: 'Plan a party with guests, tasks and budget',
    features: ['Countdown to the day', 'Guest list with headcounts and RSVPs: coming, maybe, not coming, no reply',
      'Task list sorted by due date, with overdue tasks and tasks due after the event flagged', 'Budget: estimates, amounts paid, what is left and the cost per guest',
      'A printable plan to share with family'] };

  const RSVP = { yes: 'Coming', maybe: 'Maybe', no: 'Not coming', waiting: 'No reply yet' };
  const DONE = { no: false, yes: true };
  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const empty = (r, keys) => keys.every(k => blank(r[k]));
  const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;

  function when(days) {
    if (days === 0) return 'due today';
    return days > 0 ? `in ${plural(days, 'day')}` : `overdue by ${plural(-days, 'day')}`;
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Event', type: 'text', value: 'Ayesha\'s birthday party' },
      { id: 'date', label: 'Event date', type: 'date', value: '2027-01-10' },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'budget', label: 'Total budget (Rs, optional)', type: 'number', value: '50000' },
      { id: 'guests', label: 'Guests', type: 'rows', rowName: 'guest', columns: [
        { id: 'who', label: 'Guest or family' }, { id: 'count', label: 'People', type: 'number', value: '1' },
        { id: 'rsvp', label: 'RSVP', type: 'select', value: 'waiting', options: Object.keys(RSVP).map(k => ({ value: k, label: RSVP[k] })) }],
        value: [{ who: 'Khan family', count: '5', rsvp: 'yes' }, { who: 'Ahmed family', count: '4', rsvp: 'maybe' }, { who: 'Sara', count: '1', rsvp: 'no' }, { who: 'Bilal and family', count: '3', rsvp: 'waiting' }] },
      { id: 'tasks', label: 'Tasks', type: 'rows', rowName: 'task', columns: [
        { id: 'task', label: 'Task' }, { id: 'due', label: 'Due date', type: 'date' },
        { id: 'done', label: 'Done?', type: 'select', value: 'no', options: [{ value: 'no', label: 'Not yet' }, { value: 'yes', label: 'Done' }] }],
        value: [{ task: 'Book the hall', due: '2026-12-10', done: 'yes' }, { task: 'Send invitations', due: '2026-12-15', done: 'no' },
          { task: 'Order the cake', due: '2027-01-05', done: 'no' }, { task: 'Buy decorations', due: '2027-01-08', done: 'no' }] },
      { id: 'costs', label: 'Budget items', type: 'rows', rowName: 'cost', columns: [
        { id: 'item', label: 'Item' }, { id: 'est', label: 'Estimate', type: 'number' }, { id: 'paid', label: 'Paid so far (blank if not yet)', type: 'number' }],
        value: [{ item: 'Food', est: '30000', paid: '28000' }, { item: 'Cake', est: '5000', paid: '5500' }, { item: 'Decorations', est: '8000', paid: '' }, { item: 'Return gifts', est: '4000', paid: '' }] }
    ],
    compute(v) {
      const title = String(v.name || '').trim() || 'The event';
      const date = L.parseDate(v.date, 'the event date', { minYear: 1900, maxYear: 2200 });
      const today = L.parseDate(v.today, 'today', { minYear: 1900, maxYear: 2200 });
      const budget = blank(v.budget) ? null : L.num(v.budget, 'Total budget', { min: 0, max: 1e10 });
      const toGo = L.daysBetween(today, date);

      const guests = (v.guests || []).filter(g => !empty(g, ['who', 'count'])).map((g, i) => {
        const who = String(g.who || '').trim() || `Guest ${i + 1}`;
        const rsvp = String(g.rsvp || 'waiting');
        L.choice(RSVP, rsvp, `RSVP for ${who}`);
        return { who, rsvp, count: blank(g.count) ? 1 : L.num(g.count, `${who}: people`, { integer: true, min: 1, max: 5000 }) };
      });
      const heads = k => guests.filter(g => g.rsvp === k).reduce((a, g) => a + g.count, 0);
      const yes = heads('yes'), maybe = heads('maybe'), waiting = heads('waiting'), no = heads('no');

      const tasks = (v.tasks || []).filter(t => !empty(t, ['task', 'due'])).map((t, i) => {
        const name = String(t.task || '').trim() || `Task ${i + 1}`;
        return { name, due: blank(t.due) ? null : L.parseDate(t.due, `the due date of "${name}"`, { minYear: 1900, maxYear: 2200 }),
          done: L.choice(DONE, String(t.done || 'no'), `done or not for "${name}"`) };
      });
      tasks.sort((a, b) => (a.due && b.due ? a.due - b.due : a.due ? -1 : b.due ? 1 : 0));
      const open = tasks.filter(t => !t.done);
      const overdue = open.filter(t => t.due && t.due < today);

      const costs = (v.costs || []).filter(c => !empty(c, ['item', 'est', 'paid'])).map((c, i) => {
        const item = String(c.item || '').trim() || `Item ${i + 1}`;
        const est = blank(c.est) ? 0 : L.num(c.est, `${item} estimate`, { min: 0, max: 1e10 });
        const paid = blank(c.paid) ? null : L.num(c.paid, `${item} paid`, { min: 0, max: 1e10 });
        return { item, est, paid, plan: paid === null ? est : paid };
      });
      if (guests.length > 1000 || tasks.length > 500 || costs.length > 500) L.fail('That list is too long: keep to 1,000 guests and 500 tasks or costs.');
      const planned = costs.reduce((a, c) => a + c.plan, 0);
      const spent = costs.reduce((a, c) => a + (c.paid || 0), 0);
      const rs = x => 'Rs ' + L.fmtLakh(x, 0);
      const expected = yes + maybe;

      const items = [
        { label: title, value: toGo > 0 ? `${plural(toGo, 'day')} to go (${L.longDate(date)})` : toGo === 0 ? `today! (${L.longDate(date)})` : `was ${plural(-toGo, 'day')} ago` },
        { label: 'Guests', value: `${yes} coming, ${maybe} maybe, ${waiting} no reply, ${no} not coming` },
        { label: 'Plan food for', value: `${expected} to ${expected + waiting} people` },
        { label: 'Tasks', value: tasks.length ? `${tasks.length - open.length} of ${tasks.length} done` + (overdue.length ? `, ${overdue.length} overdue` : '') : 'none added' },
        { label: 'Budget planned / paid so far', value: `${rs(planned)} / ${rs(spent)}` }
      ];
      if (budget !== null) {
        const left = budget - planned;
        items.push({ label: left >= 0 ? 'Left in the budget' : 'Over the budget', value: rs(Math.abs(left)) + ` (budget ${rs(budget)})`, highlight: left < 0 });
      }
      if (expected > 0 && planned > 0) items.push({ label: 'Cost per expected guest', value: rs(planned / expected) });
      const late = open.filter(t => t.due && t.due > date);
      if (late.length) items.push({ label: 'Check these dates', value: `${late.map(t => t.name).join(', ')} ${late.length === 1 ? 'is' : 'are'} due after the event`, highlight: true });

      const status = t => (t.done ? 'Done' : !t.due ? 'No date' : t.due > date ? 'After the event!' : when(L.daysBetween(today, t.due)));
      const text = [`${title}: ${L.longDate(date)}`, '',
        `GUESTS (${expected} expected)`, ...guests.map(g => `- ${g.who}: ${g.count} (${RSVP[g.rsvp]})`), '',
        'TASKS', ...tasks.map(t => `- [${t.done ? 'x' : ' '}] ${t.name}${t.due ? ' by ' + L.formatDate(t.due) : ''}`), '',
        `BUDGET (${rs(planned)} planned${budget !== null ? ' of ' + rs(budget) : ''})`, ...costs.map(c => `- ${c.item}: ${rs(c.plan)}${c.paid === null ? ' (estimate)' : ' (paid)'}`)].join('\n');
      return {
        items,
        table: { caption: 'Tasks by due date', columns: ['Task', 'Due', 'Status'], rows: tasks.map(t => [t.name, t.due ? L.formatDate(t.due) : '—', status(t)]) },
        text,
        filename: 'event-plan.txt'
      };
    }
  };
  return { meta, spec };
});
