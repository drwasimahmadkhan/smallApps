(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'kanban-board',
    name: 'Kanban Board',
    tagline: 'Drag tasks between columns, stored locally',
    features: ['Four columns: Backlog, To do, Doing and Done, shown side by side as a board',
      'Move a task by picking its column (this page cannot drag cards with the mouse)',
      'Priority and due date on each card; high priority and earliest due first in every column',
      'A work-in-progress limit for Doing that warns when you take on too much; overdue cards flagged',
      'Saved automatically in this browser; copy or download the board as a Markdown checklist']
  };
  const COLS = { backlog: 'Backlog', todo: 'To do', doing: 'Doing', done: 'Done' };
  const ORDER = ['backlog', 'todo', 'doing', 'done'];
  const PRI = { high: 0, normal: 1, low: 2 };
  const MAX = 500;
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  function readCards(rows, today) {
    return rows.map((r, i) => {
      const task = str(r.task);
      if (!task && !str(r.due)) return null; // blank row
      if (!task) L.fail(`Row ${i + 1}: type the task.`);
      if (task.length > 200) L.fail(`Row ${i + 1}: keep the task under 200 characters.`);
      const col = str(r.column) || 'todo';
      L.choice(COLS, col, `column on row ${i + 1}`);
      const pri = str(r.priority) || 'normal';
      L.choice(PRI, pri, `priority on row ${i + 1}`);
      const due = str(r.due) ? L.parseDate(r.due, `row ${i + 1} due date`, { minYear: 2000, maxYear: 2100 }) : null;
      return { task, col, pri, due, left: due ? L.daysBetween(today, due) : null, row: i };
    }).filter(Boolean);
  }

  /** Cards of one column: high priority first, then the earliest due date (none last), then the order typed. */
  function sortCards(cards) {
    return cards.slice().sort((a, b) => (PRI[a.pri] - PRI[b.pri])
      || ((a.left === null ? Infinity : a.left) - (b.left === null ? Infinity : b.left)) || (a.row - b.row));
  }

  function cardText(c) {
    const bits = [];
    if (c.pri === 'high') bits.push('!');
    if (c.due) bits.push(c.col !== 'done' && c.left < 0 ? `OVERDUE ${L.formatDate(c.due)}` : `due ${L.formatDate(c.due)}`);
    return c.task + (bits.length ? ` (${bits.join(', ')})` : '');
  }

  function board(cards) {
    const out = {};
    for (const k of ORDER) out[k] = sortCards(cards.filter(c => c.col === k));
    return out;
  }

  const spec = {
    inputs: [
      { id: 'cards', label: 'Cards (pick a column to move a card)', type: 'rows', rowName: 'card', columns: [
        { id: 'task', label: 'Task', placeholder: 'Send invoice to client' },
        { id: 'column', label: 'Column', type: 'select', value: 'todo', options: ORDER.map(k => ({ value: k, label: COLS[k] })) },
        { id: 'priority', label: 'Priority', type: 'select', value: 'normal', options: [{ value: 'high', label: 'High' }, { value: 'normal', label: 'Normal' }, { value: 'low', label: 'Low' }] },
        { id: 'due', label: 'Due date', type: 'date' }],
        value: [
          { task: 'Plan next week', column: 'backlog', priority: 'low', due: '' },
          { task: 'Send invoice to client', column: 'todo', priority: 'high', due: '2026-12-20' },
          { task: 'Fix website contact form', column: 'doing', priority: 'normal', due: '' },
          { task: 'Pay electricity bill', column: 'done', priority: 'high', due: '2026-12-15' }
        ] },
      { id: 'wip', label: 'Most cards allowed in Doing at once (0 = no limit)', type: 'number', value: '3' },
      { id: 'search', label: 'Show only cards containing (optional)', type: 'text', value: '' },
      { id: 'today', label: 'Today (leave blank to use this device\'s date)', type: 'date', value: '' }
    ],
    compute(v) {
      const today = L.parseDate(str(v.today) || L.todayISO(), 'Today', { minYear: 2000, maxYear: 2100 });
      const wip = L.num(v.wip, 'The Doing limit', { min: 0, max: 100, integer: true });
      const rows = Array.isArray(v.cards) ? v.cards : [];
      if (rows.length > MAX) L.fail('Keep the board under 500 cards.');
      const all = readCards(rows, today);
      const note = 'Saved in this browser only (not uploaded, not synced). To move a card, change its Column. Reset brings back the example board.';
      if (!all.length) return { items: [{ label: 'Board', value: 'Empty: press "+ Add card" to add a task' }], note };
      const q = str(v.search).toLowerCase();
      const shown = q ? all.filter(c => c.task.toLowerCase().includes(q)) : all;
      const b = board(shown), full = board(all);
      const height = Math.max(1, ...ORDER.map(k => b[k].length));
      const table = { caption: q ? `Cards containing "${str(v.search)}"` : 'Board', columns: ORDER.map(k => `${COLS[k]} (${b[k].length})`), rows: [] };
      for (let i = 0; i < height; i++) table.rows.push(ORDER.map(k => (b[k][i] ? cardText(b[k][i]) : '')));
      const overdue = all.filter(c => c.col !== 'done' && c.left !== null && c.left < 0).length;
      const doing = full.doing.length;
      const over = wip > 0 && doing > wip;
      const items = [
        { label: 'Doing now', value: wip > 0 ? `${doing} of ${wip} allowed${over ? `: over the limit by ${doing - wip}, finish something first` : ''}` : String(doing), highlight: over },
        { label: 'Still to start', value: `${full.backlog.length + full.todo.length} (${full.todo.length} in To do, ${full.backlog.length} in Backlog)` },
        { label: 'Done', value: `${full.done.length} of ${all.length} (${L.fmt(full.done.length / all.length * 100, 0)}%)` },
        { label: 'Overdue and not done', value: String(overdue), highlight: overdue > 0 }
      ];
      if (q) items.push({ label: 'Matching cards', value: `${shown.length} of ${all.length}` });
      // The Markdown copy is always the whole board, even while a search filters the view.
      const text = ORDER.map(k => `## ${COLS[k]}\n` + (full[k].length ? full[k].map(c => `- [${k === 'done' ? 'x' : ' '}] ${cardText(c)}`).join('\n') : '- (none)')).join('\n\n');
      return { items, table, bars: ORDER.map(k => ({ label: COLS[k], value: full[k].length, display: String(full[k].length) })), text, filename: 'kanban-board.md', mime: 'text/markdown', note };
    }
  };
  return { meta, spec, readCards, sortCards, board, cardText };
});
