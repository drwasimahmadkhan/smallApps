(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'notes-pad',
    name: 'Notes Pad',
    tagline: 'Quick notes autosaved in the browser',
    features: ['Type and it is saved in this browser as you go: close the tab and your notes are still there',
      'Many notes in one pad: put a line with just --- between them; the first line of each is its title',
      'Search across all notes (every word must match), in English or Urdu',
      'A list of notes with word counts; open one by number to copy just that note',
      'Download all notes as a text file for a backup (paste it back in to restore)']
  };
  const MAX_CHARS = 500000;
  const SEP = /^\s*-{3,}\s*$/;
  const words = s => (String(s).match(/\S+/g) || []).length;

  /** Splits the pad into notes at lines of three or more dashes. Blank notes are dropped. */
  function splitNotes(text) {
    const notes = [];
    let cur = [];
    const flush = () => {
      while (cur.length && !cur[0].trim()) cur.shift();
      while (cur.length && !cur[cur.length - 1].trim()) cur.pop();
      if (cur.length) notes.push({ title: cur[0].trim().slice(0, 80), body: cur.join('\n') });
      cur = [];
    };
    for (const line of String(text).replace(/\r\n?/g, '\n').split('\n')) {
      if (SEP.test(line)) flush(); else cur.push(line);
    }
    flush();
    return notes.map((n, i) => Object.assign(n, { n: i + 1, words: words(n.body), chars: n.body.length }));
  }

  /** Notes containing every word of the query (case-insensitive). */
  function search(notes, query) {
    const terms = String(query || '').toLowerCase().split(/\s+/).filter(Boolean);
    if (!terms.length) return notes;
    return notes.filter(n => { const t = n.body.toLowerCase(); return terms.every(w => t.includes(w)); });
  }

  const spec = {
    inputs: [
      { id: 'pad', label: 'Notes (a line with --- starts a new note)', type: 'textarea', rows: 14, wide: true, spellcheck: true,
        value: 'Shopping\nDoodh, anday, double roti\nAtta 10 kg\n---\nCall the plumber\nKitchen tap leaking, ask for Saturday morning\n---\nBook ideas\nThe Reluctant Fundamentalist\nAangan by Khadija Mastoor' },
      { id: 'search', label: 'Search notes (optional)', type: 'text', value: '' },
      { id: 'open', label: 'Open note number (optional: copy just that note)', type: 'number', value: '' },
      { id: 'order', label: 'List notes', type: 'select', value: 'written', options: [{ value: 'written', label: 'In the order written' }, { value: 'title', label: 'By title, A to Z' }, { value: 'longest', label: 'Longest first' }] }
    ],
    compute(v) {
      const text = String(v.pad === undefined || v.pad === null ? '' : v.pad);
      if (text.length > MAX_CHARS) L.fail(`The pad holds ${L.fmt(text.length, 0)} characters; keep it under ${L.fmt(MAX_CHARS, 0)} so the browser can save it. Download a backup and move old notes out.`);
      const order = String(v.order);
      L.choice({ written: 1, title: 1, longest: 1 }, order, 'order for the list');
      const notes = splitNotes(text);
      const note = 'Saved in this browser only, as you type (not uploaded, not synced, not encrypted: anyone using this browser can read it). Clearing site data or pressing Reset deletes it, so download a backup now and then.';
      if (!notes.length) return { items: [{ label: 'Notes', value: 'None yet: start typing above' }], note };
      const openRaw = String(v.open === undefined || v.open === null ? '' : v.open).trim();
      const open = openRaw ? L.num(openRaw, 'The note number', { min: 1, max: notes.length, integer: true }) : null;
      const found = search(notes, v.search);
      const list = found.slice();
      if (order === 'title') list.sort((a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: 'base' }) || a.n - b.n);
      if (order === 'longest') list.sort((a, b) => b.words - a.words || a.n - b.n);
      const items = [
        { label: 'Notes', value: String(notes.length) },
        { label: 'Words', value: L.fmt(L.sum(notes.map(n => n.words)), 0) },
        { label: 'Characters', value: L.fmt(text.length, 0) }
      ];
      if (String(v.search || '').trim()) items.splice(1, 0, { label: `Notes matching "${String(v.search).trim()}"`, value: `${found.length} of ${notes.length}`, highlight: true });
      const pick = open ? notes[open - 1] : null;
      if (pick) items.push({ label: 'Open note', value: `${pick.n}. ${pick.title}` });
      return {
        items,
        table: { caption: found.length ? 'Your notes' : 'No note matches the search', columns: ['#', 'Title', 'Words', 'Preview'],
          rows: list.map(n => [n.n, n.title, n.words, n.body.split('\n').slice(1).join(' ').replace(/\s+/g, ' ').trim().slice(0, 60) || '—']) },
        text: pick ? pick.body : text,
        filename: pick ? 'note.txt' : 'notes-backup.txt',
        note
      };
    }
  };
  return { meta, spec, splitNotes, search, words };
});
