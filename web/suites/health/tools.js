// Which tools the Health suite has, which existing apps each one merges, and what a person enters only once (PROFILE).
// See shared/suite-core.js for how a tool is put together.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteTools = factory(root.SmallLib, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, app) {
  'use strict';
  const meta = { id: 'health', name: 'Health Planner', icon: 'heart', tagline: 'Enter your weight, height and age once; every tool uses them',
    description: 'Body mass index, calories, water, exercise and timers, sleep, blood pressure and sugar records, medicine times, periods, pregnancy and child growth. Works offline; nothing leaves your device.',
    apps: ['scientific-calculator'], others: [{ name: 'Calculator & Converter', href: '../calculator-converter/index.html' }, { name: 'Money Planner', href: '../money/index.html' }, { name: 'Writing Desk', href: '../text-writing/index.html' }, { name: 'Family Organiser', href: '../family/index.html' }, { name: 'Study Desk', href: '../study/index.html' }, { name: 'Business Desk', href: '../business/index.html' }, { name: 'Planner & Travel', href: '../planner-travel/index.html' }, { name: 'Design Studio', href: '../design-media/index.html' }, { name: 'Developer & Security Toolbox', href: '../dev-security/index.html' }],
    scripts: ['../../shared/suite-math.js', 'tools.js', 'answer.js', 'screens.js'] };

  const text = x => String(x === undefined || x === null ? '' : x).trim();
  const number = x => { const n = Number(text(x).replace(/,/g, '')); return text(x) !== '' && Number.isFinite(n) ? n : 0; };
  const input = (slug, id) => app(slug).spec.inputs.find(i => i.id === id);
  const ago = days => L.formatDate(L.addDays(L.parseDate(L.todayISO(), 'today'), -days));
  const clock = () => { const d = new Date(); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };

  // ---------- sizes as people say them ----------
  const one = n => String(L.round(n, 1));
  /** Feet and inches in "5'9", "5 ft 9 in", "5.9" (as people write it: 5 feet 9) or "6 ft"; null when it is not such a height. */
  function feet(s) {
    const m = /^(\d)\s*(?:'|’|′|ft|feet|foot)\s*(?:(\d{1,2}(?:\.\d+)?)\s*(?:"|”|″|''|in|inch|inches)?)?$/i.exec(s) || /^([3-8])(?:\.(\d{1,2}))?$/.exec(s);
    if (!m) return null;
    const ft = Number(m[1]), inch = Number(m[2] || 0);
    return ft >= 1 && ft <= 8 && inch < 12 ? { ft, inch } : null;
  }
  /** A height as centimetres: "175", "5'9", "5.9", "1.75 m", "69 in". What cannot be read stays as typed, and the app says what is wrong. */
  function readHeight(typed) {
    const s = text(typed), f = feet(s), m = /^([12](?:\.\d+)?)\s*(?:m|metres?|meters?)?$/i.exec(s), unit = /^(\d+(?:\.\d+)?)\s*(cm|in|inch|inches|")$/i.exec(s);
    if (f) return one((f.ft * 12 + f.inch) * 2.54);
    if (m) return one(Number(m[1]) * 100);
    return unit ? (/^cm$/i.test(unit[2]) ? unit[1] : one(Number(unit[1]) * 2.54)) : s;
  }
  function sayHeight(typed) {
    const cm = Number(readHeight(typed)), s = text(typed);
    if (!(cm >= 50 && cm <= 272)) return '';
    const inches = Math.round(cm / 2.54), f = feet(s);
    if (f && /^\d\.\d/.test(s)) return `${f.ft} ft ${L.fmtSmart(f.inch)} in`; // "5.10" could be misread, so it is said in full
    return s === String(cm) ? `${Math.floor(inches / 12)} ft ${inches % 12} in` : `${one(cm)} cm`;
  }
  /** A weight as kilograms: "72", "72 kg", "158 lb". */
  function readWeight(typed) { const m = /^(\d+(?:\.\d+)?)\s*(kgs?|kilos?|lbs?|pounds?)$/i.exec(text(typed)); return m ? (/^k/i.test(m[2]) ? m[1] : one(Number(m[1]) * 0.45359237)) : text(typed); }
  const sayWeight = typed => (/[a-z]/i.test(text(typed)) && Number(readWeight(typed)) > 0 ? readWeight(typed) + ' kg' : '');
  /** A tape measure in centimetres. No grown-up has a waist of `small` cm or less, so a figure that low is taken as inches. */
  const readTape = small => typed => { const m = /^(\d+(?:\.\d+)?)\s*(cm|in|inch|inches|")?$/i.exec(text(typed)); if (!m) return text(typed); const n = Number(m[1]); return /^cm$/i.test(m[2] || '') || (!m[2] && (n > small || n === 0)) ? m[1] : one(n * 2.54); };
  const sayTape = small => typed => { const cm = readTape(small)(typed); return cm && cm !== text(typed) && Number(cm) > 0 && !/cm$/i.test(text(typed)) ? cm + ' cm' : ''; };
  const tape = (id, label, value, small, help) => ({ id, me: id, label, type: 'number', value, blank: '', read: readTape(small), say: sayTape(small), help });

  // ---------- what a person enters once ----------
  const log = (id, use, label, value, columns, help) => Object.assign({}, input(...use.split('/')), { id, me: id, label, log: true, recent: 8, wide: true, value, blank: [], help,
    columns: input(...use.split('/')).columns.map(c => Object.assign({}, c, c.type === 'date' ? { value: () => L.todayISO() } : c.type === 'time' ? { value: clock } : {}, (columns || {})[c.id])) });
  const PROFILE = {
    sex: { id: 'sex', me: 'sex', label: 'I am', type: 'select', value: 'male', blank: '', options: [{ value: 'male', label: 'Male' }, { value: 'female', label: 'Female' }] },
    age: { id: 'age', me: 'age', label: 'Age (years)', type: 'number', value: '35', blank: '' },
    height: { id: 'height', me: 'height', label: 'Height', type: 'text', value: '172', blank: '', placeholder: '172 or 5\'8', read: readHeight, say: sayHeight, help: 'In cm, or feet and inches: 5\'8 or 5.8' },
    weight: { id: 'weight', me: 'weight', label: 'Weight (kg)', type: 'number', value: '76', blank: '', read: readWeight, say: sayWeight },
    waist: tape('waist', 'Waist (cm or inches)', '92', 60, 'Around the navel, after breathing out. Women: the narrowest point.'),
    neck: tape('neck', 'Neck (cm or inches)', '38', 22, 'Just below the Adam\'s apple.'),
    hip: tape('hip', 'Hips (cm or inches)', '99', 60, 'The widest part.'),
    asian: { id: 'asian', me: 'asian', label: 'Use the limits for South Asians', type: 'checkbox', value: true, blank: true, help: 'Recommended: health risks begin at a lower weight and waist.' },
    activity: { id: 'activity', me: 'activity', label: 'My week', type: 'select', value: 'light', blank: 'light', wide: true, options: [{ value: 'sedentary', label: 'Little or no exercise' }, { value: 'light', label: 'Light exercise 1 to 3 days' }, { value: 'moderate', label: 'Exercise 3 to 5 days' }, { value: 'active', label: 'Hard exercise 6 to 7 days' }, { value: 'very', label: 'Very hard exercise or a physical job' }] },
    goal: { id: 'goal', me: 'goal', label: 'I want to', type: 'select', value: '3', blank: '3', wide: true, options: [{ value: '1', label: 'Lose 0.5 kg a week' }, { value: '2', label: 'Lose 0.25 kg a week' }, { value: '3', label: 'Keep my weight' }, { value: '4', label: 'Gain 0.25 kg a week' }, { value: '5', label: 'Gain 0.5 kg a week' }] },
    protein: Object.assign({}, input('protein-intake-calculator', 'goal'), { id: 'protein', me: 'protein', label: 'Protein for', value: 'sedentary', blank: 'sedentary', wide: true }),
    aim: { id: 'aim', me: 'aim', label: 'Weight I aim for (kg)', type: 'number', value: '', blank: '', read: readWeight, say: sayWeight, help: 'Only if you are well above a healthy weight: protein is then worked out for this one.' },
    wake: { id: 'wake', me: 'wake', label: 'I wake up at', type: 'time', value: '07:00', blank: '07:00' },
    bed: { id: 'bed', me: 'bed', label: 'I go to bed at', type: 'time', value: '23:00', blank: '23:00' },
    food: log('food', 'calorie-counter/rows', 'What I ate', () => [['Paratha', '1', ''], ['Egg', '2', ''], ['Chicken karahi', '1', '450'], ['Roti', '2', '']].map(([food, qty, kcal]) => ({ date: L.todayISO(), food, qty, kcal })),
      { food: { suggest: Object.keys(app('calorie-counter').FOODS) }, kcal: { label: 'kcal each' } }, 'Leave kcal empty for common foods such as roti, rice, daal, egg, milk and banana.'),
    pressure: log('pressure', 'blood-pressure-log/rows', 'My readings', () => [[12, '134', '86', '76'], [9, '131', '84', '74'], [6, '128', '83', '72'], [3, '126', '81', '73'], [1, '124', '79', '70']].map(([d, sys, dia, pulse]) => ({ date: ago(d), time: '08:00', sys, dia, pulse })),
      { sys: { label: 'Top' }, dia: { label: 'Bottom' } }, 'Sit quietly for 5 minutes first.'),
    sugar: log('sugar', 'blood-sugar-log/rows', 'My readings', () => [[5, '07:00', 'fasting', '118'], [4, '15:30', 'after', '168'], [3, '07:10', 'fasting', '112'], [2, '15:00', 'after', '155'], [1, '07:05', 'fasting', '109']].map(([d, time, when, value]) => ({ date: ago(d), time, when, value }))),
    medicines: Object.assign({}, input('medicine-schedule-planner', 'meds'), { id: 'medicines', me: 'medicines', label: 'My medicines', log: true, wide: true, blank: [], columns: input('medicine-schedule-planner', 'meds').columns.map(c => (c.id === 'for' ? Object.assign({}, c, { label: 'Days' }) : c)), help: 'Days: how many days to take it. Leave it empty for all days.' }),
    symptoms: log('symptoms', 'symptom-diary/rows', 'My diary', () => [[11, '09:00', 'Headache', '6', 'slept late'], [9, '18:30', 'Headache', '5', 'long screen time'], [8, '', 'Acidity', '4', 'spicy dinner'], [4, '10:00', 'Headache', '3', ''], [1, '08:00', 'Headache', '2', 'drank more water']].map(([d, time, symptom, severity, note]) => ({ date: ago(d), time, symptom, severity, note })),
      { note: { label: 'Note' } }, 'In the note: what came before it, a food, a medicine.'),
    mood: log('mood', 'mood-tracker/rows', 'My days', () => [[6, '2', 'work'], [5, '3', 'work, slept badly'], [4, '3', ''], [3, '4', 'walk'], [2, '4', 'friends'], [1, '4', 'walk'], [0, '5', 'walk, family']].map(([d, mood, tags]) => ({ date: ago(d), mood, tags })), { tags: { label: 'What was in it' } }, 'Such as: walk, family, work. The tool shows which of them go with better days.'),
    feeds: log('feeds', 'baby-feeding-log/rows', 'Baby\'s day', () => [['06:00', 'breast', '20', ''], ['07:30', 'sleep', '120', ''], ['09:45', 'bottle', '', '90'], ['10:10', 'wet', '', '']].map(([time, kind, minutes, amount]) => ({ date: L.todayISO(), time, kind, minutes, amount })), { minutes: { label: 'Minutes' }, amount: { label: 'Bottle' } }),
    periods: log('periods', 'period-tracker/rows', 'My periods', () => [[102, '5'], [74, '4'], [45, '5'], [17, '5']].reverse().map(([d, days]) => ({ start: ago(d), days })), { start: { value: '' }, days: { label: 'Days it lasted' } }),
    nights: { id: 'nights', me: 'nights', label: 'Hours I slept', type: 'rows', rowName: 'night', wide: true, columns: input('sleep-debt-calculator', 'nights').columns, value: input('sleep-debt-calculator', 'nights').value, blank: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map(day => ({ day, slept: '' })), help: '7:30 or 7.5. Leave a night empty to skip it.' },
    childName: { id: 'childName', me: 'childName', label: 'Name', type: 'text', value: 'Zara', blank: '' },
    childBorn: { id: 'childBorn', me: 'childBorn', label: 'Date of birth', type: 'date', value: () => ago(310), blank: '' },
    childSex: { id: 'childSex', me: 'childSex', label: 'Girl or boy', type: 'select', value: 'girl', blank: '', options: [{ value: 'girl', label: 'Girl' }, { value: 'boy', label: 'Boy' }] },
    childKg: { id: 'childKg', me: 'childKg', label: 'Weight (kg)', type: 'number', value: '8.6', blank: '' }, childCm: { id: 'childCm', me: 'childCm', label: 'Length or height (cm)', type: 'number', value: '72', blank: '' },
    childDone: Object.assign({}, input('vaccination-schedule-child', 'done'), { me: 'childDone', label: 'Visits done (see the card)', value: 'm9', blank: 'none', short: true })
  };
  /** One of the facts above as an input of an app: the same box, wherever it is shown. */
  const fact = k => { const f = Object.assign({}, PROFILE[k]); delete f.id; return f; };

  // ---------- what is still missing ----------
  const NAMES = { sex: 'male or female', age: 'your age', height: 'your height', weight: 'your weight', waist: 'your waist', neck: 'your neck', hip: 'your hips', childBorn: 'the date of birth', childSex: 'girl or boy' };
  /** "Enter your age and your height." while one of these is still empty. */
  const needs = (...keys) => (s, own, me) => { const miss = keys.filter(k => text(me[k]) === '').map(k => NAMES[k]); return miss.length ? `Enter ${miss.length > 1 ? miss.slice(0, -1).join(', ') + ' and ' + miss[miss.length - 1] : miss[0]} to see this.` : ''; };
  const filled = (...keys) => r => keys.some(k => text(r[k]) !== '');
  function checkAdult(s, me) { if (text(me.age) !== '' && number(me.age) > 0 && number(me.age) < 18) L.fail('These ranges are for people aged 18 and over. For a child under 5, open My child.'); }

  // ---------- results shaped for one page ----------
  const item = (r, re) => (r.items.find(i => re.test(i.label)) || {}).value || '';
  const without = re => r => Object.assign(r, { items: r.items.filter(i => !re.test(i.label)) });
  const LIMITS = asian => (asian ? [18.5, 23, 27.5] : [18.5, 25, 30]);
  function bmiScale(r, s) {
    const [low, high, top] = LIMITS(s.asian), at = number(item(r, /^BMI$/));
    return Object.assign(r, { scale: { at, now: ['Underweight', 'Healthy', 'Overweight', 'Obese'].indexOf(item(r, /^Category/)), text: String(at), min: 15, max: 37, bands: [{ to: low, label: 'Low' }, { to: high, label: 'Healthy', good: true }, { to: top, label: 'Over' }, { to: Infinity, label: 'Obese' }] } });
  }
  function fatScale(r, s) {
    const b = s.sex === 'female' ? [14, 21, 25, 32] : [6, 14, 18, 25], at = number(item(r, /^Body fat/).replace('%', ''));
    return Object.assign(r, { scale: { at, now: ['Essential fat', 'Athletes', 'Fitness', 'Average', 'Obese'].indexOf(item(r, /^Category/)), text: at + '%', min: 0, max: s.sex === 'female' ? 45 : 38, bands: [{ to: b[0], label: 'Too low' }, { to: b[1], label: 'Athlete' }, { to: b[2], label: 'Fit', good: true }, { to: b[3], label: 'Average' }, { to: Infinity, label: 'High' }] } });
  }
  /** Calories a day for each goal, from the calorie app: the one source for every calorie figure in the suite. */
  function calories(me) {
    return app('bmr-and-calorie-calculator').spec.compute({ sex: me.sex, age: me.age, weight: me.weight, height: me.height, activity: me.activity === 'very' ? 'athlete' : me.activity, bodyfat: '' });
  }
  const goalRow = (r, me) => r.table.rows[Number(me.goal)] || r.table.rows[3];
  const target = me => String(number(goalRow(calories(me), me)[1].replace(/[^\d]/g, '')));
  function checkGoal(s) {
    const m = number(s.height) / 100, b = m ? number(s.weight) / (m * m) : 0;
    if (b > 0 && b < 18.5 && ['1', '2'].includes(String(s.goal))) L.fail('Your weight is already below the healthy range, so this tool does not plan to lose more. Please talk to a doctor.');
    if (complete(s) && number(quietly(() => target(s)) || '800') < 800) L.fail('This goal leaves fewer than 800 kcal a day, which is not safe without a doctor. Choose a slower one.');
  }
  const perKg = me => { const p = app('protein-intake-calculator').protein(number(me.aim) || number(me.weight), me.protein).target; return String(L.round(p / number(me.weight), 3)); };
  /** Water for a normal day, in litres; the app's own figure. */
  const water = me => app('water-intake-calculator').spec.compute({ kg: me.weight, ex: '0', hot: false, glass: '250', hours: String(awake(me)) });
  function awake(me) { const min = t => { const m = /^(\d{1,2}):(\d{2})$/.exec(text(t)); return m ? +m[1] * 60 + +m[2] : NaN; }, d = (min(me.bed) - min(me.wake) + 1440) % 1440; return d >= 60 ? L.round(d / 60, 1) : 16; }
  const complete = me => ['sex', 'age', 'height', 'weight'].every(k => text(me[k]) !== '');
  const quietly = fn => { try { return fn(); } catch (e) { if (e.name !== 'InputError') throw e; return ''; } };

  /** The healthy range is already in the first card; here the middle of it comes first. */
  function aimFirst(r) { r.items = r.items.filter(i => /^Middle/.test(i.label)).map(() => ({ label: 'A weight to aim for', value: 'about ' + item(r, /^Middle/), highlight: true })).concat(r.items.filter(i => /^In pounds/.test(i.label)).map(i => ({ label: 'Healthy range in pounds', value: i.value }))); return r; }
  /** The schedule in four columns: the weekday goes, and what each vaccine is for stays in the line above the table. */
  function vaccineTable(r) { const t = r.table, drop = t.columns.indexOf('Day'), v = t.columns.indexOf('Vaccines'), cut = row => row.map((c, i) => (i === v ? String(c).replace(/ \([^)]*\)/g, '') : c)).filter((c, i) => i !== drop); r.table = Object.assign({}, t, { columns: cut(t.columns), rows: t.rows.map(cut) }); return r; }
  function growthFirst(r) { const main = r.items.find(i => /^Weight-for-age/.test(i.label)) || r.items.find(i => /-for-age/.test(i.label)); r.items = [Object.assign({}, main, { highlight: true })].concat(r.items.filter(i => i !== main && !/^WHO median/.test(i.label))); return r; }

  /** Points over time for a drawing, oldest first: { columns, rows }. */
  const plot = (columns, rows) => ({ columns, rows });
  const day = iso => iso.slice(5);
  const pressurePlot = r => Object.assign(r, { plot: plot(['Date', 'Top', 'Bottom'], r.table.rows.map(x => [day(x[0]), x[2].split('/')[0], x[2].split('/')[1]])) });
  const sugarPlot = r => Object.assign(r, { plot: plot(['Date', 'Reading'], r.table.rows.map(x => [day(x[0]), x[3]])) });
  const moodPlot = r => Object.assign(r, { plot: plot(['Date', 'Mood'], (r.bars || []).map(b => [b.label, b.value])) });

  // ---------- periods ----------
  const lastPeriod = me => (me.periods || []).map(r => text(r.start)).filter(d => /^\d{4}-\d\d-\d\d$/.test(d) && d <= L.todayISO()).sort().pop() || '';
  const tracker = (rows, typical) => app('period-tracker').spec.compute({ rows, typical, today: L.todayISO(), count: '3' });
  /** The length of the cycle that the period tracker works with, so that both cards say the same dates. */
  const cycleOf = (rows, typical) => { const r = tracker(rows, typical), last = rows.map(x => text(x.start)).sort().pop(); return String(L.daysBetween(L.parseDate(last, 'date'), L.parseDate(r.table.rows[0][0], 'date'))); };

  const single = (id, name, words, slug, more, tab) => Object.assign({ id, name, words, parts: [Object.assign({ app: slug }, more)] }, tab);
  const is = (id, ...values) => v => values.includes(String(v[id]));
  const RUN = ['running'];

  const tools = [
    { id: 'body', name: 'My body', icon: 'body', group: 'My body', blurb: 'Healthy weight, body fat and waist, from one set of measurements', words: 'bmi obese wazan motapa overweight', tabs: [
      { id: 'body', name: 'My body', words: 'bmi body mass index healthy ideal weight fat waist hip ratio', personal: true, side: true, shared: ['sex', 'age', 'height', 'weight', 'waist', 'neck', 'hip', 'asian'].map(k => PROFILE[k]), check: checkAdult, parts: [
        { app: 'bmi-calculator', name: 'Weight for my height', need: needs('height', 'weight'), from: s => ({ units: 'metric', weight: s.weight, height: s.height, asian: s.asian }), fix: { inches: '0' }, after: bmiScale, scale: true },
        { app: 'body-fat-calculator', name: 'Body fat', need: (s, own, me) => needs(...(me.sex === 'female' ? ['height', 'waist', 'neck', 'hip'] : ['sex', 'height', 'waist', 'neck']))(s, own, me), from: s => ({ sex: s.sex, height: s.height, neck: s.neck, waist: s.waist, hip: s.hip, weight: s.weight }), fix: { unit: 'cm' }, after: fatScale, scale: true },
        { app: 'waist-to-hip-ratio', name: 'Waist', need: needs('sex', 'waist', 'hip'), from: s => ({ sex: s.sex, waist: s.waist, hip: s.hip, height: s.height, asian: s.asian }), fix: { unit: 'cm' } },
        { app: 'ideal-weight-calculator', name: 'Weight to aim for', need: needs('sex', 'height'), from: s => ({ cm: s.height, sex: s.sex, asian: s.asian }), fix: { unit: 'cm', feet: '', inches: '' }, after: aimFirst }] }] },
    { id: 'food', name: 'Food & calories', icon: 'food', group: 'My body', blurb: 'What to eat each day, and what you ate today', words: 'diet khana calorie nutrition', tabs: [
      { id: 'day', name: 'My daily target', words: 'calories macros protein carbs fat bmr tdee lose gain weight', personal: true, side: true, shared: ['sex', 'age', 'height', 'weight', 'activity', 'goal', 'protein', 'aim'].map(k => PROFILE[k]).concat({ id: 'meals', label: 'Meals a day', type: 'number', value: '3' }), check: s => { checkGoal(s); }, parts: [
        { app: 'macro-calculator', name: 'Each day', need: needs('sex', 'age', 'height', 'weight'), from: s => ({ sex: s.sex, age: s.age, weight: s.weight, height: s.height, activity: s.activity, goal: 'keep', calories: complete(s) ? quietly(() => target(s)) : '', protein: number(s.weight) ? perKg(s) : '1', meals: s.meals }),
          after: (r, s) => { const c = goalRow(calories(s), s)[3]; r.items[0] = { label: 'Calories a day', value: r.items[0].value.replace(/ \(.*/, ''), highlight: true }; if (c !== 'OK') r.items.splice(1, 0, { label: 'Take care', value: c }); return r; }, split: 'Where the calories come from' },
        { app: 'protein-intake-calculator', name: 'Protein', need: needs('weight'), from: s => ({ weight: s.weight, goal: s.protein, goalWeight: s.aim, meals: s.meals, calories: '' }) },
        { app: 'bmr-and-calorie-calculator', name: 'To lose or gain', need: needs('sex', 'age', 'height', 'weight'), from: s => ({ sex: s.sex, age: s.age, weight: s.weight, height: s.height, activity: s.activity === 'very' ? 'athlete' : s.activity }), fix: { bodyfat: '' }, after: without(/^Height used|^To (lose|gain)/), open: 'table' }] },
      single('log', 'What I ate', 'food log calorie counter roti paratha', 'calorie-counter', { ask: [PROFILE.food],
        need: (s, own) => { const known = app('calorie-counter').FOODS, open = own.food.find(r => text(r.food) && !text(r.kcal) && !L.hasOwn(known, text(r.food).toLowerCase()) && !L.hasOwn(known, text(r.food).toLowerCase().replace(/s$/, ''))); return open ? `Type the kcal for “${text(open.food)}”, or pick a food from the list.` : ''; },
        log: { id: 'food', to: 'rows', any: ['food', 'kcal'], first: 'something you ate' }, own: { goal: { label: 'Calories a day', fromMe: me => (complete(me) ? quietly(() => target(me)) : ''), help: 'Starts as your daily target.' }, day: { label: 'Day to show', help: 'Empty: the latest day.' } }, open: 'table', copyTable: true })] },
    { id: 'water', name: 'Water & fasting', icon: 'drop', group: 'My body', blurb: 'Glasses a day, a fasting clock and water in Ramadan', words: 'pani roza', tabs: [
      single('day', 'Water', 'glasses drink litres hydration', 'water-intake-calculator', { need: needs('weight'), own: { kg: fact('weight'), ex: { label: 'Exercise today (minutes)', value: '0' }, hours: { label: 'Hours awake', fromMe: me => String(awake(me)) } } }, { personal: true }),
      { id: 'fasting', name: 'Fasting clock', words: 'intermittent fasting 16:8 timer', live: { key: 'live', auto: true }, parts: [{ app: 'fasting-timer', hide: ['live'], when: { hours: is('plan', 'custom') }, own: { start: { label: 'Last meal finished', now: 'It was just now' } } }] },
      single('ramadan', 'Ramadan', 'sehri iftar roza water hydration', 'ramadan-hydration-planner', { own: { target: { fromMe: me => (text(me.weight) ? quietly(() => String(parseFloat(item(water(me), /^Daily water/)))) : ''), help: 'Starts as the need for your weight.' } }, open: 'table' })] },

    { id: 'move', name: 'Walk, run & burn', icon: 'walk', group: 'Move & rest', blurb: 'Calories burned, steps, running pace and pulse zones', words: 'exercise activity warzish', tabs: [
      single('burn', 'Calories burned', 'met cricket football cycling swimming gym', 'calories-burned-calculator', { need: needs('weight'), own: { weight: fact('weight') }, fix: { unit: 'kg' }, open: 'bars' }, { personal: true }),
      single('steps', 'Steps', 'walk distance km pedometer 10000', 'steps-to-distance-converter', { need: needs('height', 'weight'), own: { height: fact('height'), weight: fact('weight') } }, { personal: true }),
      single('pace', 'Running pace', 'run marathon 5k 10k speed', 'pace-calculator', { when: { dist: is('find', 'pace', 'time'), time: is('find', 'pace', 'dist'), pace: is('find', 'time', 'dist') }, short: { find: { pace: 'Pace', time: 'Time', dist: 'Distance' }, unit: { km: 'km', mi: 'miles' } } }),
      single('pulse', 'Pulse zones', 'heart rate zone cardio maximum', 'heart-rate-zone-calculator', { need: needs('age'), own: { age: fact('age') }, open: 'table' }, { personal: true })] },
    { id: 'workout', name: 'Workout', icon: 'dumbbell', group: 'Move & rest', blurb: 'Interval timer, guided stretches and gym weights', words: 'gym hiit exercise timer', tabs: [
      { id: 'timer', name: 'Interval timer', words: 'hiit tabata rounds rest', live: { start: 'Start the workout', awake: true }, parts: [{ app: 'workout-timer-hiit', hide: RUN }] },
      { id: 'stretch', name: 'Stretching', words: 'stretch back neck legs routine', live: { start: 'Start stretching', awake: true }, parts: [{ app: 'stretching-routine-timer', hide: RUN, own: { hold: { label: 'Hold each stretch (seconds)', help: 'Empty: as listed.' }, gap: { label: 'Time to switch (seconds)' } } }] },
      single('max', 'Heaviest lift', 'one rep max 1rm weights bench squat', 'one-rep-max-calculator', { open: 'table' })] },
    { id: 'sleep', name: 'Sleep & calm', icon: 'moon', group: 'Move & rest', blurb: 'How much sleep you are missing, and guided breathing', words: 'neend relax stress', tabs: [
      single('debt', 'Sleep', 'sleep debt hours night tired', 'sleep-debt-calculator', { ask: [PROFILE.nights], need: (s, own) => (own.nights.some(filled('slept')) ? '' : 'Type the hours you slept on at least one night.'), from: (s, own) => ({ nights: own.nights }), open: 'bars' }, { personal: true }),
      { id: 'breathe', name: 'Breathing', words: 'breathing box 4-7-8 calm anxiety saans', live: { start: 'Start', awake: true }, parts: [{ app: 'breathing-exercise', breathe: true, hide: RUN, when: { custom: is('pattern', 'custom') }, own: { cycles: { label: 'Breaths' }, custom: { help: '' } } }] }] },
    { id: 'breaks', name: 'Desk breaks', icon: 'desk', group: 'Move & rest', blurb: 'One reminder for your eyes, your back and your legs', words: 'eye posture 20-20-20 screen office reminder', tabs: [
      { id: 'breaks', name: 'Desk breaks', words: 'eye strain posture sit stand', live: { start: 'Start reminders' }, shared: [{ use: 'eye-break-reminder-20-20-20/start', label: 'Work starts' }, { use: 'eye-break-reminder-20-20-20/end', label: 'Work ends' }, { use: 'eye-break-reminder-20-20-20/sound', label: 'Sound' }], parts: [
        { app: 'eye-break-reminder-20-20-20', name: 'Eyes', from: s => ({ start: s.start, end: s.end, sound: s.sound }), hide: RUN, own: { every: { label: 'Eye break every (minutes)' } } },
        { app: 'posture-reminder', name: 'Back and legs', from: s => ({ start: s.start, end: s.end, sound: s.sound }), hide: RUN, own: { every: { label: 'Sit straight every (minutes)' }, move: { label: 'Stand up every (minutes)', help: '0: never.' } } }] }] },

    { id: 'readings', name: 'Blood pressure & sugar', icon: 'pulse', group: 'Health records', blurb: 'Your readings, their average and how they change', words: 'bp diabetes hypertension sugar glucose', tabs: [
      single('pressure', 'Blood pressure', 'bp systolic diastolic pulse hypertension', 'blood-pressure-log', { ask: [PROFILE.pressure], log: { id: 'pressure', to: 'rows', any: ['sys', 'dia'], first: 'a reading' }, after: pressurePlot, chart: { x: 'Date', y: ['Top', 'Bottom'], title: 'Blood pressure (mmHg)', near: true }, copyTable: true, short: { guide: { acc: 'American (ACC/AHA)', esh: 'European (ESC/ESH)' } } }),
      single('sugar', 'Blood sugar', 'glucose diabetes a1c hba1c fasting', 'blood-sugar-log', { ask: [PROFILE.sugar], log: { id: 'sugar', to: 'rows', any: ['value'], first: 'a reading' }, after: sugarPlot, chart: { x: 'Date', y: ['Reading'], title: 'Blood sugar', near: true }, copyTable: true })] },
    { id: 'medicine', name: 'Medicines', icon: 'pill', group: 'Health records', blurb: 'The times for each medicine, and a dose by weight', words: 'dawa dose tablet syrup prescription', tabs: [
      single('times', 'Times', 'medicine schedule chart reminder antibiotic', 'medicine-schedule-planner', { ask: [PROFILE.medicines], log: { id: 'medicines', to: 'meds', any: ['name'], first: 'a medicine' }, own: { wake: fact('wake'), bed: fact('bed'), days: { label: 'Days on the chart' } }, after: without(/^Doses on day 1/), lead: 'text', copyTable: true }),
      single('dose', 'Dose by weight', 'syrup mg per kg child dosage ml', 'dosage-by-weight-calculator', {}, { about: 'Type every number from the prescription and the bottle. This only does the arithmetic: check the result with your doctor or pharmacist before you give any medicine.' })] },
    { id: 'diary', name: 'Diary', icon: 'diary', group: 'Health records', blurb: 'Symptoms, mood and habits, ready to show a doctor', words: 'record journal', tabs: [
      single('symptoms', 'Symptoms', 'headache pain dard symptom', 'symptom-diary', { ask: [PROFILE.symptoms], log: { id: 'symptoms', to: 'rows', any: ['symptom'], first: 'an entry' }, open: 'table', copyTable: true }),
      single('mood', 'Mood', 'mood happy sad feelings', 'mood-tracker', { ask: [PROFILE.mood], log: { id: 'mood', to: 'rows', any: ['date'], first: 'a day' }, after: moodPlot, chart: { x: 'Date', y: ['Mood'], title: 'Mood, from 1 to 5' } }),
      single('alcohol', 'Alcohol-free days', 'alcohol drink habit streak', 'alcohol-free-days-tracker', { hide: ['today'], open: 'bars' })] },

    { id: 'cycle', name: 'Periods & pregnancy', icon: 'cycle', group: 'Family', blurb: 'The next period, fertile days and the due date', words: 'women haiz hamal mahwari', tabs: [
      { id: 'cycle', name: 'My cycle', words: 'period menstruation ovulation fertile', shared: [PROFILE.periods, { id: 'typical', label: 'Usual cycle (days)', type: 'number', value: '28', help: 'Used while only one period is entered.' }], parts: [
        { app: 'period-tracker', name: 'Next period', log: { id: 'periods', to: 'rows', any: ['start'], first: 'the first day of a period' }, from: s => ({ typical: s.typical, today: L.todayISO() }), hide: ['count'], after: without(/^Estimated ovulation/) },
        { app: 'ovulation-calculator', name: 'Fertile days', need: s => (s.periods.some(filled('start')) ? '' : 'Add the first day of a period to see this.'), from: s => { const rows = s.periods.filter(filled('start')); return { lmp: rows.map(r => text(r.start)).sort().pop() || '', cycle: rows.length ? quietly(() => cycleOf(rows, s.typical)) || s.typical : s.typical }; }, hide: ['count'] }] },
      single('pregnancy', 'Pregnancy', 'due date baby weeks trimester ivf', 'pregnancy-due-date-calculator', { hide: ['today'], when: { cycle: is('method', 'lmp'), embryo: is('method', 'ivf') }, labels: v => ({ date: { lmp: 'First day of the last period', conception: 'Date of conception', ivf: 'Date of the transfer' }[v.method] }),
        own: { date: { fromMe: lastPeriod }, cycle: { label: 'Usual cycle (days)' } }, short: { method: { lmp: 'The last period', conception: 'The conception', ivf: 'An IVF transfer' } }, open: 'table' })] },
    { id: 'child', name: 'My child', icon: 'child', group: 'Family', blurb: 'Vaccines due, growth and a feeding log', words: 'baby bacha infant kid', tabs: [
      { id: 'child', name: 'Vaccines & growth', words: 'vaccination epi percentile height weight teeka', personal: true, shared: [PROFILE.childName, PROFILE.childBorn, PROFILE.childSex], parts: [
        { app: 'vaccination-schedule-child', name: 'Vaccines', need: needs('childBorn'), from: s => ({ name: s.childName, dob: s.childBorn, today: L.todayISO() }), ask: [], own: { done: PROFILE.childDone }, after: vaccineTable, open: 'table' },
        { app: 'child-growth-percentile', name: 'Growth', need: (s, own, me) => needs('childBorn', 'childSex')(s, own, me) || (text(own.weight) || text(own.height) ? '' : 'Enter the weight or the height to see this.'), from: s => ({ sex: s.childSex, dob: s.childBorn }), own: { date: { value: () => L.todayISO() }, weight: fact('childKg'), height: fact('childCm'), method: { value: 'lying', help: 'Lying down is usual under 2 years.' } }, after: growthFirst, open: 'bars' }] },
      single('feeds', 'Baby log', 'feeding breast bottle diaper sleep milk', 'baby-feeding-log', { ask: [PROFILE.feeds], log: { id: 'feeds', to: 'rows', any: ['time'], first: 'an entry' }, open: 'table', copyTable: true })] }
  ];
  const GROUPS = ['My body', 'Move & rest', 'Health records', 'Family'];
  const EXAMPLES = ['bmi 72 kg 5\'8', '10000 steps', 'cricket 1 hour', '2 paratha', 'bp 135/88', '10 km in 55 min'];
  const ALSO = [['Convert units', 'converter kg lb feet cm', 'convert'], ['Age from a date of birth', 'age birthday', 'dates/age'], ['Recipe for more people', 'recipe cooking kitchen', 'kitchen']]
    .map(([name, words, path]) => ({ name, words, href: '../calculator-converter/index.html#/' + path, note: 'In Calculator & Converter' }));
  return { meta, tools, GROUPS, EXAMPLES, ALSO, PROFILE, readHeight, sayHeight, readWeight, readTape, calories, goalRow, target, water, awake, complete, lastPeriod, LIMITS };
});
