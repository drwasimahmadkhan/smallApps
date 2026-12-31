// Instant answers for the Health suite: "bmi 72 kg 5'8", "10000 steps", "cricket 1 hour", "2 paratha", "bp 135/88".
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), require('../../shared/suite-core.js'), require('../../shared/suite-math.js'), require('./tools.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteAnswer = factory(root.SmallLib, root.SuiteCore, root.SuiteMath, root.SuiteTools, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, Core, M, T, app) {
  'use strict';
  const NUM = '(\\d+(?:\\.\\d+)?)', HEIGHT = /(\d\s*(?:'|’|′|ft|feet|foot)\s*(?:\d{1,2}\s*(?:"|”|''|in|inch|inches)?)?|\d{2,3}(?:\.\d+)?\s*cm|[12]\.\d+\s*m\b)/i, WEIGHT = new RegExp(NUM + '\\s*(kgs?|kilos?|lbs?|pounds?)\\b', 'i');
  const run = (slug, more) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), more));
  const value = (r, label) => { const i = r.items.find(x => label.test(x.label)); return i ? i.value : ''; };
  const extra = (...parts) => parts.filter(Boolean).join(' · ');
  const say = (title, val, more, path, params) => ({ kind: 'health', title, value: val, extra: more, go: { path, params } });
  /** The person's own size, or a usual one, and how to say which was used. */
  function size(me) { const kg = me.weight || '70', cm = me.height || '170'; return { kg, cm, said: `for ${kg} kg` + (me.weight ? '' : ', a usual weight') }; }

  const ACTIVITY = [['brisk walk|walk(?:ing)? fast|fast walk', 'walk_brisk'], ['walk(?:ing|ed)?', 'walk'], ['jog(?:ging)?', 'jog'], ['run(?:ning)?|ran', 'run10'], ['cycl(?:e|ing)|bike|biking', 'cycle'], ['swim(?:ming)?', 'swim_easy'], ['cricket', 'cricket'], ['football|soccer', 'football'], ['badminton', 'badminton'],
    ['table tennis|ping pong', 'table_tennis'], ['tennis', 'tennis'], ['basketball', 'basketball'], ['volleyball', 'volleyball'], ['yoga', 'yoga'], ['gym|weights?|weight lifting', 'weights'], ['skipping|rope', 'skipping'], ['hik(?:e|ing)', 'hike'], ['stairs?', 'stairs'], ['garden(?:ing)?', 'garden'], ['aerobics?', 'aerobics_low']];
  /** Minutes in "1 hour", "45 min", "1 hour 30 min", "1:30:00"; null when there is no time. */
  function minutes(s) {
    const c = /\b(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\b/.exec(s);
    if (c) return (+(c[1] || 0)) * 60 + +c[2] + +c[3] / 60;
    const h = /(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h|ghant[ae])\b/i.exec(s), m = /(\d+(?:\.\d+)?)\s*(?:minutes?|mins?|m)\b/i.exec(s);
    return h || m ? (h ? +h[1] * 60 : 0) + (m ? +m[1] : 0) : null;
  }

  function bmi(s, me) {
    const w = WEIGHT.exec(s), h = HEIGHT.exec(w ? s.replace(w[0], ' ') : s), two = /^bmi\s+(\d+(?:\.\d+)?)(?:\s+(\d+(?:\.\d+)?))?$/i.exec(s);
    const weight = w ? T.readWeight(w[0]) : two ? two[1] : me.weight, height = h ? T.readHeight(h[0].trim()) : two && two[2] ? T.readHeight(two[2]) : me.height;
    if (!weight || !height) return null;
    const r = run('bmi-calculator', { units: 'metric', weight, height, inches: '0', asian: me.asian !== false });
    return say(`BMI of ${weight} kg at ${height} cm`, `${value(r, /^BMI$/)}: ${value(r, /^Category/)}`, extra(`Healthy at this height: ${value(r, /^Healthy/)}`, me.asian !== false ? 'limits for South Asians' : ''), 'body/body', { weight: String(weight), height: String(height) });
  }
  function steps(n, me) {
    const z = size(me), r = run('steps-to-distance-converter', { steps: String(n), height: z.cm, weight: z.kg });
    return say(`${L.fmt(n, 0)} steps`, value(r, /^Distance/), extra(value(r, /^Calories/).replace(/ \(.*/, ' burned'), value(r, /^Walking time/) + ' of walking', z.said), 'move/steps', { steps: String(n) });
  }
  function burn(key, min, me) {
    const z = size(me), rows = [{ activity: key, minutes: String(L.round(min, 1)), met: '' }], r = run('calories-burned-calculator', { weight: z.kg, unit: 'kg', rows, days: '1' });
    return say(`${app('calories-burned-calculator').ACTIVITIES[key][0]}, ${L.fmtSmart(min, 1)} minutes`, value(r, /^Calories burned/), extra(z.said, value(r, /^Extra/) + ' more than resting'), 'move/burn', { rows: JSON.stringify(rows) });
  }
  function pace(dist, unit, min) {
    const secs = Math.round(min * 60), time = `${Math.floor(secs / 3600)}:${String(Math.floor(secs / 60) % 60).padStart(2, '0')}:${String(secs % 60).padStart(2, '0')}`;
    const v = { find: 'pace', dist, unit, time }, r = run('pace-calculator', v);
    return say(`${dist} ${unit} in ${time.replace(/^0:/, '')}`, `${value(r, unit === 'km' ? /^Pace per km/ : /^Pace per mile/)} per ${unit === 'km' ? 'km' : 'mile'}`, value(r, /^Speed/), 'move/pace', v);
  }
  function pressure(sys, dia) {
    const cat = app('blood-pressure-log').category('acc', sys, dia), high = sys > 180 || dia > 120;
    return say(`Blood pressure ${sys}/${dia}`, cat, high ? 'Rest for 5 minutes and measure again. With chest pain, trouble breathing, weakness or changed sight, get emergency care now.' : 'One reading is not a diagnosis: keep a record and look at the average', 'readings/pressure');
  }
  function sugar(n, s) {
    const mmol = /mmol/i.test(s) || (n < 35 && !/mg/i.test(s)), k = app('blood-sugar-log').MGDL_PER_MMOL, mg = mmol ? n * k : n;
    if (mg < 20 || mg > 800) return null;
    const after = /after|meal|khan/i.test(s), other = mmol ? `${L.fmt(mg, 0)} mg/dL` : `${L.fmt(mg / k, 1)} mmol/L`;
    const range = Math.round(mg) < 70 ? 'Low (below 70 mg/dL): take 15 g of fast sugar and check again after 15 minutes' : after ? '2 hours after a meal: under 140 without diabetes, under 180 is the usual target with it' : 'Fasting: 70 to 99 without diabetes, 80 to 130 is the usual target with it';
    return say(`Blood sugar ${n} ${mmol ? 'mmol/L' : 'mg/dL'}`, other, range, 'readings/sugar');
  }
  function food(s) {
    const m = /^(?:(?:calories?|kcal)\s+(?:in|of)?\s*)?(\d+(?:\.\d+)?)?\s*([a-z][a-z ]*?)\s*(?:calories?|kcal)?$/i.exec(s);
    if (!m || !m[1] && !/calor|kcal/i.test(s)) return null;
    const list = app('calorie-counter').FOODS, name = m[2].toLowerCase(), key = [name, name.replace(/s$/, ''), name.replace(/es$/, '')].find(k => L.hasOwn(list, k)), n = Number(m[1] || 1);
    if (!key || !(n > 0) || n > 50) return null;
    return say(`${L.fmtSmart(n)} × ${key}`, `${L.fmt(n * list[key][0], 0)} kcal`, `${list[key][0]} kcal each: ${list[key][1]}`, 'food/log');
  }
  const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
  /** "2026-11-01", "1 Nov 2026" or "1 Nov" (the last one that has passed) as an ISO date; null otherwise. */
  function date(s) {
    const iso = /\b(\d{4}-\d\d-\d\d)\b/.exec(s), m = /\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3})[a-z]*\.?(?:,?\s+(\d{4}))?/i.exec(s);
    if (iso) return iso[1];
    if (!m || MONTHS.indexOf(m[2].toLowerCase()) < 0) return null;
    const make = y => `${y}-${String(MONTHS.indexOf(m[2].toLowerCase()) + 1).padStart(2, '0')}-${m[1].padStart(2, '0')}`, today = L.todayISO(), year = Number(today.slice(0, 4));
    return m[3] ? make(m[3]) : make(year) <= today ? make(year) : make(year - 1);
  }
  function due(d) {
    const r = run('pregnancy-due-date-calculator', { method: 'lmp', date: d, cycle: '28', today: L.todayISO() });
    return say(`Last period began on ${L.longDate(L.parseDate(d, 'the date'))}`, `Due ${value(r, /^Estimated due/)}`, extra(`Now: ${value(r, /^Now/)}`, 'an estimate'), 'cycle/pregnancy', { method: 'lmp', date: d });
  }

  /** { kind, title, value, extra, go } or null, as shown under the search box. `me` holds what the person entered once. */
  function answer(text, me) {
    const s = String(text).trim().replace(/[?]+$/, ''), mine = me || {};
    if (!s || s.length > 200 || !/\d/.test(s) && !/^bmi$|calor|kcal/i.test(s)) return null;
    try {
      let m;
      if (/\bbmi\b/i.test(s) || WEIGHT.test(s) && HEIGHT.test(s.replace(WEIGHT, ' '))) return bmi(s, mine);
      if ((m = /\b(\d{2,3})\s*\/\s*(\d{2,3})\b/.exec(s)) && +m[1] > +m[2] && +m[1] >= 70 && +m[1] <= 300 && +m[2] >= 40 && +m[2] <= 200 && /^(?:my\s+)?(?:bp|blood pressure|pressure)?\s*(?:is|of)?\s*\d+\s*\/\s*\d+\s*(?:mmhg)?$/i.test(s)) return pressure(+m[1], +m[2]);
      if (/\b(sugar|glucose)\b/i.test(s) && (m = /(\d+(?:\.\d+)?)/.exec(s)) && !/\b(tea|table)?spoons?\b/i.test(s) && !/^\d+\s+sugar$/i.test(s)) return sugar(+m[1], s);
      if ((m = /^([\d,.]+\s*k?)\s*(?:steps?|qadam)\b/i.exec(s))) { const n = Number(String(Core.readAmount(m[1].trim())).replace(/,/g, '')); return Number.isInteger(n) && n > 0 ? steps(n, mine) : null; }
      if (/\b(due date|lmp|last period|pregnan\w*)\b/i.test(s)) { const d = date(s); return d ? due(d) : null; }
      if ((m = /\b(?:heart rate|pulse|hr)\b.*?(\d{1,3})\b/i.exec(s))) { const r = run('heart-rate-zone-calculator', { age: m[1] }); return say(`Heart rate at age ${m[1]}`, `${value(r, /^Maximum/)} at most`, `Easy endurance: ${value(r, /^Easy/)}`, 'move/pulse', { age: m[1] }); }
      if (/\b(water|pani)\b/i.test(s) && (m = WEIGHT.exec(s))) { const kg = T.readWeight(m[0]), r = run('water-intake-calculator', { kg, ex: '0', hot: false }); return say(`Water for ${kg} kg`, `${value(r, /^Daily/)} a day`, value(r, /^Glasses/), 'water/day', { kg, ex: '0' }); }
      const min = minutes(s), far = /(\d+(?:\.\d+)?)\s*(km|kms|k|kilometres?|kilometers?|miles?|mi)\b/i.exec(s);
      if (far && min) return pace(far[1], /^k/i.test(far[2]) ? 'km' : 'mi', min);
      if (min) { const hit = ACTIVITY.find(a => new RegExp(`\\b(?:${a[0]})\\b`, 'i').test(s)); if (hit) return burn(hit[1], min, mine); }
      if ((m = new RegExp(`^${NUM}\\s*(kg|lb)?s?\\s*[x×*]\\s*(\\d{1,2})\\s*(reps?)?$`, 'i').exec(s)) && (m[2] || m[4])) { const v = { w: m[1], r: m[3], unit: (m[2] || 'kg').toLowerCase() }, r = run('one-rep-max-calculator', v); return say(`${m[1]} ${v.unit} lifted ${m[3]} times`, `${value(r, /^Estimated/)} once`, 'The most for a single lift, estimated', 'workout/max', v); }
      const ate = food(s);
      if (ate) return ate;
      if (WEIGHT.test(s) && new RegExp('^' + WEIGHT.source + '$', 'i').test(s)) { const lb = /l|p/i.test(WEIGHT.exec(s)[2].charAt(0)), kg = Number(T.readWeight(s)); return { kind: 'health', title: s, value: lb ? `${kg} kg` : `${L.fmt(kg / 0.45359237, 1)} lb`, extra: '', go: null }; }
      if (new RegExp('^(?:' + HEIGHT.source + ')$', 'i').test(s)) return { kind: 'health', title: s, value: T.sayHeight(/m$/i.test(s) ? T.readHeight(s) : s), extra: '', go: null };
      if (M.looksLikeMath(s)) return { kind: 'math', title: s, value: M.show(M.evaluate(s)), extra: '', go: null };
    } catch (e) { if (e.name !== 'InputError') throw e; }
    return null;
  }
  return { answer, minutes, date };
});
