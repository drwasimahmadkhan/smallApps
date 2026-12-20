(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'to-do-list',
    name: 'To-Do List',
    tagline: 'Simple tasks with due dates saved in the browser',
    features: ['Tasks with a due date, a priority and a done mark', 'Saved automatically in this browser: close the tab and your list is still there',
      'Sorted for you: overdue first, then by date and priority', 'Counts of overdue, due today and this week; copy the list as a checklist']
  };
  const PRI = { high: 0, normal: 1, low: 2 };
  const PRI_LABEL = { high: 'High', normal: 'Normal', low: 'Low' };
  const MAX_TASKS = 1000;
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  function status(t) {
    if (t.done) return 'Done';
    if (t.left === null) return 'No due date';
    if (t.left < 0) return `Overdue by ${-t.left} day${t.left === -1 ? '' : 's'}`;
    if (t.left === 0) return 'Due today';
    if (t.left === 1) return 'Due tomorrow';
    return `Due in ${t.left} days`;
  }

  function readTasks(rows, today) {
    return rows.map((r, i) => {
      const task = str(r.task);
      if (!task && !str(r.due)) return null; // blank row
      if (!task) L.fail(`Row ${i + 1}: type the task.`);
      if (task.length > 300) L.fail(`Row ${i + 1}: keep the task under 300 characters.`);
      const pri = r.priority === undefined || r.priority === '' ? 'normal' : r.priority;
      if (!(pri in PRI)) L.fail(`Row ${i + 1}: choose a priority.`);
      const doneVal = r.done === undefined || r.done === '' ? 'no' : r.done;
      if (doneVal !== 'yes' && doneVal !== 'no') L.fail(`Row ${i + 1}: choose whether it is done.`);
      const due = str(r.due) ? L.parseDate(r.due, `Row ${i + 1} due date`) : null;
      return { task, due, pri, done: doneVal === 'yes', left: due ? L.daysBetween(today, due) : null, row: i };
    }).filter(Boolean);
  }

  /** Open tasks first; among them earliest due date first (no date last), then priority, then the order typed. */
  function sortTasks(tasks) {
    return tasks.slice().sort((a, b) => (a.done - b.done)
      || ((a.left === null ? Infinity : a.left) - (b.left === null ? Infinity : b.left))
      || (PRI[a.pri] - PRI[b.pri]) || (a.row - b.row));
  }

  const spec = {
    inputs: [
      { id: 'tasks', label: 'Tasks', type: 'rows', rowName: 'task', columns: [
        { id: 'task', label: 'Task', placeholder: 'Pay gas bill' },
        { id: 'due', label: 'Due date', type: 'date' },
        { id: 'priority', label: 'Priority', type: 'select', value: 'normal', options: [{ value: 'high', label: 'High' }, { value: 'normal', label: 'Normal' }, { value: 'low', label: 'Low' }] },
        { id: 'done', label: 'Done?', type: 'select', value: 'no', options: [{ value: 'no', label: 'No' }, { value: 'yes', label: 'Yes' }] }],
        value: [
          { task: 'Pay gas bill', due: '2026-12-20', priority: 'high', done: 'no' },
          { task: 'Book car service', due: '', priority: 'normal', done: 'no' },
          { task: 'Buy school uniform', due: '2026-12-10', priority: 'normal', done: 'yes' }
        ] },
      { id: 'today', label: 'Today (leave blank to use this device\'s date)', type: 'date', value: '', help: 'Fill in only to see the list as it will look on another day.' },
      { id: 'hideDone', label: 'Hide finished tasks in the list', type: 'checkbox', value: false }
    ],
    compute(v) {
      const today = L.parseDate(String(v.today === undefined || v.today === null ? '' : v.today).trim() || L.todayISO(), 'Today');
      const rows = Array.isArray(v.tasks) ? v.tasks : [];
      if (rows.length > MAX_TASKS) L.fail('Keep the list under 1,000 tasks.');
      const tasks = sortTasks(readTasks(rows, today));
      const note = 'Your tasks are saved in this browser only (not uploaded, not synced). Clearing site data, or the Reset button, replaces them with the example list.';
      if (!tasks.length) return { items: [{ label: 'Tasks', value: 'None yet: press "+ Add task" to add one' }], note };
      const open = tasks.filter(t => !t.done);
      const shown = v.hideDone ? open : tasks;
      const count = f => String(open.filter(f).length);
      return {
        items: [
          { label: 'Still to do', value: String(open.length) },
          { label: 'Overdue', value: count(t => t.left !== null && t.left < 0), highlight: open.some(t => t.left !== null && t.left < 0) },
          { label: 'Due today', value: count(t => t.left === 0) },
          { label: 'Due in the next 7 days', value: count(t => t.left !== null && t.left >= 1 && t.left <= 7) },
          { label: 'Done', value: `${tasks.length - open.length} of ${tasks.length} (${L.fmt((tasks.length - open.length) / tasks.length * 100, 0)}%)` }
        ],
        table: { columns: ['Status', 'Task', 'Due', 'Priority'], rows: shown.map(t => [status(t), t.task, t.due ? L.formatDate(t.due) : '—', PRI_LABEL[t.pri]]) },
        text: shown.map(t => `[${t.done ? 'x' : ' '}] ${t.task}` + (t.due ? ` (due ${L.formatDate(t.due)})` : '') + (t.pri === 'high' ? ' !' : '')).join('\n') || 'Everything is done.',
        filename: 'to-do.txt', note
      };
    }
  };
  return { meta, spec, readTasks, sortTasks, status };
});
