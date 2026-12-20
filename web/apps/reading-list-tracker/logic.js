(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'reading-list-tracker', name: 'Reading List Tracker', tagline: 'Books to read with progress',
    features: ['Each book with its pages and how far you have read: to read, reading or finished',
      'Pages read and left across the whole list',
      'Estimated finish date for every book at your daily pace, reading them one after another',
      'Pages a day you need to finish a book by a date you set'] };

  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const MAX_BOOKS = 500;

  function readBooks(rows, today) {
    if (rows.length > MAX_BOOKS) L.fail(`Keep the list to ${MAX_BOOKS} books or fewer.`);
    const out = [];
    rows.forEach((r, i) => {
      if (['title', 'author', 'pages', 'read', 'by'].every(k => !str(r[k]))) return;
      const lab = `Row ${i + 1}`;
      const title = str(r.title);
      if (!title) L.fail(`${lab}: type the book's title.`);
      if (title.length > 200) L.fail(`${lab}: keep the title under 200 characters.`);
      const pages = L.num(r.pages, `${lab} total pages`, { integer: true, min: 1, max: 20000 });
      const read = str(r.read) ? L.num(r.read, `${lab} pages read`, { integer: true, min: 0 }) : 0;
      if (read > pages) L.fail(`${lab}: pages read (${read}) is more than the book's ${pages} pages.`);
      const by = str(r.by) ? L.parseDate(r.by, `${lab} finish-by date`) : null;
      const st = read === 0 ? 'To read' : read === pages ? 'Finished' : 'Reading';
      out.push({ row: i, title, author: str(r.author), pages, read, left: pages - read, by, status: st,
        daysToTarget: by ? L.daysBetween(today, by) + 1 : null });
    });
    return out;
  }

  /** Finish dates reading one book at a time: books in progress first, then the rest, each in list order. */
  function schedule(books, pace, today) {
    const order = books.filter(b => b.status === 'Reading').concat(books.filter(b => b.status === 'To read'));
    let cum = 0;
    const eta = new Map();
    for (const b of order) { cum += b.left; eta.set(b, L.addDays(today, Math.ceil(cum / pace) - 1)); }
    return { eta, total: cum };
  }

  const spec = {
    inputs: [
      { id: 'books', label: 'Books', type: 'rows', rowName: 'book', wide: true, columns: [
        { id: 'title', label: 'Title', placeholder: 'Aangan' },
        { id: 'author', label: 'Author', placeholder: 'Khadija Mastoor' },
        { id: 'pages', label: 'Pages', type: 'number' },
        { id: 'read', label: 'Pages read', type: 'number', value: '0' },
        { id: 'by', label: 'Finish by (optional)', type: 'date' }],
        value: [
          { title: 'Atomic Habits', author: 'James Clear', pages: '320', read: '320', by: '' },
          { title: 'Aangan', author: 'Khadija Mastoor', pages: '450', read: '200', by: '2026-12-31' },
          { title: 'Sapiens', author: 'Yuval Noah Harari', pages: '443', read: '0', by: '' }] },
      { id: 'pace', label: 'Pages you read a day', type: 'number', value: '25' },
      { id: 'today', label: 'Today (blank = this device\'s date)', type: 'date', value: '' }
    ],
    compute(v) {
      const today = L.parseDate(str(v.today) || L.todayISO(), 'today');
      const books = readBooks(Array.isArray(v.books) ? v.books : [], today);
      if (!books.length) L.fail('Add at least one book with its number of pages.');
      const pace = L.num(v.pace, 'pages you read a day', { min: 1, max: 2000 });
      const { eta, total: left } = schedule(books, pace, today);
      const pages = L.sum(books.map(b => b.pages)), read = L.sum(books.map(b => b.read));
      const count = s => books.filter(b => b.status === s).length;
      const days = Math.ceil(left / pace);
      const target = b => {
        if (!b.by) return '—';
        if (b.status === 'Finished') return 'Done';
        if (b.daysToTarget <= 0) return 'Date has passed';
        const need = Math.ceil(b.left / b.daysToTarget);
        return `${need} a day${eta.get(b) > b.by ? ' (later than your pace allows)' : ''}`;
      };
      return {
        items: [
          { label: 'Finished', value: `${count('Finished')} of ${books.length} books` },
          { label: 'Reading now / still to read', value: `${count('Reading')} / ${count('To read')}` },
          { label: 'Pages read', value: `${L.fmt(read, 0)} of ${L.fmt(pages, 0)} (${L.fmt(read / pages * 100, 1)}%)` },
          { label: 'Pages left', value: L.fmt(left, 0) },
          { label: 'Whole list done at your pace', value: left ? `${L.longDate(L.addDays(today, days - 1))} (${days} day${days === 1 ? '' : 's'})` : 'Everything is read' }
        ],
        bars: books.map(b => ({ label: b.title, value: b.read / b.pages * 100, max: 100, display: L.fmt(b.read / b.pages * 100, 0) + '%' })),
        table: { caption: 'Books', columns: ['Book', 'Status', 'Read', 'Pages left', 'Finish at your pace', 'Pages a day to finish by your date'],
          rows: books.map(b => [b.author ? `${b.title} (${b.author})` : b.title, b.status, `${b.read}/${b.pages}`, String(b.left),
            eta.has(b) ? L.formatDate(eta.get(b)) : '—', target(b)]) },
        note: 'Finish dates assume you read every day from today, one book at a time: books you are reading first, then the others in list order. Your list is kept in this browser only.'
      };
    }
  };
  return { meta, spec, readBooks, schedule };
});
