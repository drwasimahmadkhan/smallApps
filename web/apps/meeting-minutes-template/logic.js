(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'meeting-minutes-template',
    name: 'Meeting Minutes Template',
    tagline: 'Structured minutes with actions and owners',
    features: ['Fill in the blanks: title, date, time, place, chair, attendees and apologies', 'Agenda, decisions and action items, numbered for you',
      'Every action has an owner and a due date, sorted by date, with a count per person', 'Warns when an owner was not at the meeting; copy, download or print the minutes']
  };
  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const lines = x => String(x === undefined || x === null ? '' : x).split(/\r?\n/).map(s => s.trim().replace(/^(\d+[.)]|[-*•])\s+/, '')).filter(Boolean);
  const names = x => String(x === undefined || x === null ? '' : x).split(/[,\n]/).map(s => s.trim()).filter(Boolean);

  function time(value, label) {
    const s = str(value);
    if (!s) return null;
    const m = /^(\d{1,2}):(\d{2})$/.exec(s);
    if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) L.fail(`Enter ${label} as a 24-hour time like 14:30.`);
    return Number(m[1]) * 60 + Number(m[2]);
  }
  const hhmm = t => String(Math.floor(t / 60)).padStart(2, '0') + ':' + String(t % 60).padStart(2, '0');
  const dur = m => (m >= 60 ? `${Math.floor(m / 60)} h` + (m % 60 ? ` ${m % 60} min` : '') : `${m} min`);

  function build(v) {
    const title = str(v.title);
    if (!title) L.fail('Give the meeting a title.');
    if (title.length > 150) L.fail('Keep the title under 150 characters.');
    const date = L.parseDate(v.date, 'Meeting date');
    const start = time(v.start, 'the start time'), end = time(v.end, 'the end time');
    if (end !== null && start === null) L.fail('Add the start time too, or leave the end time blank.');
    if (end !== null && end <= start) L.fail('The end time must be after the start time.');
    const present = names(v.attendees), absent = names(v.apologies);
    if (!present.length) L.fail('List who attended, separated by commas.');
    if (present.length > 300) L.fail('List at most 300 attendees.');
    const agenda = lines(v.agenda), decisions = lines(v.decisions);
    const both = present.find(p => absent.some(a => a.toLowerCase() === p.toLowerCase()));
    if (both) L.fail(`${both} is listed as both present and absent.`);
    const actions = (Array.isArray(v.actions) ? v.actions : []).map((a, i) => {
      const what = str(a.action), owner = str(a.owner), due = str(a.due);
      if (!what && !owner && !due) return null;
      if (!what) L.fail(`Action ${i + 1}: describe the action.`);
      if (!owner) L.fail(`Action ${i + 1}: say who owns "${what.slice(0, 40)}".`);
      return { what, owner, due: due ? L.parseDate(due, `Action ${i + 1} due date`) : null, n: i };
    }).filter(Boolean);
    if (actions.length > 200) L.fail('List at most 200 actions.');
    actions.sort((a, b) => (a.due ? a.due.getTime() : Infinity) - (b.due ? b.due.getTime() : Infinity) || a.n - b.n);
    const known = new Set(present.map(p => p.toLowerCase()));
    const outsiders = [...new Set(actions.map(a => a.owner).filter(o => !known.has(o.toLowerCase())))];
    const early = actions.filter(a => a.due && a.due < date).map(a => a.what);
    if (early.length) L.fail(`"${early[0].slice(0, 40)}" is due before the meeting date.`);

    const out = ['MINUTES OF MEETING', title, '',
      `Date: ${L.longDate(date)}`];
    if (start !== null) out.push(`Time: ${hhmm(start)}` + (end !== null ? ` to ${hhmm(end)} (${dur(end - start)})` : ''));
    if (str(v.place)) out.push(`Place: ${str(v.place)}`);
    if (str(v.chair)) out.push(`Chair: ${str(v.chair)}`);
    if (str(v.scribe)) out.push(`Minutes taken by: ${str(v.scribe)}`);
    out.push(`Present (${present.length}): ${present.join(', ')}`);
    out.push(`Apologies: ${absent.length ? absent.join(', ') : 'none'}`);
    const section = (head, items) => { out.push('', head); out.push(...(items.length ? items.map((x, i) => `${i + 1}. ${x}`) : ['None recorded.'])); };
    section('AGENDA', agenda);
    section('DECISIONS', decisions);
    section('ACTION ITEMS', actions.map(a => `${a.what} | Owner: ${a.owner} | Due: ${a.due ? L.formatDate(a.due) : 'no date'}`));
    if (str(v.next)) out.push('', `NEXT MEETING: ${str(v.next)}`);
    const perOwner = new Map();
    for (const a of actions) perOwner.set(a.owner, (perOwner.get(a.owner) || 0) + 1);
    return { text: out.join('\n'), present, absent, actions, outsiders, perOwner, agenda, decisions, minutes: end !== null ? end - start : null };
  }

  const spec = {
    inputs: [
      { id: 'title', label: 'Meeting title', type: 'text', value: 'Monthly staff meeting', wide: true },
      { id: 'date', label: 'Date', type: 'date', value: '2026-12-16' },
      { id: 'start', label: 'Start time (24-hour)', type: 'time', value: '10:00' },
      { id: 'end', label: 'End time', type: 'time', value: '11:15' },
      { id: 'place', label: 'Place or link', type: 'text', value: 'Head office, Room 2' },
      { id: 'chair', label: 'Chaired by', type: 'text', value: 'Imran Ali' },
      { id: 'scribe', label: 'Minutes taken by', type: 'text', value: 'Sana Tariq' },
      { id: 'attendees', label: 'Present (comma separated)', type: 'textarea', rows: 2, value: 'Imran Ali, Sana Tariq, Bilal Ahmed, Fatima Noor' },
      { id: 'apologies', label: 'Apologies / absent (comma separated)', type: 'text', value: 'Usman Raza' },
      { id: 'agenda', label: 'Agenda (one item per line)', type: 'textarea', rows: 3, value: 'Sales for November\nWinter office timings\nAnnual dinner' },
      { id: 'decisions', label: 'Decisions (one per line)', type: 'textarea', rows: 3, value: 'Office opens at 9:30 from 1 January\nAnnual dinner on 20 January' },
      { id: 'actions', label: 'Action items', type: 'rows', rowName: 'action', columns: [
        { id: 'action', label: 'Action', placeholder: 'Send the sales report' }, { id: 'owner', label: 'Owner', placeholder: 'Name' }, { id: 'due', label: 'Due date', type: 'date' }],
        value: [
          { action: 'Circulate new office timings', owner: 'Sana Tariq', due: '2026-12-18' },
          { action: 'Book venue for the dinner', owner: 'Bilal Ahmed', due: '2026-12-31' },
          { action: 'Share November sales report', owner: 'Fatima Noor', due: '2026-12-17' }
        ] },
      { id: 'next', label: 'Next meeting (optional)', type: 'text', value: 'Wednesday 13 January 2027, 10:00' }
    ],
    compute(v) {
      const r = build(v);
      const items = [
        { label: 'Action items', value: String(r.actions.length) },
        { label: 'Present / absent', value: `${r.present.length} / ${r.absent.length}` },
        { label: 'Agenda items / decisions', value: `${r.agenda.length} / ${r.decisions.length}` },
        { label: 'Length', value: r.minutes === null ? 'no end time' : dur(r.minutes) },
        { label: 'Actions per owner', value: [...r.perOwner].map(([o, n]) => `${o} ${n}`).join(', ') || 'none' }
      ];
      if (r.outsiders.length) items.push({ label: 'Owners who were not at the meeting', value: r.outsiders.join(', '), highlight: true });
      return {
        items, text: r.text, filename: 'minutes.txt',
        table: { caption: 'Actions by due date', columns: ['#', 'Action', 'Owner', 'Due'], rows: r.actions.map((a, i) => [i + 1, a.what, a.owner, a.due ? L.formatDate(a.due) : '—']) },
        note: r.outsiders.length ? 'Some owners were not in the meeting: make sure someone tells them about their action.' : 'Send the minutes within a day or two, while everyone remembers.'
      };
    }
  };
  return { meta, spec, build };
});
