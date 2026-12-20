(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'baby-feeding-log', name: 'Baby Feeding Log', tagline: 'Feeds, sleep and diapers tracker',
    features: ['Log breastfeeds, bottles, solids, sleep and wet or dirty diapers; kept in this browser only', 'Daily totals: feeds, bottle millilitres, nursing minutes, sleep hours and diapers',
      'Last feed and when the next one is likely due', 'Bottle amounts in ml or fl oz'] };

  const KIND = { breast: 'Breastfeed', bottle: 'Bottle', solid: 'Solid food', sleep: 'Sleep', wet: 'Wet diaper', dirty: 'Dirty diaper', both: 'Wet and dirty diaper' };
  const ML_PER_OZ = 29.5735;
  const hm = min => { const t = Math.round(min); return `${Math.floor(t / 60)} h ${String(t % 60).padStart(2, '0')} min`; };

  function entries(rows, oz) {
    const out = [];
    const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
    (rows || []).forEach((r, i) => {
      const n = i + 1;
      if (blank(r.date) && blank(r.time) && blank(r.minutes) && blank(r.amount)) return;
      const date = L.parseDate(r.date, `the date on row ${n}`, { minYear: 2000, maxYear: 2200 });
      const t = String(r.time || '').trim();
      const m = /^(\d{1,2}):(\d{2})$/.exec(t);
      if (!m || +m[1] > 23 || +m[2] > 59) L.fail(`Row ${n}: enter the time like 14:30 (24-hour).`);
      const kind = r.kind || 'breast';
      L.choice(KIND, kind, `activity on row ${n}`);
      let minutes = 0, ml = 0;
      if (kind === 'breast' || kind === 'sleep') minutes = L.num(r.minutes, `the minutes on row ${n}`, { positive: true, max: kind === 'sleep' ? 720 : 120 });
      else if (!blank(r.minutes)) minutes = L.num(r.minutes, `the minutes on row ${n}`, { min: 0, max: 120 });
      if (kind === 'bottle') ml = L.num(r.amount, `the amount on row ${n}`, { positive: true, max: oz ? 16 : 480 }) * (oz ? ML_PER_OZ : 1);
      else if (!blank(r.amount)) L.fail(`Row ${n}: an amount only belongs on a bottle feed. Clear it, or change the row to Bottle.`);
      out.push({ n, date, at: +m[1] * 60 + +m[2], time: t, kind, minutes, ml });
    });
    return out.sort((a, b) => a.date - b.date || a.at - b.at);
  }

  /** Totals per calendar day (sleep counts on the day it started). */
  function daily(list) {
    const days = new Map();
    for (const e of list) {
      const k = L.formatDate(e.date);
      if (!days.has(k)) days.set(k, { date: k, feeds: 0, ml: 0, breastMin: 0, sleepMin: 0, wet: 0, dirty: 0 });
      const d = days.get(k);
      if (e.kind === 'breast' || e.kind === 'bottle' || e.kind === 'solid') d.feeds++;
      d.ml += e.ml;
      if (e.kind === 'breast') d.breastMin += e.minutes;
      if (e.kind === 'sleep') d.sleepMin += e.minutes;
      if (e.kind === 'wet' || e.kind === 'both') d.wet++;
      if (e.kind === 'dirty' || e.kind === 'both') d.dirty++;
    }
    return [...days.values()];
  }

  const spec = {
    inputs: [
      { id: 'rows', label: 'Log', type: 'rows', rowName: 'entry', wide: true, columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'time', label: 'Time', type: 'time' },
        { id: 'kind', label: 'What', type: 'select', value: 'breast', options: Object.keys(KIND).map(k => ({ value: k, label: KIND[k] })) },
        { id: 'minutes', label: 'Minutes (nursing, sleep)', type: 'number' }, { id: 'amount', label: 'Bottle amount', type: 'number' }],
        value: [{ date: '2026-12-10', time: '06:00', kind: 'breast', minutes: '20', amount: '' }, { date: '2026-12-10', time: '07:00', kind: 'sleep', minutes: '120', amount: '' },
          { date: '2026-12-10', time: '09:00', kind: 'bottle', minutes: '', amount: '90' }, { date: '2026-12-10', time: '09:30', kind: 'wet', minutes: '', amount: '' }] },
      { id: 'unit', label: 'Bottle amounts in', type: 'select', value: 'ml', options: [{ value: 'ml', label: 'Millilitres (ml)' }, { value: 'oz', label: 'Fluid ounces (fl oz)' }] },
      { id: 'every', label: 'Usual time between feeds (hours)', type: 'number', value: '3', help: 'Newborns usually feed every 2 to 3 hours; your baby may differ.' }
    ],
    compute(v) {
      const oz = L.choice({ ml: false, oz: true }, v.unit, 'unit');
      const every = L.num(v.every, 'Time between feeds', { min: 0.5, max: 12 });
      const list = entries(v.rows, oz);
      if (!list.length) L.fail('Add at least one entry with a date and time.');
      const days = daily(list);
      const amt = ml => oz ? L.fmt(ml / ML_PER_OZ, 1) + ' fl oz' : L.fmt(ml, 0) + ' ml';
      const feeds = list.filter(e => e.kind === 'breast' || e.kind === 'bottle' || e.kind === 'solid');
      const last = feeds[feeds.length - 1];
      const latest = days[days.length - 1];
      const items = [];
      if (last) {
        const nextAt = last.at + Math.round(every * 60);
        const nextDay = L.addDays(last.date, Math.floor(nextAt / 1440)), mins = nextAt % 1440;
        items.push({ label: 'Last feed', value: `${L.formatDate(last.date)} ${last.time} (${KIND[last.kind].toLowerCase()})`, highlight: true });
        items.push({ label: 'Next feed due around', value: `${String(Math.floor(mins / 60)).padStart(2, '0')}:${String(mins % 60).padStart(2, '0')}` + (L.daysBetween(last.date, nextDay) ? ' on ' + L.formatDate(nextDay) : '') });
      } else items.push({ label: 'Last feed', value: 'no feeds logged yet', highlight: true });
      items.push({ label: `On ${latest.date}`, value: `${latest.feeds} feed${latest.feeds === 1 ? '' : 's'}, ${amt(latest.ml)} by bottle, ${latest.breastMin} min nursing` });
      items.push({ label: `Sleep on ${latest.date}`, value: hm(latest.sleepMin) });
      items.push({ label: `Diapers on ${latest.date}`, value: `${latest.wet} wet, ${latest.dirty} dirty` });
      if (days.length > 1) items.push({ label: `Average over ${days.length} days`, value: `${L.fmt(L.sum(days.map(d => d.feeds)) / days.length, 1)} feeds, ${amt(L.sum(days.map(d => d.ml)) / days.length)} by bottle, ${hm(L.sum(days.map(d => d.sleepMin)) / days.length)} sleep` });
      return {
        items,
        table: { caption: 'Day by day', columns: ['Date', 'Feeds', 'Bottle', 'Nursing', 'Sleep', 'Wet', 'Dirty'],
          rows: days.map(d => [d.date, d.feeds, amt(d.ml), d.breastMin + ' min', hm(d.sleepMin), d.wet, d.dirty]) },
        bars: days.slice(-7).map(d => ({ label: d.date.slice(5), value: d.feeds, display: d.feeds + ' feeds' })),
        note: 'After the first week, 6 or more wet diapers a day usually means a baby is getting enough milk. Call your doctor if there are fewer than that, if your baby is too sleepy to feed, or has a fever. A day counts only what you logged, so a half-logged day will look low. Sleep is counted on the day it started.'
      };
    }
  };
  return { meta, spec, entries, daily };
});
