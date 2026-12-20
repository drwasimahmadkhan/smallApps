(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'eisenhower-matrix',
    name: 'Eisenhower Matrix',
    tagline: 'Sort tasks by urgent and important',
    features: ['Sorts tasks into Do now, Schedule, Delegate and Drop', 'Mark urgency yourself or let a due date decide it',
      'Overdue tasks and days left shown for every task', 'Copy the four lists as text; your tasks stay saved in this browser']
  };
  const Q = [
    { key: 'do', title: 'Do now', why: 'urgent and important' },
    { key: 'schedule', title: 'Schedule', why: 'important, not urgent' },
    { key: 'delegate', title: 'Delegate', why: 'urgent, not important' },
    { key: 'drop', title: 'Drop', why: 'neither urgent nor important' }
  ];
  const MAX_TASKS = 500;

  // L.num also reads 0x/0b/0o forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  function quadrant(important, urgent) { return important ? (urgent ? 'do' : 'schedule') : (urgent ? 'delegate' : 'drop'); }

  function classify(rows, today, within) {
    return rows.map((r, i) => {
      if (!str(r.task) && !str(r.due)) return null; // blank row
      const task = str(r.task);
      if (!task) L.fail(`Row ${i + 1}: type the task.`);
      if (!['yes', 'no'].includes(r.important)) L.fail(`Row ${i + 1}: choose whether "${task}" is important.`);
      if (!['yes', 'no', 'auto'].includes(r.urgent)) L.fail(`Row ${i + 1}: choose whether "${task}" is urgent.`);
      const due = str(r.due) ? L.parseDate(r.due, `Row ${i + 1} due date`) : null;
      const left = due ? L.daysBetween(today, due) : null;
      const urgent = r.urgent === 'yes' || (r.urgent === 'auto' && left !== null && left <= within);
      return { task, important: r.important === 'yes', urgent, due, left, q: quadrant(r.important === 'yes', urgent) };
    }).filter(Boolean);
  }

  function when(t) {
    if (t.left === null) return 'no due date';
    if (t.left < 0) return `overdue by ${-t.left} day${t.left === -1 ? '' : 's'}`;
    if (t.left === 0) return 'due today';
    return `${t.left} day${t.left === 1 ? '' : 's'} left`;
  }

  const spec = {
    inputs: [
      { id: 'tasks', label: 'Tasks', type: 'rows', rowName: 'task', columns: [
        { id: 'task', label: 'Task', placeholder: 'Pay electricity bill' },
        { id: 'important', label: 'Important?', type: 'select', value: 'yes', options: [{ value: 'yes', label: 'Yes' }, { value: 'no', label: 'No' }] },
        { id: 'urgent', label: 'Urgent?', type: 'select', value: 'auto', options: [{ value: 'yes', label: 'Yes' }, { value: 'no', label: 'No' }, { value: 'auto', label: 'By due date' }] },
        { id: 'due', label: 'Due date', type: 'date' }],
        value: [
          { task: 'Pay electricity bill', important: 'yes', urgent: 'auto', due: '2026-12-18' },
          { task: 'Prepare for exam next month', important: 'yes', urgent: 'no', due: '' },
          { task: 'Reply to the group chat', important: 'no', urgent: 'yes', due: '' },
          { task: 'Scroll social media', important: 'no', urgent: 'no', due: '' },
          { task: 'Fix the leaking tap', important: 'yes', urgent: 'auto', due: '' }
        ] },
      { id: 'today', label: 'Today (leave blank to use this device\'s date)', type: 'date', value: '', help: 'Fill in only to see the list as it will look on another day.' },
      { id: 'within', label: '"By due date" means urgent when due within (days)', type: 'number', value: '2' }
    ],
    compute(v) {
      const today = L.parseDate(String(v.today === undefined || v.today === null ? '' : v.today).trim() || L.todayISO(), 'Today');
      const within = num(v.within, 'Urgent within', { integer: true, min: 0, max: 365 });
      const rows = Array.isArray(v.tasks) ? v.tasks : [];
      if (rows.length > MAX_TASKS) L.fail('Use at most 500 tasks.');
      const tasks = classify(rows, today, within);
      if (!tasks.length) L.fail('Add at least one task.');
      const order = { do: 0, schedule: 1, delegate: 2, drop: 3 };
      const sorted = tasks.slice().sort((a, b) => order[a.q] - order[b.q] || (a.due ? a.due.getTime() : Infinity) - (b.due ? b.due.getTime() : Infinity));
      const by = q => sorted.filter(t => t.q === q);
      const text = Q.map(x => `${x.title.toUpperCase()} (${x.why})\n` + (by(x.key).map(t => `- ${t.task}${t.due ? ` (${when(t)}, ${L.formatDate(t.due)})` : ''}`).join('\n') || '- nothing')).join('\n\n');
      const overdue = tasks.filter(t => t.left !== null && t.left < 0).length;
      return {
        items: Q.map(x => ({ label: `${x.title} (${x.why})`, value: String(by(x.key).length) })).concat([{ label: 'Overdue', value: String(overdue) }]),
        text, filename: 'eisenhower-matrix.txt',
        table: { columns: ['Task', 'Box', 'Important', 'Urgent', 'Due'], rows: sorted.map(t => [t.task, Q[order[t.q]].title, t.important ? 'Yes' : 'No', t.urgent ? 'Yes' : 'No', t.due ? `${L.formatDate(t.due)} (${when(t)})` : '—']) },
        note: 'Do now: do it today. Schedule: put a date on it. Delegate: hand it to someone or batch it. Drop: delete it or do it last.'
      };
    }
  };
  return { meta, spec, classify, quadrant };
});
