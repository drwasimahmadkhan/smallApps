(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'crontab-generator', name: 'Crontab Generator', tagline: 'Pick schedule options and get a cron line',
    features: ['Every N minutes or hours, daily, weekdays, chosen days, monthly or yearly', 'A ready crontab line with your command; % signs escaped for you',
      'The schedule in plain words and the next run times to check it', 'Warns about uneven steps (*/7), short months and 29 February'] };

  const DAY_NAMES = { sun: 0, sunday: 0, mon: 1, monday: 1, tue: 2, tues: 2, tuesday: 2, wed: 3, wednesday: 3, thu: 4, thur: 4, thurs: 4, thursday: 4, fri: 5, friday: 5, sat: 6, saturday: 6 };
  const MONTH_LEN = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];

  function parseTime(s) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(s || '').trim());
    if (!m) L.fail('Enter the time as HH:MM in 24-hour form, like 02:30 or 18:00.');
    const h = +m[1], mi = +m[2];
    if (h > 23 || mi > 59) L.fail('The time must be between 00:00 and 23:59.');
    return { h, m: mi };
  }
  function whole(s, label, min, max) {
    const t = String(s === undefined ? '' : s).trim();
    if (!/^\d+$/.test(t)) L.fail(`Enter a whole number for ${label}.`);
    return L.num(t, label, { integer: true, min, max });
  }
  function parseDays(s) {
    const out = new Set();
    for (const tok of String(s || '').toLowerCase().split(/[\s,]+/).filter(Boolean)) {
      if (/^[0-7]$/.test(tok)) out.add(+tok % 7);
      else if (tok in DAY_NAMES) out.add(DAY_NAMES[tok]);
      else L.fail(`"${tok}" is not a day. Use names like mon, wed, fri (or 0-6, Sunday = 0).`);
    }
    if (!out.size) L.fail('Pick at least one day, like mon, wed, fri.');
    return [...out].sort((a, b) => a - b);
  }
  /** 1,2,3,5 -> "1-3,5": runs of three or more become ranges. */
  function list(nums) {
    const parts = [];
    for (let i = 0; i < nums.length;) {
      let j = i;
      while (j + 1 < nums.length && nums[j + 1] === nums[j] + 1) j++;
      if (j - i >= 2) parts.push(nums[i] + '-' + nums[j]); else for (let k = i; k <= j; k++) parts.push(String(nums[k]));
      i = j + 1;
    }
    return parts.join(',');
  }
  const two = n => String(n).padStart(2, '0');
  const clock = (h, m) => `${two(h)}:${two(m)} (${(h % 12) || 12}:${two(m)} ${h < 12 ? 'AM' : 'PM'})`;
  const and = a => a.length > 1 ? a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1] : a[0];
  const range = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => a + i);

  /** Build the five cron fields, the matching sets for next-run times, words and warnings. */
  function build(v) {
    const warn = [];
    const f = v.freq;
    let min, hour, dom = '*', mon = '*', dow = '*', words;
    let sets;
    if (f === 'minutes') {
      const n = whole(v.every, 'Every N minutes', 1, 59);
      min = n === 1 ? '*' : '*/' + n; hour = '*';
      sets = { min: range(0, 59).filter(x => x % n === 0), hour: range(0, 23) };
      words = n === 1 ? 'Every minute' : `Every ${n} minutes`;
      if (60 % n) warn.push(`*/${n} restarts at the top of every hour, so the gap from :${two(sets.min[sets.min.length - 1])} to :00 is ${60 - sets.min[sets.min.length - 1]} minutes, not ${n}. Steps that divide 60 (5, 10, 15, 20, 30) are even.`);
    } else if (f === 'hours') {
      const n = whole(v.every, 'Every N hours', 1, 23);
      const t = parseTime(v.time);
      min = String(t.m); hour = n === 1 ? '*' : '*/' + n;
      sets = { min: [t.m], hour: range(0, 23).filter(x => x % n === 0) };
      words = (n === 1 ? 'Every hour' : `Every ${n} hours`) + ` at minute ${t.m}` + (n > 1 ? ` (starting at midnight: ${sets.hour.slice(0, 4).map(h => two(h) + ':' + two(t.m)).join(', ')}…)` : '');
      if (24 % n) warn.push(`*/${n} restarts at midnight, so the last gap of the day is ${24 - sets.hour[sets.hour.length - 1]} hours, not ${n}. Steps that divide 24 (2, 3, 4, 6, 8, 12) are even.`);
    } else {
      const t = parseTime(v.time);
      min = String(t.m); hour = String(t.h);
      sets = { min: [t.m], hour: [t.h] };
      const at = ' at ' + clock(t.h, t.m);
      if (f === 'daily') words = 'Every day' + at;
      else if (f === 'weekdays') { dow = '1-5'; sets.dow = [1, 2, 3, 4, 5]; words = 'Monday to Friday' + at; }
      else if (f === 'weekly') { const d = parseDays(v.days); dow = list(d); sets.dow = d; words = 'Every ' + and(d.map(x => L.WEEKDAYS[x])) + at; }
      else if (f === 'monthly') {
        const d = whole(v.dom, 'Day of the month', 1, 31);
        dom = String(d); sets.dom = [d];
        words = `On day ${d} of every month` + at;
        if (d > 28) warn.push(`Months with fewer than ${d} days are skipped (${d === 29 ? 'February in common years' : d === 30 ? 'February' : 'February, April, June, September and November'}). Standard cron has no "last day of month"; use day 28 or a date check in your script instead.`);
      } else if (f === 'yearly') {
        const mo = whole(v.month, 'Month', 1, 12);
        const d = whole(v.dom, 'Day of the month', 1, 31);
        if (d > MONTH_LEN[mo - 1]) L.fail(`${L.MONTHS[mo - 1]} has only ${MONTH_LEN[mo - 1]} days.`);
        dom = String(d); mon = String(mo); sets.dom = [d]; sets.mon = [mo];
        words = `Every year on ${d} ${L.MONTHS[mo - 1]}` + at;
        if (mo === 2 && d === 29) warn.push('29 February exists only in leap years, so this runs once every four years.');
      } else L.fail('Choose how often the job should run.');
    }
    return { fields: [min, hour, dom, mon, dow], expr: [min, hour, dom, mon, dow].join(' '), sets, words, warn };
  }

  /** Next `count` run times strictly after `start` (a UTC Date holding wall-clock time). Day-of-month and weekday combine like Vixie cron. */
  function nextRuns(sets, start, count) {
    const out = [];
    const ms = new Set(sets.mon || range(1, 12));
    const domSet = sets.dom ? new Set(sets.dom) : null, dowSet = sets.dow ? new Set(sets.dow) : null;
    const startDay = Date.UTC(start.getUTCFullYear(), start.getUTCMonth(), start.getUTCDate());
    for (let d = 0; d < 366 * 9 && out.length < count; d++) {
      const day = new Date(startDay + d * L.DAY_MS);
      if (!ms.has(day.getUTCMonth() + 1)) continue;
      const domOk = !domSet || domSet.has(day.getUTCDate()), dowOk = !dowSet || dowSet.has(day.getUTCDay());
      if (domSet && dowSet ? !(domOk || dowOk) : !(domOk && dowOk)) continue;
      for (const h of sets.hour) for (const m of sets.min) {
        const t = new Date(day.getTime() + (h * 60 + m) * 60000);
        if (t > start && out.length < count) out.push(t);
      }
    }
    return out;
  }

  function parseStart(s) {
    const m = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}):(\d{2})$/.exec(String(s || '').trim());
    if (!m) L.fail('Enter the start as a date and time, like 2026-12-16T10:00.');
    const day = L.parseDate(m[1], 'Start date');
    if (+m[2] > 23 || +m[3] > 59) L.fail('The start time must be between 00:00 and 23:59.');
    return new Date(day.getTime() + (+m[2] * 60 + +m[3]) * 60000);
  }

  /** In a crontab, an unescaped % ends the command and starts its input, so escape it. */
  function escapeCommand(cmd) { return String(cmd).replace(/\\?%/g, '\\%'); }

  function fmtRun(t) { return `${L.WEEKDAYS[t.getUTCDay()].slice(0, 3)} ${L.formatDate(t)} ${two(t.getUTCHours())}:${two(t.getUTCMinutes())}`; }
  function nowLocal() { const d = new Date(); return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}T${two(d.getHours())}:${two(d.getMinutes())}`; }

  const spec = {
    inputs: [
      { id: 'freq', label: 'Run', type: 'select', value: 'weekdays', options: [
        { value: 'minutes', label: 'Every N minutes' }, { value: 'hours', label: 'Every N hours' }, { value: 'daily', label: 'Every day' },
        { value: 'weekdays', label: 'Monday to Friday' }, { value: 'weekly', label: 'On chosen days of the week' },
        { value: 'monthly', label: 'Once a month' }, { value: 'yearly', label: 'Once a year' }] },
      { id: 'every', label: 'N (for every N minutes or hours)', type: 'number', value: '15' },
      { id: 'time', label: 'At time (24-hour; for hourly only the minutes count)', type: 'time', value: '09:00' },
      { id: 'days', label: 'Days (for chosen days)', type: 'text', value: 'mon, wed, fri' },
      { id: 'dom', label: 'Day of the month (monthly and yearly)', type: 'number', value: '1' },
      { id: 'month', label: 'Month (yearly)', type: 'select', value: '1', options: L.MONTHS.map((m, i) => ({ value: String(i + 1), label: m })) },
      { id: 'command', label: 'Command to run', type: 'text', value: '/home/ali/backup.sh >> /home/ali/backup.log 2>&1', wide: true },
      { id: 'start', label: 'Show next runs after', type: 'datetime-local', value: nowLocal }
    ],
    compute(v) {
      const b = build(v);
      const cmd = String(v.command || '').trim();
      if (/[\r\n]/.test(cmd)) L.fail('The command must be on one line.');
      const line = b.expr + ' ' + (cmd ? escapeCommand(cmd) : '/path/to/command');
      const runs = nextRuns(b.sets, parseStart(v.start), 5);
      if (cmd.includes('%')) b.warn.push('Your command has % signs; they are written as \\% because crontab treats a bare % as a new line.');
      if (!cmd) b.warn.push('Add the command to run; /path/to/command is a placeholder.');
      return {
        items: [{ label: 'Cron expression', value: b.expr }, { label: 'Runs', value: b.words }, { label: 'Next run', value: runs.length ? fmtRun(runs[0]) : 'none in the next 9 years' },
          { label: 'Fields', value: `minute ${b.fields[0]} · hour ${b.fields[1]} · day ${b.fields[2]} · month ${b.fields[3]} · weekday ${b.fields[4]}` }],
        text: line, filename: 'crontab.txt',
        table: { caption: 'Next 5 runs', columns: ['#', 'Date and time'], rows: runs.map((t, i) => [i + 1, fmtRun(t)]) },
        note: (b.warn.length ? b.warn.join(' ') + ' ' : '') + 'Add the line with crontab -e. Cron uses the server\'s own time zone (check with date), which may not be Pakistan time on a cloud server.'
      };
    }
  };
  return { meta, spec, build, nextRuns, parseStart, escapeCommand, list };
});
