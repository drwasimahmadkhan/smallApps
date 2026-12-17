(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'daily-planner',
    name: 'Daily Planner',
    tagline: 'Time-block your day by the hour',
    features: ['Blocks with a start, an end, what you will do and a category (work, study, prayer, family...)',
      'An hour-by-hour grid of your day (or half-hour), showing partial blocks with their exact times',
      'Planned and free time, the longest free gap, and any blocks that clash',
      'Time per category, and "right now" when the plan is for today',
      'Saved in this browser; copy or download the day as a plain agenda']
  };
  const CATS = { work: 'Work', study: 'Study', health: 'Health and exercise', prayer: 'Prayer', meals: 'Meals and breaks', family: 'Family and friends', chores: 'Chores and errands', rest: 'Rest', other: 'Other' };
  const two = n => String(n).padStart(2, '0');
  const hhmm = m => `${two(Math.floor(m / 60))}:${two(m % 60)}`;
  const dur = m => { const h = Math.floor(m / 60), r = m % 60; return h && r ? `${h} h ${r} min` : h ? `${h} h` : `${r} min`; };
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  /** "09:30" -> 570 minutes. allowEnd lets "24:00" mean midnight at the end of the day. */
  function toMin(s, label, allowEnd) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(str(s));
    if (!m) L.fail(`Enter ${label} as a 24-hour time like 09:00 or 17:30.`);
    const v = +m[1] * 60 + +m[2];
    if (+m[2] > 59 || v > 1440 || (v === 1440 && !allowEnd)) L.fail(`${L.sentence(label)} must be a time from 00:00 to ${allowEnd ? '24:00' : '23:59'}.`);
    return v;
  }

  function readBlocks(rows) {
    return rows.map((r, i) => {
      const what = str(r.what);
      if (!what && !str(r.start) && !str(r.end)) return null; // blank row
      if (!what) L.fail(`Row ${i + 1}: write what you will do.`);
      if (what.length > 120) L.fail(`Row ${i + 1}: keep the activity under 120 characters.`);
      const start = toMin(r.start, `the start on row ${i + 1}`);
      const end = toMin(r.end, `the end on row ${i + 1}`, true);
      if (end <= start) L.fail(`Row ${i + 1}: the end (${str(r.end)}) must be after the start (${str(r.start)}). Split a block that runs past midnight.`);
      const cat = str(r.category) || 'other';
      L.choice(CATS, cat, `category on row ${i + 1}`);
      return { what, start, end, cat, row: i };
    }).filter(Boolean).sort((a, b) => a.start - b.start || a.end - b.end || a.row - b.row);
  }

  /** Merged covered intervals of the blocks, clipped to [from, to]. */
  function covered(blocks, from, to) {
    const out = [];
    for (const b of blocks) {
      const s = Math.max(b.start, from), e = Math.min(b.end, to);
      if (e <= s) continue;
      const last = out[out.length - 1];
      if (last && s <= last[1]) last[1] = Math.max(last[1], e); else out.push([s, e]);
    }
    return out;
  }

  function clashes(blocks) {
    const out = [];
    for (let i = 0; i < blocks.length; i++) {
      for (let j = i + 1; j < blocks.length && blocks[j].start < blocks[i].end; j++) {
        out.push(`${blocks[i].what} and ${blocks[j].what} (${hhmm(blocks[j].start)}–${hhmm(Math.min(blocks[i].end, blocks[j].end))})`);
      }
    }
    return out;
  }

  const clock = { now: () => new Date() };
  let tick = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 30000);
  }

  const spec = {
    inputs: [
      { id: 'date', label: 'Day', type: 'date', value: () => L.todayISO() },
      { id: 'dayStart', label: 'My day starts at', type: 'time', value: '06:00' },
      { id: 'dayEnd', label: 'My day ends at', type: 'time', value: '22:00' },
      { id: 'slot', label: 'Grid', type: 'select', value: '60', options: [{ value: '60', label: 'By the hour' }, { value: '30', label: 'By the half-hour' }] },
      { id: 'blocks', label: 'Time blocks', type: 'rows', rowName: 'block', columns: [
        { id: 'start', label: 'From', type: 'time' },
        { id: 'end', label: 'To', type: 'time' },
        { id: 'what', label: 'What', placeholder: 'Office work' },
        { id: 'category', label: 'Category', type: 'select', value: 'work', options: Object.keys(CATS).map(k => ({ value: k, label: CATS[k] })) }],
        value: [
          { start: '06:00', end: '07:00', what: 'Fajr and morning walk', category: 'health' },
          { start: '09:00', end: '13:00', what: 'Office work', category: 'work' },
          { start: '13:00', end: '14:00', what: 'Lunch and Zuhr', category: 'meals' },
          { start: '14:00', end: '17:00', what: 'Office work', category: 'work' },
          { start: '19:30', end: '21:00', what: 'Family time', category: 'family' }
        ] }
    ],
    compute(v) {
      const date = L.parseDate(v.date, 'Day', { minYear: 2000, maxYear: 2100 });
      const from = toMin(v.dayStart, 'the start of your day');
      const to = toMin(v.dayEnd, 'the end of your day', true);
      if (to <= from) L.fail('Your day must end after it starts (use 24:00 for midnight).');
      const slot = Number(L.choice({ 60: 60, 30: 30 }, str(v.slot), 'grid'));
      const rows = Array.isArray(v.blocks) ? v.blocks : [];
      if (rows.length > 100) L.fail('Keep the day under 100 blocks.');
      const blocks = readBlocks(rows);
      // The grid covers the day, stretched to show any block outside it.
      const gFrom = Math.floor(Math.min(from, ...blocks.map(b => b.start)) / slot) * slot;
      const gTo = Math.ceil(Math.max(to, ...blocks.map(b => b.end)) / slot) * slot;
      const grid = [];
      for (let t = gFrom; t < gTo; t += slot) {
        const here = blocks.filter(b => b.start < t + slot && b.end > t);
        grid.push([`${hhmm(t)}–${hhmm(t + slot)}`, here.map(b => b.start <= t && b.end >= t + slot ? b.what : `${b.what} (${hhmm(b.start)}–${hhmm(b.end)})`).join(' / ') || '·', here.map(b => CATS[b.cat]).filter((c, i, a) => a.indexOf(c) === i).join(', ')]);
      }
      const inDay = covered(blocks, from, to);
      const planned = L.sum(inDay.map(([s, e]) => e - s));
      const gaps = [];
      let at = from;
      for (const [s, e] of inDay) { if (s > at) gaps.push([at, s]); at = e; }
      if (to > at) gaps.push([at, to]);
      const longest = gaps.reduce((a, g) => (!a || g[1] - g[0] > a[1] - a[0] ? g : a), null);
      const cl = clashes(blocks);
      const outside = blocks.filter(b => b.start < from || b.end > to).length;
      const perCat = {};
      for (const b of blocks) perCat[b.cat] = (perCat[b.cat] || 0) + b.end - b.start;
      const items = [
        { label: L.longDate(date), value: `${blocks.length} block${blocks.length === 1 ? '' : 's'} planned` },
        { label: 'Planned time in your day', value: `${dur(planned)} of ${dur(to - from)}` + (cl.length ? ' (overlaps counted once)' : '') },
        { label: 'Free time', value: dur(to - from - planned) },
        { label: 'Longest free gap', value: longest ? `${dur(longest[1] - longest[0])} (${hhmm(longest[0])}–${hhmm(longest[1])})` : 'None: the whole day is planned' },
        { label: 'Clashes', value: cl.length ? cl.join('; ') : 'None', highlight: cl.length > 0 }
      ];
      if (outside) items.push({ label: 'Outside your day', value: `${outside} block${outside === 1 ? '' : 's'} start before ${hhmm(from)} or end after ${hhmm(to)} (shown in the grid, not counted above)` });
      const n = clock.now();
      const isToday = n.getFullYear() === date.getUTCFullYear() && n.getMonth() === date.getUTCMonth() && n.getDate() === date.getUTCDate();
      if (isToday) {
        const m = n.getHours() * 60 + n.getMinutes();
        const cur = blocks.filter(b => b.start <= m && b.end > m);
        const next = blocks.find(b => b.start > m);
        items.splice(1, 0, { label: `Right now (${hhmm(m)})`, value: cur.length ? cur.map(b => `${b.what} until ${hhmm(b.end)}`).join(' / ') : next ? `Free until ${hhmm(next.start)} (${next.what})` : 'Free for the rest of the day', highlight: true });
      }
      scheduleTick(isToday);
      const order = Object.keys(CATS).filter(k => perCat[k]);
      return {
        items,
        table: { caption: 'Your day', columns: ['Time', 'Plan', 'Category'], rows: grid },
        bars: order.map(k => ({ label: CATS[k], value: perCat[k], display: dur(perCat[k]) })),
        text: `${L.longDate(date)}\n` + (blocks.length ? blocks.map(b => `${hhmm(b.start)}–${hhmm(b.end)}  ${b.what} [${CATS[b.cat]}]`).join('\n') : '(nothing planned yet)'),
        filename: `plan-${L.formatDate(date)}.txt`,
        note: 'Saved in this browser only. The plan does not alert you: this page cannot ring or notify when it is closed.'
      };
    }
  };
  return { meta, spec, readBlocks, covered, clashes, clock, CATS };
});
