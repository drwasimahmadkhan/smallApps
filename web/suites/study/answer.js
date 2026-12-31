// Instant answers for the Study Desk: "935/1100", "3.2 cgpa to percentage", "is 97 prime", "x^2 - 3x + 2 = 0", "sin 30".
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
  const NUM = '(\\d[\\d,]*(?:\\.\\d+)?|\\.\\d+)', plain = s => s.replace(/,/g, '');
  const PCT = '(?:%|percent(?:age)?)', TO = '\\s+(?:to|in|into|as)\\s+';
  const scaleOf = (typed, me) => typed || (me && ['4', '5', '10'].includes(String(me.scale)) ? String(me.scale) : '4');

  /** "x^2 - 3x + 2 = 0", "2x² + 3x - 5", "-x^2 + 4" -> ['1', '-3', '2']; null for anything else. */
  function quadratic(s) {
    const t = s.replace(/\s+/g, '').replace(/[−–]/g, '-').replace(/²/g, '^2').replace(/\*\*2/g, '^2').replace(/=0$/, '').toLowerCase();
    const m = /^([+-]?\d*\.?\d*)x\^2(?:([+-]\d*\.?\d*)x)?([+-]\d+(?:\.\d+)?)?$/.exec(t);
    if (!m) return null;
    const coef = c => (c === '' || c === '+' ? '1' : c === '-' ? '-1' : c.replace(/^\+/, ''));
    return [coef(m[1]), m[2] === undefined ? '0' : coef(m[2]), m[3] === undefined ? '0' : m[3].replace(/^\+/, '')];
  }
  /** 1, -3, 2 -> "x² − 3x + 2 = 0". */
  function written(a, b, c) {
    const term = (n, x, first) => { const v = Number(n); if (!v) return ''; const k = Math.abs(v) === 1 && x ? '' : String(Math.abs(v)); return (first ? (v < 0 ? '−' : '') : v < 0 ? ' − ' : ' + ') + k + x; };
    return (term(a, 'x²', true) + term(b, 'x') + term(c, '')).replace(/^ \+ /, '') + ' = 0';
  }
  const MONTHS = () => app('hijri-date-converter').MONTHS;
  /** "Ramadan", "ramzan", "rabi ul awwal", "dhul hijjah" -> 9, 3, 12; 0 for a name that is not a Hijri month. */
  const ALIAS = { ramzan: 'ramadan', shawal: 'shawwal', zilhajj: 'dhuhijjah', zilhaj: 'dhuhijjah', zulhijjah: 'dhuhijjah', zilqad: 'dhuqadah', zulqadah: 'dhuqadah', rajjab: 'rajab', moharram: 'muharram' };
  const key = name => { const k = String(name).toLowerCase().replace(/['’]/g, '').split(/[^a-z]+/).filter(w => w && !['al', 'ul', 'el', 'us', 'as'].includes(w)).join('').replace(/^dhul/, 'dhu'); return ALIAS[k] || k; };
  const monthOf = name => MONTHS().map(key).indexOf(key(name)) + 1;

  // Each rule: a pattern over the whole text (case ignored) and what to answer. The first that matches answers.
  const RULES = [
    // attendance 26/40, attended 26 of 40 classes
    [new RegExp(`^(?:attendance|attended)\\s+${NUM}\\s*(?:/|out of|of)\\s*${NUM}(?:\\s+classes)?$|^${NUM}\\s*(?:/|out of|of)\\s*${NUM}\\s+(?:classes|attendance|lectures)$`, 'i'), m => {
      const attended = plain(m[1] || m[3]), held = plain(m[2] || m[4]), r = run('attendance-percentage-calculator', { held, attended, left: '' });
      return say(`Attendance ${attended} of ${held}`, item(r, /^Current attendance/), item(r, /^Status/) + ' · ' + item(r, /^Attend in a row|^You can miss/), 'marks/attendance', { held, attended });
    }],
    // 935/1100, 935 out of 1100, 935 of 1100 marks
    [new RegExp(`^(?:marks\\s+)?${NUM}\\s*(?:/|out of|of)\\s*${NUM}(?:\\s+marks)?(?:\\s+(?:in\\s+)?(?:%|percent(?:age)?))?$`, 'i'), m => {
      const obtained = plain(m[1]), total = plain(m[2]), r = run('marks-percentage-calculator', { obtained, total, target: '' });
      return say(`${obtained} out of ${total}`, item(r, /^Percentage/), 'Grade ' + item(r, /^Grade/), 'marks/marks', { obtained, total });
    }],
    // 3.2 cgpa to percentage, cgpa 3.2/4 in %, gpa 3.5
    [new RegExp(`^(?:c?gpa\\s+${NUM}(?:\\s*/\\s*(4|5|10))?|${NUM}(?:\\s*/\\s*(4|5|10))?\\s*c?gpa)(?:${TO}${PCT})?$`, 'i'), (m, me) => {
      const value = m[1] || m[3], scale = scaleOf(m[2] || m[4], me), r = run('percentage-to-cgpa-converter', { direction: 'c2p', value, scale });
      return say(`CGPA ${value} / ${scale}`, item(r, /^Percentage/), item(r, /^Formula/), 'gpa/convert', { direction: 'c2p', value, scale });
    }],
    // 85% to cgpa, 85 percent in cgpa out of 5
    [new RegExp(`^${NUM}\\s*${PCT}${TO}c?gpa(?:\\s*(?:/|out of)\\s*(4|5|10))?$`, 'i'), (m, me) => {
      const value = plain(m[1]), scale = scaleOf(m[2], me), r = run('percentage-to-cgpa-converter', { direction: 'p2c', value, scale });
      return say(`${value}% as CGPA`, item(r, /^CGPA/), item(r, /^Formula/), 'gpa/convert', { direction: 'p2c', value, scale });
    }],
    // table of 7, 7 table, 7 times table, table 2-5
    [/^(?:(?:multiplication\s+|times\s+)?table\s+(?:of\s+)?([\d\s,-]*\d)|([\d\s,-]*\d)\s+(?:times\s+|multiplication\s+)?table)$/i, m => {
      const numbers = (m[1] || m[2]).trim(), r = run('multiplication-table-generator', { numbers });
      const lines = r.text.split('\n').filter(x => /=/.test(x)).map(x => x.trim());
      return say(`Table of ${numbers}`, lines.length > 4 ? `${lines[0]} … ${lines[lines.length - 1]}` : lines.join(', '), item(r, /^Rows/), 'tables/table', { numbers });
    }],
    // is 97 prime, 97 prime, prime 97, factors of 360, factorise 360
    [/^(?:is\s+(\d[\d,]*)\s+(?:a\s+)?prime(?:\s+number)?|(\d[\d,]*)\s+(?:is\s+)?prime|prime\s+(?:number\s+)?(\d[\d,]*)|(?:prime\s+)?factors?\s+(?:of\s+)?(\d[\d,]*)|factori[sz]e\s+(\d[\d,]*))$/i, m => {
      const n = plain(m[1] || m[2] || m[3] || m[4] || m[5]), r = run('prime-number-checker', { n });
      const factors = item(r, /^Prime factors/);
      return say(n, `${n} ${r.items[0].value}`, factors ? `Prime factors: ${factors}` : `Next prime: ${item(r, /^Next prime/)}`, 'solve/primes', { n });
    }],
    // x^2 - 3x + 2 = 0, quadratic 1 -3 2
    [/^(?:quadratic\s+(-?[\d.]+)[\s,]+(-?[\d.]+)[\s,]+(-?[\d.]+)|(.*x\s*(?:\^\s*2|²|\*\*\s*2).*))$/i, m => {
      const abc = m[4] ? quadratic(m[4]) : [m[1], m[2], m[3]];
      if (!abc) return null;
      const [a, b, c] = abc, r = run('quadratic-equation-solver', { a, b, c });
      return say(m[4] ? m[4].trim() : written(a, b, c), item(r, /^Roots?|^Root/), item(r, /^Vertex/) ? 'Vertex ' + item(r, /^Vertex/) : '', 'solve/quadratic', { a, b, c });
    }],
    // molar mass H2SO4, H2SO4 molar mass, molecular weight of NaCl
    [/^(?:(?:molar|molecular|formula)\s+(?:mass|weight)\s+(?:of\s+)?(\S+)|(\S+)\s+(?:molar|molecular)\s+(?:mass|weight))$/i, m => {
      const formula = m[1] || m[2], r = run('molar-mass-calculator', { formula, amount: '' });
      return say(`Molar mass of ${formula}`, item(r, /^Molar mass/), item(r, /^Elements/), 'chemistry/molar', { formula });
    }],
    // balance Fe + O2 -> Fe2O3, H2 + O2 = H2O (both sides start with a formula, so "GPA = 3.5" is not one)
    [/^(?:[Bb]alance\s+)?(\d*\s*[A-Z(][\w()[\]·.+\s^-]*?(?:->|→|=>|⟶|=)\s*\d*\s*[A-Z(][\w()[\]·.+\s^-]*)$/, m => {
      const equation = m[1].trim(), r = run('equation-balancer-chemistry', { equation, check: '' });
      return say('Balanced', item(r, /^Balanced/), 'Coefficients ' + item(r, /^Coefficients/), 'chemistry/balance', { equation });
    }],
    // sin 30, cos 210°, tan pi/4, sin(30 deg)
    [/^(sin|cos|tan)\s*\(?\s*([-−]?[\d.]*\s*(?:pi|π)?\s*(?:\/\s*\d+)?)\s*(°|deg(?:rees?)?|rad(?:ians?)?)?\s*\)?$/i, m => {
      const fn = m[1].toLowerCase(), angle = m[2].trim(), unit = /^rad/i.test(m[3] || '') ? 'rad' : 'deg';
      if (!/\d|pi|π/i.test(angle)) return null;
      const r = run('unit-circle-reference', { angle, unit });
      return say(`${fn} ${angle}${unit === 'deg' && !/pi|π/i.test(angle) ? '°' : unit === 'rad' ? ' rad' : ''}`, item(r, new RegExp('^' + fn + '$')), item(r, /^Angle/), 'solve/trig', { angle, unit });
    }],
    // mean 2 4 4 5, average of 3, 5, 9, median 1 2 3, sd 2 4 4 4 5 5 7 9
    [/^(mean|average|avg|median|mode|range|variance|sd|std|standard\s+deviation|stats|statistics)\s+(?:of\s+)?([-\d.,;\s]+\d)$/i, m => {
      const data = m[2].trim(), r = run('statistics-calculator', { data }), w = m[1].toLowerCase();
      const pick = /^(mean|average|avg|stats|statistics)$/.test(w) ? /^Mean/ : w === 'median' ? /^Median/ : w === 'mode' ? /^Mode/ : w === 'range' ? /^Range/ : w === 'variance' ? /variance$/i : /standard deviation$/i;
      const i = r.items.find(x => pick.test(x.label));
      return say(i.label, i.value, `Mean ${item(r, /^Mean/)} · median ${item(r, /^Median/)} · ${item(r, /^Count/)} numbers`, 'stats/stats', { data });
    }],
    // 10C3, 10 choose 3, ncr 10 3, 10P3, npr 10 3
    [/^(?:(\d+)\s*([cp])\s*(\d+)|(\d+)\s+choose\s+(\d+)|n([cp])r\s+(\d+)[\s,]+(\d+))$/i, m => {
      const n = m[1] || m[4] || m[7], r = m[3] || m[5] || m[8], perm = /p/i.test(m[2] || m[6] || ''), out = run('probability-calculator', { n, r });
      return say(`${n}${perm ? 'P' : 'C'}${r}`, item(out, perm ? /^Permutations/ : /^Combinations/), perm ? 'Order matters' : 'Order does not matter', 'stats/probability', { n, r });
    }],
    // sig figs 0.00450, significant figures in 1200.0, round 3.14159 to 3 sig figs
    [/^(?:(?:sig(?:nificant)?\s*fig(?:ure)?s?|sf)\s+(?:in\s+|of\s+)?(\S+)|round\s+(\S+)\s+to\s+(\d+)\s+(?:sig(?:nificant)?\s*fig(?:ure)?s?|sf|s\.f\.))$/i, m => {
      if (m[2]) {
        const r = run('significant-figures-calculator', { number: m[2], sig: m[3] });
        return say(`${m[2]} to ${m[3]} significant figures`, r.items[0].value, item(r, /^Scientific/), 'physics/sigfigs', { number: m[2], sig: m[3] });
      }
      const r = run('significant-figures-calculator', { number: m[1], sig: '1' });
      return say(`Significant figures in ${m[1]}`, item(r, /^Significant figures in/), '', 'physics/sigfigs', { number: m[1] });
    }],
    // 0.000045 in scientific notation, scientific notation 299792458, 6.022e23 in standard form
    [/^(?:(.+?)\s+(?:in|to|as)\s+(scientific notation|standard form|e notation)|(?:scientific notation|standard form)\s+(?:of\s+)?(.+))$/i, m => {
      const numbers = (m[1] || m[3]).trim(), r = run('scientific-notation-converter', { numbers }), standard = /standard/i.test(m[2] || '');
      return say(numbers, item(r, standard ? /^Standard form/ : /^Scientific notation/), standard ? item(r, /^Scientific notation/) : 'Standard form ' + item(r, /^Standard form/), 'physics/notation', { numbers });
    }],
    // today in hijri, hijri date, 2027-02-08 in hijri
    [/^(?:(?:today|today's date|todays date)\s+in\s+hijri|hijri(?:\s+date)?(?:\s+today)?|islamic date(?:\s+today)?|(\d{4}-\d\d-\d\d)\s+in\s+hijri|hijri\s+(?:of\s+)?(\d{4}-\d\d-\d\d))$/i, m => {
      const gdate = m[1] || m[2], r = run('hijri-date-converter', Object.assign({ dir: 'g2h' }, gdate ? { gdate } : {}));
      return say(gdate ? `${gdate} in Hijri` : 'Today in Hijri', item(r, /^Hijri date/), item(r, /^Gregorian date/) + ' · by the tabular calendar; moon sighting can differ by a day', 'islamic/hijri', gdate ? { dir: 'g2h', gdate } : { dir: 'g2h' });
    }],
    // 1 ramadan 1448, 10 muharram 1449 ah
    [/^(\d{1,2})\s+([a-z' -]+?)\s+(\d{3,4})(?:\s*ah)?$/i, m => {
      const hm = monthOf(m[2]);
      if (!hm) return null;
      const r = run('hijri-date-converter', { dir: 'h2g', hd: m[1], hm: String(hm), hy: m[3] });
      return say(`${m[1]} ${MONTHS()[hm - 1]} ${m[3]} AH`, item(r, /^Gregorian date/), 'By the tabular calendar; moon sighting can differ by a day', 'islamic/hijri', { dir: 'h2g', hd: m[1], hm: String(hm), hy: m[3] });
    }],
    // element fe, iron element, atomic number 26
    [/^(?:element\s+(.+)|(\S+)\s+element|atomic\s+number\s+(\d{1,3}))$/i, m => {
      const q = (m[1] || m[2] || m[3]).trim(), r = run('periodic-table', { q, filter: 'all', formula: '' });
      return say(r.items[0].label, r.items[0].value, `${item(r, /^Atomic mass/)} · ${item(r, /^Group, period/)}`, 'chemistry/elements', { q });
    }]
  ];

  /** { kind, title, value, extra, go } or null, as shown under the search box. go: the page that shows it in full. */
  function answer(typed, me) {
    const s = String(typed).trim().replace(/[?]+$/, '').trim();
    if (!s || s.length > 200) return null;
    for (const [re, make] of RULES) {
      const m = re.exec(s);
      if (!m) continue;
      try { const a = make(m, me || {}); if (a) return a; } catch (e) { if (e.name !== 'InputError') throw e; return { kind: 'problem', title: e.message }; }
    }
    return null;
  }
  return { answer, quadratic };
});
