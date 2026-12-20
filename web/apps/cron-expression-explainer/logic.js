(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'cron-expression-explainer',
    name: 'Cron Expression Explainer',
    tagline: 'Describe a cron schedule in plain words with next run times',
    features: ['Standard 5-field cron: lists, ranges, steps, month and weekday names', 'Shortcuts like @daily, @weekly and @hourly',
      'Plain-English description of the schedule', 'Next run times from any start time, and a warning for schedules that never run']
  };

  const MONTHS = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
  const DAYS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
  const FIELDS = [
    { name: 'minute', min: 0, max: 59 },
    { name: 'hour', min: 0, max: 23 },
    { name: 'day of month', min: 1, max: 31 },
    { name: 'month', min: 1, max: 12, names: MONTHS, base: 1 },
    { name: 'day of week', min: 0, max: 7, names: DAYS, base: 0 }
  ];
  const MACROS = { '@yearly': '0 0 1 1 *', '@annually': '0 0 1 1 *', '@monthly': '0 0 1 * *', '@weekly': '0 0 * * 0', '@daily': '0 0 * * *', '@midnight': '0 0 * * *', '@hourly': '0 * * * *' };

  function value(tok, f) {
    const up = tok.toUpperCase();
    if (f.names && f.names.includes(up)) return f.names.indexOf(up) + f.base;
    if (!/^\d+$/.test(tok)) L.fail(`"${tok}" is not a valid ${f.name} value.`);
    const n = Number(tok);
    if (n < f.min || n > f.max) L.fail(`${f.name.charAt(0).toUpperCase() + f.name.slice(1)} must be between ${f.min} and ${f.max} (got ${n}).`);
    return n;
  }

  /** Expand one field into a sorted array of values. */
  function parseField(text, f) {
    const set = new Set();
    for (const part of text.split(',')) {
      if (part === '') L.fail(`The ${f.name} field has an empty item (check the commas).`);
      const m = /^([^/]+)(?:\/(.+))?$/.exec(part);
      if (!m) L.fail(`"${part}" is not a valid ${f.name} item.`);
      let step = 1;
      if (m[2] !== undefined) {
        if (!/^\d+$/.test(m[2]) || Number(m[2]) < 1) L.fail(`The step in "${part}" must be a whole number of 1 or more.`);
        step = Number(m[2]);
      }
      let lo, hi;
      if (m[1] === '*') { lo = f.min; hi = f.max === 7 ? 6 : f.max; }
      else if (m[1].includes('-')) {
        const [a, b, extra] = m[1].split('-');
        if (extra !== undefined || a === '' || b === '') L.fail(`"${part}" is not a valid ${f.name} range.`);
        lo = value(a, f); hi = value(b, f);
        if (lo > hi) L.fail(`The range "${m[1]}" in the ${f.name} field runs backwards.`);
      } else { lo = value(m[1], f); hi = m[2] !== undefined ? (f.max === 7 ? 6 : f.max) : lo; }
      for (let x = lo; x <= hi; x += step) set.add(f.max === 7 && x === 7 ? 0 : x);
    }
    return [...set].sort((a, b) => a - b);
  }

  function parse(expr) {
    let s = String(expr || '').trim().replace(/\s+/g, ' ');
    if (!s) L.fail('Type a cron expression, for example */15 9-17 * * 1-5');
    const macro = s.toLowerCase();
    if (macro === '@reboot') L.fail('@reboot runs once when the computer starts, so it has no repeating schedule.');
    if (macro.startsWith('@')) { if (!MACROS[macro]) L.fail(`"${s}" is not a known shortcut. Use @yearly, @monthly, @weekly, @daily or @hourly.`); s = MACROS[macro]; }
    const parts = s.split(' ');
    if (parts.length === 6 || parts.length === 7) L.fail('This explains standard 5-field cron (minute hour day month weekday). Remove the seconds or year field.');
    if (parts.length !== 5) L.fail(`A cron expression has 5 fields separated by spaces; this one has ${parts.length}.`);
    const sets = parts.map((p, i) => parseField(p, FIELDS[i]));
    return { fields: parts, minute: sets[0], hour: sets[1], dom: sets[2], month: sets[3], dow: sets[4],
      domStar: parts[2].startsWith('*'), dowStar: parts[4].startsWith('*') };
  }

  // ---------- describing ----------
  const pad = n => String(n).padStart(2, '0');
  const WEEKDAY = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  function ord(n) { const s = ['th', 'st', 'nd', 'rd'], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); }
  function join(list) { return list.length <= 1 ? list.join('') : list.slice(0, -1).join(', ') + ' and ' + list[list.length - 1]; }
  function isFull(vals, lo, hi) { return vals.length === hi - lo + 1; }
  function step(vals) {
    if (vals.length < 3) return 0;
    const d = vals[1] - vals[0];
    return vals.every((x, i) => i === 0 || x - vals[i - 1] === d) && d > 1 ? d : 0;
  }
  /** Group consecutive values into "a to b" runs (runs of 3 or more). */
  function runs(vals, name) {
    const out = [];
    for (let i = 0; i < vals.length;) {
      let j = i;
      while (j + 1 < vals.length && vals[j + 1] === vals[j] + 1) j++;
      if (j - i >= 2) { out.push(name(vals[i]) + ' to ' + name(vals[j])); i = j + 1; }
      else { out.push(name(vals[i])); i++; }
    }
    return join(out);
  }

  function describeTime(c) {
    const M = c.minute, H = c.hour;
    const mFull = isFull(M, 0, 59), hFull = isFull(H, 0, 23);
    const mStep = M[0] === 0 && step(M) && 60 % step(M) === 0 && M.length === 60 / step(M) ? step(M) : 0;
    const hStep = H[0] === 0 && step(H) && 24 % step(H) === 0 && H.length === 24 / step(H) ? step(H) : 0;
    const mPhrase = mFull ? 'every minute' : mStep ? `every ${mStep} minutes` : M.length === 1 ? `at minute ${M[0]}` : `at minutes ${join(M.map(String))}`;
    if (hFull) {
      if (mFull || mStep) return mPhrase;
      if (M.length === 1) return M[0] === 0 ? 'every hour, on the hour' : `at ${M[0]} minutes past every hour`;
      return `${mPhrase} past every hour`;
    }
    if (!mFull && !mStep && M.length * H.length <= 6) return 'at ' + join(H.flatMap(h => M.map(m => `${pad(h)}:${pad(m)}`)));
    const range = H.length > 1 && H[H.length - 1] - H[0] === H.length - 1 ? [H[0], H[H.length - 1]] : null;
    if (M.length === 1 && !mFull) {
      const mm = pad(M[0]);
      if (range) return `every hour from ${pad(range[0])}:${mm} to ${pad(range[1])}:${mm}`;
      if (hStep) return M[0] === 0 ? `every ${hStep} hours, on the hour` : `every ${hStep} hours at ${M[0]} minutes past the hour`;
      return `at minute ${M[0]} past hours ${runs(H, pad)}`;
    }
    if (range) return `${mPhrase}, between ${pad(range[0])}:00 and ${pad(range[1])}:59`;
    if (hStep) return `${mPhrase}, every ${hStep} hours`;
    return `${mPhrase}, during hours ${runs(H, pad)}`;
  }

  function describeDays(c) {
    const domFull = isFull(c.dom, 1, 31), dowFull = isFull(c.dow, 0, 6);
    const domStep = step(c.dom);
    const monthFull = isFull(c.month, 1, 12);
    const domText = domStep && c.dom.length >= 4 ? `on every ${ord(domStep)} day of the month (the ${ord(c.dom[0])}, ${ord(c.dom[1])} … ${ord(c.dom[c.dom.length - 1])})`
      : `on the ${runs(c.dom, ord)} of ${monthFull || !c.dowStar ? 'the month' : runs(c.month, m => L.MONTHS[m - 1])}`;
    const dowText = 'on ' + runs(c.dow, d => WEEKDAY[d]);
    const domOn = !c.domStar || !domFull, dowOn = !c.dowStar || !dowFull;
    if (!c.domStar && !c.dowStar) return (domFull ? 'every day' : domText) + (dowFull ? '' : ` or ${dowText} (either one is enough)`);
    if (domOn && dowOn) return `${domText}, if that day is ${runs(c.dow, d => WEEKDAY[d])}`;
    if (domOn && !domFull) return domText;
    if (dowOn && !dowFull) return dowText;
    return 'every day';
  }

  function describe(c) {
    const days = describeDays(c);
    const named = !isFull(c.month, 1, 12) && !/of the month|day of the month/.test(days) && /^on the /.test(days);
    const months = isFull(c.month, 1, 12) || named ? '' : ', in ' + runs(c.month, m => L.MONTHS[m - 1]);
    const t = describeTime(c);
    return t.charAt(0).toUpperCase() + t.slice(1) + ', ' + days + months + '.';
  }

  // ---------- next runs ----------
  function dayMatches(c, dt) {
    if (!c.month.includes(dt.getUTCMonth() + 1)) return false;
    const dom = c.dom.includes(dt.getUTCDate()), dow = c.dow.includes(dt.getUTCDay());
    return c.domStar || c.dowStar ? dom && dow : dom || dow;
  }

  function parseStart(s) {
    const m = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?$/.exec(String(s || '').trim());
    if (!m) L.fail('Enter the start time as YYYY-MM-DD HH:MM.');
    const day = L.parseDate(m[1], 'Start date');
    const h = +m[2], mi = +m[3];
    if (h > 23 || mi > 59) L.fail('The start time is not a real time of day.');
    return new Date(day.getTime() + (h * 60 + mi) * 60000);
  }

  /** Next `count` run times strictly after `from` (wall-clock minutes, no time zone shifts). */
  function nextRuns(c, from, count) {
    const out = [];
    const day0 = new Date(Date.UTC(from.getUTCFullYear(), from.getUTCMonth(), from.getUTCDate()));
    for (let d = 0; d < 366 * 28 && out.length < count; d++) {
      const day = L.addDays(day0, d);
      if (!dayMatches(c, day)) continue;
      for (const h of c.hour) for (const m of c.minute) {
        const t = new Date(day.getTime() + (h * 60 + m) * 60000);
        if (t > from && out.length < count) out.push(t);
      }
    }
    return out;
  }

  function fmtRun(t) { return `${WEEKDAY[t.getUTCDay()].slice(0, 3)} ${L.formatDate(t)} ${pad(t.getUTCHours())}:${pad(t.getUTCMinutes())}`; }

  function nowLocal() {
    const d = new Date();
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  const spec = {
    inputs: [
      { id: 'expr', label: 'Cron expression (minute hour day month weekday)', type: 'text', value: '*/15 9-17 * * 1-5', wide: true },
      { id: 'from', label: 'Show runs after', type: 'datetime-local', value: nowLocal },
      { id: 'count', label: 'How many next runs', type: 'number', value: '10' }
    ],
    compute(v) {
      const c = parse(v.expr);
      const from = parseStart(v.from);
      const count = L.num(v.count, 'Number of runs', { integer: true, min: 1, max: 100 });
      const runsList = nextRuns(c, from, count);
      const items = [
        { label: 'Schedule', value: describe(c), highlight: true },
        { label: 'Next run', value: runsList.length ? fmtRun(runsList[0]) : 'Never: no date matches this schedule' }
      ];
      if (runsList.length > 1) {
        const gap = Math.round((runsList[1] - runsList[0]) / 60000);
        items.push({ label: 'Then', value: fmtRun(runsList[1]) + ` (${gap < 60 ? gap + ' min' : gap < 1440 ? L.fmtSmart(gap / 60, 2) + ' h' : L.fmtSmart(gap / 1440, 2) + ' days'} later)` });
      }
      items.push({ label: 'Fields', value: c.fields.map((f, i) => `${FIELDS[i].name}: ${f}`).join(' · ') });
      return {
        items,
        table: runsList.length ? { caption: `Next ${runsList.length} runs`, columns: ['#', 'Run time'], rows: runsList.map((t, i) => [i + 1, fmtRun(t)]) } : undefined,
        note: 'Times are plain clock times in whatever time zone the cron machine uses; daylight-saving jumps are not modelled. When both day of month and weekday are set, cron runs on either one (unless one of them starts with *).'
          + (runsList.length ? '' : ' This schedule never runs, for example because it asks for 30 or 31 February.')
      };
    }
  };
  return { meta, spec, parse, parseField, describe, nextRuns, parseStart, fmtRun };
});
