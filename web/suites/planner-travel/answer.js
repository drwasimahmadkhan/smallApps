// Instant answers for Planner & Travel: "time in dubai", "90 days from today", "week number", "wake up at 6:30",
// "days until 2027-06-10", "thank you in arabic", "fuel 600 km 12 km/l", "packing for beach 5 days".
// Each answer comes from the tested compute of the single app that does it.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/suite-core.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteAnswer = factory(root.SuiteCore, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (Core, app) {
  'use strict';
  /** The app's result for its own defaults with `v` over them. */
  const run = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
  const item = (r, re) => { const i = r.items.find(x => re.test(x.label)); return i ? String(i.value) : ''; };
  const say = (title, value, extra, path, params) => ({ kind: 'text', title, value, extra: extra || '', go: path ? { path, params } : null });
  const fail = message => { const e = new Error(message); e.name = 'InputError'; throw e; };
  const ISO = '\\d{4}-\\d\\d-\\d\\d';

  /** "6:30", "6.30 am", "11pm", "23:00" -> "06:30" / "23:00", or null. */
  function clock24(s) {
    const m = /^(\d{1,2})(?:[:.](\d\d))?\s*(am|pm|a\.m\.|p\.m\.)?$/i.exec(String(s).trim());
    if (!m) return null;
    let h = Number(m[1]); const min = Number(m[2] || 0), half = (m[3] || '').toLowerCase()[0];
    if (min > 59 || (half ? h < 1 || h > 12 : h > 23) || (!half && !m[2] && h > 12)) return null;
    if (half === 'p' && h < 12) h += 12; if (half === 'a' && h === 12) h = 0;
    return String(h).padStart(2, '0') + ':' + String(min).padStart(2, '0');
  }
  /** The world clock's zone whose name or cities hold these words: "dubai", "new york", "saudi". */
  function zoneFor(words) {
    const w = String(words).toLowerCase().replace(/[^a-z ]+/g, ' ').replace(/\s+/g, ' ').trim();
    if (w.length < 3) return null;
    const re = new RegExp('(^|[^a-z])' + w.replace(/ /g, '[^a-z]+') + '($|[^a-z])');
    const zones = app('world-clock').spec.inputs.find(i => i.id === 'home').options;
    return zones.find(o => re.test(o.label.toLowerCase()) || re.test(o.value.toLowerCase().replace(/_/g, ' '))) || null;
  }
  const UNITS = { day: 'days', days: 'days', week: 'weeks', weeks: 'weeks', month: 'months', months: 'months', year: 'years', years: 'years' };
  const LANGS = { arabic: 'ar', turkish: 'tr', malay: 'ms', mandarin: 'zh', chinese: 'zh', thai: 'th', french: 'fr' };
  const TRIPS = { city: 'city', business: 'business', beach: 'beach', mountain: 'mountains', mountains: 'mountains', wedding: 'wedding', umrah: 'umrah' };

  // Each rule: a pattern over the whole text (case ignored) and what to answer. The first that matches answers.
  const RULES = [
    // time in dubai, what time is it in london, new york time
    [/^(?:(?:what(?:'s|\s+is)?\s+)?(?:the\s+)?time\s+(?:is\s+it\s+|now\s+)?in\s+(.+)|(.+?)\s+time(?:\s+now)?)$/i, m => {
      const z = zoneFor(m[1] || m[2]);
      if (!z) return null;
      const r = run('world-clock', { clocks: [{ zone: z.value, name: '' }] });
      if (z.value === 'Asia/Karachi') return say(z.label, item(r, /^Home/).split(',')[0], item(r, /^Home/).split(', ').slice(1).join(', '), 'time/clock');
      const v = String(r.items[1].value);
      return say(z.label, v.split(',')[0], v.split(', ').slice(1).join(', ') + ' Pakistan', 'time/clock');
    }],
    // 90 days from today, 6 weeks after 2027-01-10, 45 working days from today, 3 months before 2027-06-01, in 100 days, add 2 weeks
    [new RegExp(`^(?:(?:add|in)\\s+)?(\\d{1,6})\\s+(business\\s+days?|working\\s+days?|days?|weeks?|months?|years?)(?:\\s+(from|after|before|ago)(?:\\s+(today|now|${ISO}))?)?$`, 'i'), m => {
      const back = /^(before|ago)$/i.test(m[3] || ''), unit = /^(business|working)/i.test(m[2]) ? 'business' : UNITS[m[2].toLowerCase()];
      const date = m[4] && /\d/.test(m[4]) ? m[4] : '', n = (back ? '-' : '') + m[1];
      if (!m[3] && !/^(add|in)\b/i.test(m[0])) return null; // "90 days" alone may be anything
      const r = run('add-days-to-date', { date, n, unit });
      return say(`${m[1]} ${m[2].toLowerCase()} ${back ? 'before' : 'after'} ${date || 'today'}`, item(r, /^Result/), item(r, /^Calendar days/) ? item(r, /^Calendar days/).replace(/^[-−]/, '') + ' calendar days' : '', 'day/dates', { date, n, unit });
    }],
    // week number, what week is it, week of 2027-03-05, week 12 2027
    [new RegExp(`^(?:what\\s+)?(?:iso\\s+)?week(?:\\s+number)?(?:\\s+(?:is\\s+it|today|now))?(?:\\s+(?:of|for|is)?\\s*(${ISO}))?$|^week\\s+(\\d{1,2})\\s+(?:of\\s+)?(\\d{4})$`, 'i'), m => {
      if (m[2]) { const r = run('week-number-finder', { year: m[3], week: m[2] }); return say(`Week ${m[2]} of ${m[3]}`, item(r, /^Runs/) || r.items[0].value, '', 'day/dates', { year: m[3], week: m[2] }); }
      const r = run('week-number-finder', { date: m[1] || '' });
      return say(m[1] ? `Week of ${m[1]}` : 'This week', r.items[0].value, item(r, /^Runs/), 'day/dates', m[1] ? { date: m[1] } : null);
    }],
    // wake up at 6:30, alarm 6am, bed at 11pm, sleep at 23:00
    [/^(wake(?:\s+up)?|get\s+up|alarm|sleep|go\s+to\s+(?:bed|sleep)|bed(?:\s*time)?)\s+(?:at\s+)?(.+)$/i, m => {
      const time = clock24(m[2]), mode = /^(wake|get|alarm)/i.test(m[1]) ? 'wake' : 'bed';
      if (!time) return /^[\d:.\s]+(?:[ap]\.?m\.?)?$/i.test(m[2]) ? fail('Type the time like 6:30, 6:30 am or 23:00.') : null;
      const r = run('sleep-calculator', { mode, time }), first = /^(.*?)\s+for\s+(.*)$/.exec(r.items[0].value) || [r.items[0].value, r.items[0].value, ''];
      return say(`${mode === 'wake' ? 'To wake at ' + time : 'In bed at ' + time}: ${r.items[0].label.toLowerCase()}`, first[1], first[2], 'day/sleep', { mode, time });
    }],
    // days until 2027-06-10, countdown 2027-03-01 09:00
    [new RegExp(`^(?:(?:days?|time|how\\s+long)\\s+(?:left\\s+)?(?:until|till|to)|countdown(?:\\s+to)?)\\s+(${ISO})(?:\\s+(\\d{1,2}:\\d\\d))?$`, 'i'), m => {
      const target = m[1] + 'T' + (m[2] ? m[2].padStart(5, '0') : '00:00'), r = run('countdown-timer', { event: m[1], target, live: false });
      return say(`Until ${m[1]}${m[2] ? ' ' + m[2] : ''}`, r.items[0].value, item(r, /^When/), 'timers/countdown', { event: m[1], target });
    }],
    // thank you in arabic, how do you say water in turkish
    [/^(?:how\s+(?:do\s+(?:you|i)|to)\s+say\s+)?(.+?)\s+in\s+(arabic|turkish|malay|mandarin|chinese|thai|french)$/i, m => {
      const lang = LANGS[m[2].toLowerCase()], search = m[1].trim(), r = run('travel-phrasebook', { lang, search });
      const row = r.table.rows[0];
      return say(`${row[0]} in ${m[2][0].toUpperCase() + m[2].slice(1).toLowerCase()}`, row[1], row[2], 'pack/phrases', { lang, search });
    }],
    // fuel 600 km 12 km/l, petrol for 450 km at 14 kmpl 270
    [/^(?:fuel|petrol|diesel)\s+(?:for\s+)?(\d+(?:\.\d+)?)\s*km\s+(?:at\s+)?(\d+(?:\.\d+)?)\s*(?:km\s*\/\s*l(?:itre)?|kmpl|km\s+(?:per|a)\s+lit(?:re|er))(?:\s+(?:at\s+)?(?:rs\.?\s*)?(\d+(?:\.\d+)?)(?:\s*(?:\/|per|a)\s*(?:l|litre|liter))?)?$/i, m => {
      const v = { distance: m[1], mileage: m[2], price: m[3] || Core.defaults(app('road-trip-fuel-splitter').spec.inputs).price };
      const r = run('road-trip-fuel-splitter', Object.assign({ riders: [], extras: '0' }, v));
      return say(`${m[1]} km at ${m[2]} km a litre`, item(r, /^Fuel cost/).replace(/\s*\(.*$/, ''), `${item(r, /^Fuel needed/)} at Rs ${v.price} a litre`, 'money/fuel', m[3] ? v : { distance: m[1], mileage: m[2] });
    }],
    // packing for beach 5 days, packing list umrah
    [/^pack(?:ing)?(?:\s+list)?\s+(?:for\s+)?(?:an?\s+)?(city|business|beach|mountains?|wedding|umrah)(?:\s+trip)?(?:\s+(?:for\s+)?(\d{1,2})\s+days?)?$/i, (m, me) => {
      const type = TRIPS[m[1].toLowerCase()], days = m[2] || (me && me.tripDays) || '3', r = run('packing-list-generator', { type, days, people: (me && me.travellers) || '1' });
      return say(item(r, /^Trip/), item(r, /^Items on the list/) + ' items', item(r, /^Total pieces/) + ' pieces', 'pack/packing', Object.assign({ type }, m[2] ? { tripDays: m[2] } : {}));
    }]
  ];

  /** { kind, title, value, extra, go } or null, as shown under the search box. go: the page that shows it in full; without it, a tap copies it. */
  function answer(typed, me) {
    const s = String(typed).trim().replace(/[?]+$/, '');
    if (!s || s.length > 120) return null;
    for (const [re, make] of RULES) {
      const m = re.exec(s);
      if (!m) continue;
      try { const a = make(m, me); if (a) return a; } catch (e) { if (e.name !== 'InputError') throw e; return { kind: 'problem', title: e.message }; }
    }
    return null;
  }
  return { answer, clock24, zoneFor };
});
