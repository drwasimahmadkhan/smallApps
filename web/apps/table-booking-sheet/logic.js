(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'table-booking-sheet', name: 'Table Booking Sheet', tagline: 'Simple reservations list for a small restaurant',
    features: ['Gives each booking the smallest free table that fits, for as long as a sitting lasts', 'Keeps a table you chose for a guest, or joined tables like T3+T4, and warns if it clashes or is too small',
      'Bookings that cannot be seated go on a waiting list', 'Covers for the night and the busiest time', 'A sheet in time order to print for the host stand, or download as CSV'] };

  const CLOCKS = { h12: '12-hour (8:30 pm)', h24: '24-hour (20:30)' };
  const str = x => String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');

  function parseTime(value, label) {
    const s = str(value).toLowerCase().replace(/\./g, '');
    const m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$/.exec(s);
    if (!m || (m[2] === undefined && !m[3])) L.fail(`Enter ${label} as a time like 20:30 or 8:30 pm.`);
    let h = +m[1];
    const min = m[2] === undefined ? 0 : +m[2];
    if (min > 59) L.fail(`${L.sentence(label)} has more than 59 minutes.`);
    if (m[3]) { if (h < 1 || h > 12) L.fail(`${L.sentence(label)}: with am or pm the hour must be 1 to 12.`); h = (h % 12) + (m[3] === 'pm' ? 12 : 0); }
    else if (h > 23) L.fail(`${L.sentence(label)}: the hour must be 0 to 23.`);
    return h * 60 + min;
  }

  function clock(mins, style) {
    const t = ((mins % 1440) + 1440) % 1440, h = Math.floor(t / 60), mm = String(t % 60).padStart(2, '0');
    return style === 'h24' ? `${String(h).padStart(2, '0')}:${mm}` : `${h % 12 === 0 ? 12 : h % 12}:${mm} ${h < 12 ? 'am' : 'pm'}`;
  }

  /** "T1:2, T2:4" or one "name: seats" per line. */
  function parseTables(text) {
    const out = [];
    String(text === undefined || text === null ? '' : text).split(/[\n,;]+/).map(s => s.trim()).filter(Boolean).forEach(part => {
      const m = /^(.+?)\s*:\s*(\S+)$/.exec(part);
      if (!m) L.fail(`"${part.slice(0, 30)}": write each table as name: seats, like T1: 4.`);
      const name = m[1].trim();
      if (name.length > 20) L.fail(`Table name "${name.slice(0, 20)}…" is too long (20 characters at most).`);
      if (out.some(t => t.name.toLowerCase() === name.toLowerCase())) L.fail(`Table ${name} is listed twice.`);
      out.push({ name, seats: L.num(m[2], `the seats at table ${name}`, { integer: true, min: 1, max: 100 }), order: out.length });
    });
    if (!out.length) L.fail('List your tables, like T1: 2, T2: 4, T3: 6.');
    if (out.length > 60) L.fail('Use at most 60 tables.');
    return out;
  }

  const overlaps = (a, b, d) => a < b + d && b < a + d;

  /**
   * Seat bookings: first those with a chosen table (in time order), then the rest in
   * time order (bigger parties first at the same time), each at the smallest free table that fits.
   */
  function seat(tables, bookings, dur) {
    const held = new Map(tables.map(t => [t.name, []]));
    const byName = new Map(tables.map(t => [t.name.toLowerCase(), t]));
    const free = (t, at) => held.get(t.name).every(b => !overlaps(b.at, at, dur));
    const order = bookings.slice().sort((a, b) => a.at - b.at || b.people - a.people || a.row - b.row);
    for (const b of order.filter(x => x.want)) {
      // "T3+T4" joins tables for a big group: all of them must be free.
      const ts = b.want.split('+').map(n => n.trim()).filter(Boolean).map(n => {
        const t = byName.get(n.toLowerCase());
        if (!t) L.fail(`${b.name}: there is no table called "${n}".`);
        return t;
      });
      if (!ts.length || new Set(ts).size !== ts.length) L.fail(`${b.name}: write the table as a name like T3, or joined tables like T3+T4.`);
      const seats = L.sum(ts.map(t => t.seats));
      b.table = ts.map(t => t.name).join('+');
      let clash = null;
      for (const t of ts) { const o = held.get(t.name).find(x => overlaps(x.at, b.at, dur)); if (o && !clash) clash = { t, o }; }
      if (clash) b.status = `Clash: ${clash.t.name} is booked for ${clash.o.name}`;
      else { ts.forEach(t => held.get(t.name).push(b)); b.status = seats < b.people ? `Seated, but ${b.table} has only ${seats} seats` : 'Seated'; b.seated = true; }
    }
    for (const b of order.filter(x => !x.want)) {
      const t = tables.filter(x => x.seats >= b.people && free(x, b.at)).sort((x, y) => x.seats - y.seats || x.order - y.order)[0];
      if (t) { held.get(t.name).push(b); b.table = t.name; b.status = 'Seated'; b.seated = true; }
      else { b.table = '—'; b.status = tables.some(x => x.seats >= b.people) ? 'Waiting list: no table that size free' : `Waiting list: no table seats ${b.people}`; }
    }
    return order;
  }

  function build(v) {
    const date = L.parseDate(v.date, 'the date');
    const tables = parseTables(v.tables);
    const dur = L.num(str(v.sitting) || '90', 'Sitting length', { integer: true, min: 15, max: 360 });
    L.choice(CLOCKS, v.clock, 'clock');
    const bookings = [];
    (Array.isArray(v.bookings) ? v.bookings : []).forEach((r, i) => {
      const name = str(r.name), phone = str(r.phone), ppl = str(r.people), time = str(r.time), want = str(r.table), note = str(r.note);
      if (!name && !phone && !ppl && !time && !want && !note) return;
      if (!name) L.fail(`Booking ${i + 1}: write the guest's name.`);
      if (name.length > 60 || note.length > 120) L.fail(`Booking ${i + 1}: keep the name under 60 and the note under 120 characters.`);
      if (phone && !/^\+?[0-9(][0-9 ()-]{6,19}$/.test(phone)) L.fail(`${name}: the phone number should be digits, spaces or dashes, like 0300-1234567.`);
      if (!ppl) L.fail(`${name}: how many people?`);
      if (!time) L.fail(`${name}: what time?`);
      bookings.push({ row: i, name, phone, people: L.num(ppl, `the number of people for ${name}`, { integer: true, min: 1, max: 200 }), at: parseTime(time, `${name}'s time`), want, note });
    });
    if (!bookings.length) L.fail('Add at least one booking with a name, people and time.');
    if (bookings.length > 300) L.fail('Use at most 300 bookings in one sheet.');
    const done = seat(tables, bookings, dur);
    // Busiest moment: the most guests seated at once, checked at each booking's start.
    let peak = { at: null, covers: 0 };
    for (const b of done.filter(x => x.seated)) {
      const c = L.sum(done.filter(x => x.seated && x.at <= b.at && b.at < x.at + dur).map(x => x.people));
      if (c > peak.covers || (c === peak.covers && b.at < peak.at)) peak = { at: b.at, covers: c };
    }
    return { date, tables, dur, done, peak };
  }

  const spec = {
    inputs: [
      { id: 'date', label: 'Date', type: 'date', value: () => L.todayISO() },
      { id: 'tables', label: 'Tables (name: seats)', type: 'textarea', rows: 3, wide: true, value: 'T1: 2, T2: 2, T3: 4, T4: 4, T5: 4, T6: 6, Family hall: 12' },
      { id: 'sitting', label: 'A sitting lasts (minutes)', type: 'number', value: '90' },
      { id: 'clock', label: 'Show times as', type: 'select', value: 'h12', options: Object.keys(CLOCKS).map(k => ({ value: k, label: CLOCKS[k] })) },
      { id: 'bookings', label: 'Bookings', type: 'rows', rowName: 'booking', columns: [
        { id: 'name', label: 'Name', placeholder: 'Mr Khan' }, { id: 'phone', label: 'Phone', placeholder: '0300-1234567' },
        { id: 'people', label: 'People', type: 'number' }, { id: 'time', label: 'Time', placeholder: '8:30 pm' },
        { id: 'table', label: 'Table (blank = choose for me; T3+T4 joins)', placeholder: '' }, { id: 'note', label: 'Note', placeholder: 'Birthday' }],
        value: [
          { name: 'Ali Raza', phone: '0300-1112233', people: '4', time: '7:00 pm', table: '', note: '' },
          { name: 'Sara Khan', phone: '0321-4455667', people: '2', time: '7:30 pm', table: '', note: 'Window seat' },
          { name: 'Sheikh family', phone: '0333-9988776', people: '11', time: '8:00 pm', table: 'Family hall', note: 'Birthday cake at 9' },
          { name: 'Bilal Ahmed', phone: '', people: '5', time: '8:00 pm', table: '', note: '' },
          { name: 'Hina Iqbal', phone: '0345-1234567', people: '3', time: '8:15 pm', table: '', note: 'High chair' }] }
    ],
    compute(v) {
      const s = build(v);
      const c = v.clock;
      const seated = s.done.filter(b => b.seated), waiting = s.done.filter(b => !b.seated);
      const covers = L.sum(s.done.map(b => b.people));
      return {
        items: [
          { label: 'Bookings', value: `${s.done.length} (${covers} people) on ${L.longDate(s.date)}` },
          { label: 'Seated', value: `${seated.length} booking${seated.length === 1 ? '' : 's'}, ${L.sum(seated.map(b => b.people))} people` },
          { label: 'Waiting list', value: waiting.length ? waiting.map(b => `${b.name} (${b.people}, ${clock(b.at, c)})`).join(', ') : 'Nobody', highlight: waiting.length > 0 },
          { label: 'Busiest time', value: s.peak.at === null ? '—' : `${clock(s.peak.at, c)}: ${s.peak.covers} of ${L.sum(s.tables.map(t => t.seats))} seats in use` }
        ],
        table: { caption: `Booking sheet, sittings of ${s.dur} minutes`, columns: ['Time', 'Until', 'Name', 'People', 'Table', 'Phone', 'Status', 'Note'],
          rows: s.done.map(b => [clock(b.at, c), clock(b.at + s.dur, c), b.name, b.people, b.table, b.phone || '—', b.status, b.note || '']) },
        note: 'For a big group, type joined tables in the Table box, like T3+T4. Tables are only joined when you say so. Each booking holds its table for one sitting.'
      };
    }
  };
  return { meta, spec, parseTables, parseTime, seat, build, clock };
});
