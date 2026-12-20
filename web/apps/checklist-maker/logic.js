(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'checklist-maker', name: 'Checklist Maker', tagline: 'Reusable checklists you can tick and reset',
    features: ['Write the checklist once, one item per line, with optional "# Section" headings',
      'Tick items by number (1, 3, 5-7); clear the box to reset for the next round, the list itself stays',
      'Progress overall and per section, and the next item still to do',
      'Copy or print a blank copy, the current progress or only what is left'] };

  const MAX_ITEMS = 500;
  const MARKER = /^\s*(?:[-*•]\s+)?(?:\[( |x|X)\]\s*)?/;

  /** Items and sections from the template text. "# Heading" starts a section; list markers are stripped. */
  function parseList(text) {
    const items = [];
    let section = '', pastedTicks = 0;
    L.lines(text).forEach(raw => {
      const line = raw.trim();
      if (!line) return;
      if (/^#+\s*/.test(line)) { section = line.replace(/^#+\s*/, '').trim(); return; }
      const m = MARKER.exec(line);
      if (m && m[1] && m[1].toLowerCase() === 'x') pastedTicks++;
      const item = line.slice(m ? m[0].length : 0).trim();
      if (!item) return;
      if (item.length > 200) L.fail(`Item ${items.length + 1} is too long: keep each item under 200 characters.`);
      items.push({ n: items.length + 1, item, section });
      if (items.length > MAX_ITEMS) L.fail(`Keep the checklist to ${MAX_ITEMS} items or fewer.`);
    });
    return { items, pastedTicks };
  }

  /** Set of ticked item numbers from text like "1, 3, 5-7" or "all". */
  function parseTicks(text, count) {
    const s = String(text === undefined || text === null ? '' : text).trim();
    const out = new Set();
    if (!s) return out;
    if (/^all$/i.test(s)) { for (let i = 1; i <= count; i++) out.add(i); return out; }
    for (const part of s.split(/[\s,;]+/).filter(Boolean)) {
      const m = /^(\d+)(?:-(\d+))?$/.exec(part);
      if (!m) L.fail(`"${part}" in Ticked items is not an item number. Use numbers like 1, 3, 5-7, or the word all.`);
      const a = L.num(m[1], 'a ticked item number', { integer: true, min: 1 });
      const b = m[2] === undefined ? a : L.num(m[2], 'a ticked item number', { integer: true, min: 1 });
      if (b < a) L.fail(`The range ${part} runs backwards: write it as ${b}-${a}.`);
      if (b > count) L.fail(`Item ${b} does not exist: the checklist has ${count} item${count === 1 ? '' : 's'}.`);
      for (let i = a; i <= b; i++) out.add(i);
    }
    return out;
  }

  const VIEWS = { progress: 'Current progress', blank: 'Blank copy (all unticked)', left: 'Only items still to do' };

  function render(title, items, ticked, view) {
    const lines = [title, ''];
    let section = null;
    for (const it of items) {
      const done = ticked.has(it.n);
      if (view === 'left' && done) continue;
      if (it.section !== section) {
        if (section !== null || it.section) { if (lines[lines.length - 1] !== '') lines.push(''); }
        if (it.section) lines.push(it.section.toUpperCase());
        section = it.section;
      }
      const box = view === 'progress' && done ? '[x]' : '[ ]';
      lines.push(`${box} ${it.n}. ${it.item}`);
    }
    if (view === 'left' && items.every(it => ticked.has(it.n))) lines.push('Everything is done.');
    return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim();
  }

  const spec = {
    inputs: [
      { id: 'title', label: 'Checklist name', type: 'text', value: 'Leaving the house for a trip' },
      { id: 'list', label: 'Checklist items (one per line; a line starting with # is a section)', type: 'textarea', rows: 12, wide: true,
        value: '# Before leaving\nSwitch off geyser and gas\nUnplug TV and router\nLock windows and back door\nGive spare key to neighbour\n# Take with you\nCNIC and wallet\nPhone and charger\nHouse keys' },
      { id: 'ticked', label: 'Ticked items (numbers like 1, 3, 5-7, or all)', type: 'text', value: '1, 2, 5',
        help: 'Clear this box to reset every tick for the next round. Your list above stays as it is.' },
      { id: 'view', label: 'Text to copy or print', type: 'select', value: 'progress',
        options: Object.keys(VIEWS).map(k => ({ value: k, label: VIEWS[k] })) }
    ],
    compute(v) {
      const view = v.view === undefined || v.view === '' ? 'progress' : v.view;
      L.choice(VIEWS, view, 'text to copy');
      const title = String(v.title || '').trim() || 'Checklist';
      if (title.length > 120) L.fail('Keep the checklist name under 120 characters.');
      const { items, pastedTicks } = parseList(v.list);
      if (!items.length) L.fail('Type at least one item in the checklist, one per line.');
      const ticked = parseTicks(v.ticked, items.length);
      const done = items.filter(it => ticked.has(it.n)).length;
      const next = items.find(it => !ticked.has(it.n));
      const sections = [];
      for (const it of items) {
        const name = it.section || '(no section)';
        let s = sections.find(x => x.name === name);
        if (!s) { s = { name, total: 0, done: 0 }; sections.push(s); }
        s.total++; if (ticked.has(it.n)) s.done++;
      }
      const notes = ['Tick items by typing their numbers. To start a new round, clear "Ticked items": the checklist itself is kept in this browser.'];
      if (pastedTicks) notes.push(`${pastedTicks} pasted line${pastedTicks === 1 ? ' was' : 's were'} marked [x]; pasted marks are not counted, so type ${pastedTicks === 1 ? 'its number' : 'their numbers'} in "Ticked items".`);
      return {
        items: [
          { label: 'Ticked', value: `${done} of ${items.length} (${L.fmt(done / items.length * 100, 0)}%)` },
          { label: 'Still to do', value: String(items.length - done) },
          { label: 'Next item', value: next ? `${next.n}. ${next.item}` : 'All done: clear the ticks to reset' },
          { label: 'Sections complete', value: `${sections.filter(s => s.done === s.total).length} of ${sections.length}` }
        ],
        bars: sections.map(s => ({ label: s.name, value: s.done / s.total * 100, max: 100, display: `${s.done}/${s.total}` })),
        text: render(title, items, ticked, view),
        table: { caption: 'All items', columns: ['#', 'Item', 'Section', 'Done'], rows: items.map(it => [String(it.n), it.item, it.section || '—', ticked.has(it.n) ? 'Yes' : 'No']) },
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, parseList, parseTicks, render };
});
