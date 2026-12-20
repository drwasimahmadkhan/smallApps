(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'mood-tracker', name: 'Mood Tracker', tagline: 'Rate your mood daily and see trends',
    features: ['Rate each day from 1 (very bad) to 5 (great) and add tags like work, sleep or exercise; kept in this browser only', 'Average, best and worst days, and the trend per week',
      'Recent days compared with the days before', 'Average mood for each tag and each weekday, to spot what lifts or lowers you'] };

  const WORDS = ['', 'Very bad', 'Bad', 'Okay', 'Good', 'Great'];
  const word = x => WORDS[Math.min(5, Math.max(1, Math.round(x)))];

  /** Least-squares slope of mood against day number (mood points per day). */
  function slope(points) {
    const n = points.length;
    if (n < 2) return 0;
    const mx = L.sum(points.map(p => p.x)) / n, my = L.sum(points.map(p => p.y)) / n;
    const sxx = L.sum(points.map(p => (p.x - mx) ** 2));
    return sxx === 0 ? 0 : L.sum(points.map(p => (p.x - mx) * (p.y - my))) / sxx;
  }

  const spec = {
    inputs: [
      { id: 'rows', label: 'Mood log', type: 'rows', rowName: 'day', wide: true, columns: [
        { id: 'date', label: 'Date', type: 'date' },
        { id: 'mood', label: 'Mood', type: 'select', value: '3', options: [5, 4, 3, 2, 1].map(k => ({ value: String(k), label: `${k} – ${WORDS[k]}` })) },
        { id: 'tags', label: 'Tags (comma separated)', placeholder: 'work, slept badly' }],
        value: [{ date: '2026-12-01', mood: '2', tags: 'work' }, { date: '2026-12-02', mood: '3', tags: 'work, slept badly' }, { date: '2026-12-03', mood: '3', tags: '' },
          { date: '2026-12-04', mood: '4', tags: 'friends' }, { date: '2026-12-05', mood: '4', tags: '' }, { date: '2026-12-06', mood: '5', tags: 'exercise, family' },
          { date: '2026-12-07', mood: '4', tags: 'exercise' }] },
      { id: 'window', label: 'Compare the last N days with the N days before', type: 'number', value: '3' },
      { id: 'minTag', label: 'Show tags used on at least (days)', type: 'number', value: '1' }
    ],
    compute(v) {
      const win = L.num(v.window, 'Days to compare', { integer: true, min: 1, max: 90 });
      const minTag = L.num(v.minTag, 'Minimum days for a tag', { integer: true, min: 1, max: 365 });
      const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
      const days = new Map();
      (v.rows || []).forEach((r, i) => {
        const n = i + 1;
        if (blank(r.date) && blank(r.tags)) return;
        const date = L.formatDate(L.parseDate(r.date, `the date on row ${n}`, { minYear: 2000, maxYear: 2200 }));
        const mood = L.num(r.mood, `the mood on row ${n}`, { integer: true, min: 1, max: 5 });
        const tags = String(r.tags || '').split(',').map(t => t.trim().toLowerCase()).filter(Boolean);
        if (!days.has(date)) days.set(date, { date, moods: [], tags: new Set() });
        days.get(date).moods.push(mood);
        tags.forEach(t => days.get(date).tags.add(t));
      });
      if (!days.size) L.fail('Add at least one day with a date and a mood.');
      const list = [...days.values()].map(d => Object.assign(d, { mood: L.sum(d.moods) / d.moods.length, dt: L.parseDate(d.date) })).sort((a, b) => a.dt - b.dt);
      const first = list[0].dt, last = list[list.length - 1].dt;
      const avg = a => a.length ? L.sum(a.map(d => d.mood)) / a.length : NaN;
      const all = avg(list);
      const back = d => L.daysBetween(d.dt, last);
      const recent = list.filter(d => back(d) < win), before = list.filter(d => back(d) >= win && back(d) < 2 * win);
      const perWeek = slope(list.map(d => ({ x: L.daysBetween(first, d.dt), y: d.mood }))) * 7;
      const best = list.reduce((m, d) => d.mood > m.mood ? d : m), worst = list.reduce((m, d) => d.mood < m.mood ? d : m);
      const tagMap = new Map();
      list.forEach(d => d.tags.forEach(t => { if (!tagMap.has(t)) tagMap.set(t, []); tagMap.get(t).push(d); }));
      const tagRows = [...tagMap].filter(([, a]) => a.length >= minTag).map(([t, a]) => [t, a.length, avg(a)]).sort((a, b) => b[2] - a[2] || b[1] - a[1]);
      const byWd = L.WEEKDAYS.map((w, i) => [w, list.filter(d => d.dt.getUTCDay() === i)]).filter(([, a]) => a.length);
      const f1 = x => L.fmt(x, 1);
      let trend = 'not enough days yet';
      if (list.length >= 3) trend = Math.abs(perWeek) < 0.1 ? 'steady' : `${perWeek > 0 ? '+' : '−'}${f1(Math.abs(perWeek))} points a week (${perWeek > 0 ? 'improving' : 'getting lower'})`;
      const span = L.daysBetween(first, last) + 1;
      const lowRun = list.slice(-14).filter(d => d.mood <= 2).length;
      return {
        items: [
          { label: 'Average mood', value: `${f1(all)} of 5 (${word(all)})`, highlight: true },
          { label: `Last ${win} day${win === 1 ? '' : 's'} vs the ${win} before`, value: before.length ? `${f1(avg(recent))} vs ${f1(avg(before))} (${avg(recent) - avg(before) >= 0 ? '+' : '−'}${f1(Math.abs(avg(recent) - avg(before)))})` : `${f1(avg(recent))} (no earlier days to compare)` },
          { label: 'Trend', value: trend },
          { label: 'Best day', value: `${best.date} (${f1(best.mood)})` + (best.tags.size ? ': ' + [...best.tags].join(', ') : '') },
          { label: 'Hardest day', value: `${worst.date} (${f1(worst.mood)})` + (worst.tags.size ? ': ' + [...worst.tags].join(', ') : '') },
          { label: 'Days logged', value: `${list.length} of ${span}` }
        ],
        bars: list.slice(-14).map(d => ({ label: d.date.slice(5), value: d.mood, max: 5, display: f1(d.mood) })),
        table: { caption: 'Average mood by tag', columns: ['Tag', 'Days', 'Average', 'vs your average'],
          rows: tagRows.length ? tagRows.map(([t, c, a]) => [t, c, f1(a), (a - all >= 0 ? '+' : '−') + f1(Math.abs(a - all))]) : [['No tags yet', '', '', '']] },
        text: 'Average by weekday\n' + byWd.map(([w, a]) => `${w.padEnd(10)} ${f1(avg(a))}  (${a.length} day${a.length === 1 ? '' : 's'})`).join('\n'),
        note: (lowRun >= 7 ? 'Many of your recent days were low. Talking to someone you trust or a doctor can help; if you ever feel unsafe, call your local emergency number or a helpline. ' : '') +
          'Tags show what tends to come with good or bad days, not what causes them.'
      };
    }
  };
  return { meta, spec, slope };
});
