(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'meeting-agenda-builder', name: 'Meeting Agenda Builder', tagline: 'Agenda with time per item',
    features: ['Start and end time worked out for every item', 'Optional gap between items for questions or changeover', 'Warns when the agenda runs past the time you must finish by',
      'Marks each item as inform, discuss or decide, with minutes per kind', 'A clean agenda to print, copy into an email or download as CSV'] };

  const KINDS = { discuss: 'Discuss', decide: 'Decide', inform: 'Inform' };
  const CLOCKS = { h12: '12-hour (2:30 pm)', h24: '24-hour (14:30)' };
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  /** Minutes after midnight from "14:30", "2:30 pm" or "2 pm". */
  function parseTime(value, label) {
    const s = str(value).toLowerCase().replace(/\./g, '');
    const m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$/.exec(s);
    if (!m || (m[2] === undefined && !m[3])) L.fail(`Enter ${label} as a time like 14:30 or 2:30 pm.`);
    let h = +m[1];
    const min = m[2] === undefined ? 0 : +m[2];
    if (min > 59) L.fail(`${L.sentence(label)} has more than 59 minutes.`);
    if (m[3]) {
      if (h < 1 || h > 12) L.fail(`${L.sentence(label)}: with am or pm the hour must be 1 to 12.`);
      h = (h % 12) + (m[3] === 'pm' ? 12 : 0);
    } else if (h > 23) L.fail(`${L.sentence(label)}: the hour must be 0 to 23.`);
    return h * 60 + min;
  }

  /** Clock text for minutes after the start day's midnight; past midnight it says so. */
  function clock(mins, style) {
    const day = Math.floor(mins / 1440), t = mins % 1440, h = Math.floor(t / 60), m = t % 60;
    const mm = String(m).padStart(2, '0');
    const s = style === 'h24' ? `${String(h).padStart(2, '0')}:${mm}` : `${h % 12 === 0 ? 12 : h % 12}:${mm} ${h < 12 ? 'am' : 'pm'}`;
    return day ? s + ' (next day)' : s;
  }

  function duration(mins) {
    const h = Math.floor(mins / 60), m = mins % 60;
    return h ? `${h} h${m ? ' ' + m + ' min' : ''}` : `${m} min`;
  }

  function plan(v) {
    const title = str(v.title);
    if (!title) L.fail('Give the meeting a title.');
    if (title.length > 120) L.fail('Keep the title under 120 characters.');
    const date = str(v.date) ? L.parseDate(v.date, 'the date') : null;
    const start = parseTime(v.start, 'the start time');
    const gap = L.num(str(v.gap) || '0', 'Gap between items', { integer: true, min: 0, max: 60 });
    L.choice(CLOCKS, v.clock, 'clock');
    const items = [];
    (Array.isArray(v.items) ? v.items : []).forEach((row, i) => {
      const topic = str(row.topic), mins = str(row.minutes), owner = str(row.owner);
      if (!topic && !mins && !owner) return;
      if (!topic) L.fail(`Item ${i + 1}: write the topic.`);
      if (topic.length > 150 || owner.length > 60) L.fail(`Item ${i + 1}: keep the topic under 150 and the name under 60 characters.`);
      if (!mins) L.fail(`Item ${i + 1} (${topic.slice(0, 40)}): give it a number of minutes.`);
      const minutes = L.num(mins, `the minutes for item ${i + 1}`, { integer: true, min: 1, max: 480 });
      const kind = str(row.kind) || 'discuss';
      L.choice(KINDS, kind, `kind for item ${i + 1}`);
      items.push({ topic, owner, minutes, kind });
    });
    if (!items.length) L.fail('Add at least one agenda item with its minutes.');
    if (items.length > 40) L.fail('Use at most 40 items: a longer meeting needs to be split.');
    let t = start;
    const rows = items.map((it, i) => {
      if (i) t += gap;
      const from = t; t += it.minutes;
      return Object.assign({ from, to: t }, it);
    });
    const total = t - start;
    if (total > 24 * 60) L.fail('The agenda is longer than 24 hours. Check the minutes.');
    const endBy = str(v.endBy) ? parseTime(v.endBy, 'the must-end-by time') : null;
    let limit = null;
    if (endBy === start) L.fail('The must-end-by time is the same as the start time.');
    if (endBy !== null) limit = endBy > start ? endBy : endBy + 1440; // an end-by earlier than the start means the next day
    return { title, date, start, gap, rows, total, end: t, limit, location: str(v.location).slice(0, 120) };
  }

  const spec = {
    inputs: [
      { id: 'title', label: 'Meeting title', type: 'text', value: 'Monthly sales review', wide: true },
      { id: 'date', label: 'Date (optional)', type: 'date', value: '' },
      { id: 'start', label: 'Start time', type: 'time', value: '10:00' },
      { id: 'endBy', label: 'Must end by (optional)', type: 'time', value: '11:00' },
      { id: 'location', label: 'Place or video link (optional)', type: 'text', value: 'Conference room' },
      { id: 'gap', label: 'Gap between items (minutes)', type: 'number', value: '0' },
      { id: 'clock', label: 'Show times as', type: 'select', value: 'h12', options: Object.keys(CLOCKS).map(k => ({ value: k, label: CLOCKS[k] })) },
      { id: 'items', label: 'Agenda items', type: 'rows', rowName: 'item', columns: [
        { id: 'topic', label: 'Topic', placeholder: 'Sales figures' }, { id: 'owner', label: 'Who leads', placeholder: 'Name' },
        { id: 'minutes', label: 'Minutes', type: 'number', value: '10' },
        { id: 'kind', label: 'Kind', type: 'select', value: 'discuss', options: Object.keys(KINDS).map(k => ({ value: k, label: KINDS[k] })) }],
        value: [
          { topic: 'Welcome and last month\'s action points', owner: 'Hina', minutes: '10', kind: 'inform' },
          { topic: 'Sales figures by region', owner: 'Omar', minutes: '20', kind: 'discuss' },
          { topic: 'New distributor in Multan', owner: 'Hina', minutes: '20', kind: 'decide' },
          { topic: 'Any other business and next steps', owner: 'All', minutes: '10', kind: 'discuss' }] }
    ],
    compute(v) {
      const p = plan(v);
      const c = v.clock;
      const items = [
        { label: 'Time', value: `${clock(p.start, c)} to ${clock(p.end, c)}` },
        { label: 'Length', value: `${duration(p.total)} (${p.rows.length} item${p.rows.length === 1 ? '' : 's'}` + (p.gap && p.rows.length > 1 ? `, ${duration(p.gap * (p.rows.length - 1))} of gaps)` : ')') }
      ];
      if (p.limit !== null) {
        const d = p.end - p.limit;
        items.push({ label: 'Against the end time', value: d > 0 ? `${duration(d)} over: cut or move items` : d < 0 ? `${duration(-d)} to spare` : 'ends exactly on time', highlight: d > 0 });
      }
      const byKind = Object.keys(KINDS).map(k => [KINDS[k], L.sum(p.rows.filter(r => r.kind === k).map(r => r.minutes))]).filter(x => x[1] > 0);
      items.push({ label: 'Minutes by kind', value: byKind.map(([k, m]) => `${k} ${m}`).join(', ') });
      const head = [p.title.toUpperCase(), [p.date ? L.longDate(p.date) : '', `${clock(p.start, c)} to ${clock(p.end, c)}`, p.location].filter(Boolean).join(' | '), ''];
      const body = p.rows.map((r, i) => `${String(i + 1).padStart(2)}. ${clock(r.from, c).padEnd(c === 'h24' ? 5 : 8)}  ${r.topic} (${KINDS[r.kind].toLowerCase()}${r.owner ? ', ' + r.owner : ''}, ${r.minutes} min)`);
      return {
        items,
        table: { caption: 'Agenda', columns: ['#', 'Start', 'End', 'Topic', 'Leads', 'Minutes', 'Kind'], rows: p.rows.map((r, i) => [i + 1, clock(r.from, c), clock(r.to, c), r.topic, r.owner || '—', r.minutes, KINDS[r.kind]]) },
        text: head.concat(body).join('\n'), filename: 'agenda.txt'
      };
    }
  };
  return { meta, spec, parseTime, clock, duration, plan };
});
