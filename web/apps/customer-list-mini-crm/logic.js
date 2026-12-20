(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'customer-list-mini-crm', name: 'Customer List (Mini CRM)', tagline: 'Contacts, notes and follow-up dates',
    features: ['Name, phone, city, status and notes for each contact', 'Follow-ups that are overdue, due today or coming up soon', 'Days since you last spoke to each contact', 'Search by name, phone, city or note', 'Your list stays saved in this browser; download it as CSV'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();
  const STATUS = { lead: 'Lead', customer: 'Customer', inactive: 'Inactive' };
  const SHOW = { all: 'Everyone', due: 'Only follow-ups that are due' };
  const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;

  function phoneOf(s, i) {
    const p = clean(s);
    if (!p) return '';
    const digits = p.replace(/\D/g, '');
    if (!/^\+?[\d\s()-]+$/.test(p) || digits.length < 7 || digits.length > 15) L.fail(`Line ${i + 1}: "${p}" does not look like a phone number (7 to 15 digits, like 0300-1234567).`);
    return p;
  }

  /** Reads the contact rows and works out where each follow-up stands on `today`. */
  function contacts(rowsIn, today) {
    const rows = (rowsIn || []).filter(r => !['name', 'phone', 'city', 'last', 'next', 'notes'].every(k => blank(r[k])));
    if (!rows.length) L.fail('Add at least one contact.');
    if (rows.length > 1000) L.fail('Use at most 1,000 contacts.');
    return rows.map((r, i) => {
      const name = clean(r.name);
      if (!name) L.fail(`Line ${i + 1}: enter the contact's name.`);
      if (name.length > 60) L.fail(`Line ${i + 1}: keep the name under 60 characters.`);
      const status = L.choice(STATUS, r.status || 'lead', `status on line ${i + 1}`);
      const city = clean(r.city), notes = clean(r.notes);
      if (city.length > 40) L.fail(`Line ${i + 1}: keep the city under 40 characters.`);
      if (notes.length > 300) L.fail(`Line ${i + 1}: keep the note under 300 characters.`);
      const last = blank(r.last) ? null : L.parseDate(r.last, `last contact on line ${i + 1}`, { minYear: 1990, maxYear: 2100 });
      if (last && last > today) L.fail(`Line ${i + 1}: the last contact date is after today.`);
      const next = blank(r.next) ? null : L.parseDate(r.next, `follow-up on line ${i + 1}`, { minYear: 1990, maxYear: 2100 });
      return { name, phone: phoneOf(r.phone, i), city, status, notes, last, next,
        sinceLast: last ? L.daysBetween(last, today) : null, until: next ? L.daysBetween(today, next) : null };
    });
  }

  function when(c) {
    if (c.until === null) return '—';
    if (c.until === 0) return 'Today';
    return c.until < 0 ? `Overdue ${plural(-c.until, 'day')}` : `In ${plural(c.until, 'day')}`;
  }

  const spec = {
    inputs: [
      { id: 'contacts', label: 'Contacts', type: 'rows', rowName: 'contact', wide: true, columns: [
        { id: 'name', label: 'Name', placeholder: 'Ahmed Raza' }, { id: 'phone', label: 'Phone', placeholder: '0300-1234567' }, { id: 'city', label: 'City' },
        { id: 'status', label: 'Status', type: 'select', value: 'lead', options: Object.keys(STATUS).map(k => ({ value: k, label: STATUS[k] })) },
        { id: 'last', label: 'Last contact', type: 'date' }, { id: 'next', label: 'Follow up on', type: 'date' }, { id: 'notes', label: 'Notes' }],
        value: [
          { name: 'Ahmed Raza', phone: '0300-1234567', city: 'Lahore', status: 'lead', last: '2026-12-01', next: '2026-12-14', notes: 'Wants price for 50 cartons' },
          { name: 'Fatima Traders', phone: '042-35761234', city: 'Lahore', status: 'customer', last: '2026-11-20', next: '2026-12-17', notes: 'Monthly order, pays by cheque' },
          { name: 'Usman Ali', phone: '0333-7654321', city: 'Multan', status: 'lead', last: '', next: '2026-12-22', notes: 'Met at expo' }] },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'within', label: 'Coming up within (days)', type: 'number', value: '7' },
      { id: 'search', label: 'Search (name, phone, city or note)', type: 'text', value: '' },
      { id: 'show', label: 'Show', type: 'select', value: 'all', options: Object.keys(SHOW).map(k => ({ value: k, label: SHOW[k] })) }
    ],
    compute(v) {
      const today = L.parseDate(v.today, 'Today', { minYear: 1990, maxYear: 2100 });
      const within = blank(v.within) ? 7 : L.num(v.within, 'Coming up within (days)', { integer: true, min: 0, max: 365 });
      L.choice(SHOW, v.show, 'list to show');
      const list = contacts(v.contacts, today);
      const overdue = list.filter(c => c.until !== null && c.until < 0);
      const dueToday = list.filter(c => c.until === 0);
      const soon = list.filter(c => c.until !== null && c.until > 0 && c.until <= within);
      const term = clean(v.search).toLowerCase();
      if (term.length > 60) L.fail('Keep the search under 60 characters.');
      let shown = list.filter(c => !term || [c.name, c.phone, c.city, c.notes].some(f => f.toLowerCase().includes(term)) || (term.replace(/\D/g, '') && c.phone.replace(/\D/g, '').includes(term.replace(/\D/g, ''))));
      if (v.show === 'due') shown = shown.filter(c => c.until !== null && c.until <= within);
      shown.sort((a, b) => (a.until === null) - (b.until === null) || (a.until || 0) - (b.until || 0) || a.name.localeCompare(b.name));
      const names = arr => arr.length ? `${arr.length}: ${arr.map(c => c.name).join(', ')}` : 'None';
      const counts = Object.keys(STATUS).map(k => [STATUS[k], list.filter(c => c.status === STATUS[k]).length]).filter(x => x[1]).map(([s, n]) => `${n} ${s.toLowerCase()}${n === 1 ? '' : 's'}`);
      const phones = new Map();
      for (const c of list) if (c.phone) { const d = c.phone.replace(/\D/g, '').slice(-10); phones.set(d, (phones.get(d) || []).concat(c.name)); }
      const dupes = [...phones.values()].filter(n => n.length > 1);
      return {
        items: [{ label: 'Overdue follow-ups', value: names(overdue), highlight: overdue.length > 0 },
          { label: 'Due today', value: names(dueToday) },
          { label: `Coming up in the next ${plural(within, 'day')}`, value: names(soon) },
          { label: 'Contacts', value: `${list.length} (${counts.join(', ')})` + (list.some(c => !c.next) ? `; ${list.filter(c => !c.next).length} with no follow-up date` : '') }],
        table: { caption: term ? `${shown.length} of ${list.length} contacts match "${clean(v.search)}"` : 'Sorted by follow-up date, overdue first',
          columns: ['Name', 'Phone', 'City', 'Status', 'Follow up', 'When', 'Last contact', 'Notes'],
          rows: shown.length ? shown.map(c => [c.name, c.phone, c.city, c.status, c.next ? L.formatDate(c.next) : '', when(c), c.last ? (c.sinceLast === 0 ? 'Today' : plural(c.sinceLast, 'day') + ' ago') : '—', c.notes])
            : [['No contacts match', '', '', '', '', '', '', '']] },
        note: dupes.length ? 'The same phone number is used by: ' + dupes.map(n => n.join(' and ')).join('; ') + '.' : 'Your list is saved in this browser only. Use Download CSV for a backup.'
      };
    }
  };
  return { meta, spec, contacts };
});
