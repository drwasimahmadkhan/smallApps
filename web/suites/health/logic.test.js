const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const T = require('./tools.js');
const A = require('./answer.js');
const Core = require('../../shared/suite-core.js');
const app = slug => require('../../apps/' + slug + '/logic.js');
const inputs = Object.keys(T.PROFILE).map(k => ({ ...T.PROFILE[k], id: k }));
const facts = more => { const me = {}; Object.keys(T.PROFILE).forEach(k => { me[k] = Core.defaultOf(T.PROFILE[k]); }); return Core.plain(inputs, { ...me, ...more }); };
const blank = more => { const me = {}; Object.keys(T.PROFILE).forEach(k => { me[k] = Core.defaultOf({ ...T.PROFILE[k], value: T.PROFILE[k].blank }); }); return Core.plain(inputs, { ...me, ...more }); };
const parts = [];
for (const tool of T.tools) for (const tab of tool.tabs) for (const part of tab.parts) parts.push({ tool, tab, part, name: `${tool.id}/${tab.id}/${Core.partKey(part)}` });
const find = name => { const p = parts.find(x => x.name === name); assert.ok(p, name); return p; };
/** The part's result for these facts, with `own` typed over the part's own boxes, as the page works it out. */
function run(name, me, own) {
  const p = find(name), all = me || facts(), list = Core.sharedInputs(p.tab, app), s = Core.defaults(list, all);
  list.forEach(i => { if (i.me) s[i.id] = all[i.me]; });
  const mine = Core.ownInputs(p.part, p.tab, app, all), o = Core.defaults(mine, all);
  mine.forEach(i => { if (i.me) o[i.id] = all[i.me]; });
  if (p.tab.check) p.tab.check(Core.plain(list, s), all);
  return Core.compute(p.part, p.tab, app, s, Object.assign(o, own), all);
}
const item = (r, label) => { const i = r.items.find(x => (label instanceof RegExp ? label.test(x.label) : x.label === label)); assert.ok(i, `no ${label} in ${r.items.map(x => x.label)}`); return i.value; };
const refuses = (fn, re) => assert.throws(fn, e => e.name === 'InputError' && re.test(e.message));
const ago = n => L.formatDate(L.addDays(L.parseDate(L.todayISO(), 'today'), -n));

test('every Health app is here, and in no other suite', () => {
  const here = Core.appsOf(T.tools), all = require('../../../catalog/ideas.json').ideas.filter(i => i.platform === 'web' && i.category === 'Health & Fitness').map(i => i.slug);
  assert.equal(all.length, 35);
  assert.deepEqual([...here].sort(), [...all].sort());
  for (const other of ['calculator-converter', 'money']) { const there = Core.appsOf(require(`../${other}/tools.js`).tools); assert.deepEqual(here.filter(s => there.includes(s)), [], other); }
  const calc = require('../calculator-converter/tools.js').tools;
  for (const a of T.ALSO) { const [id, tab] = a.href.split('#/')[1].split('/'), tool = calc.find(t => t.id === id); assert.ok(tool && (!tab || tool.tabs.some(t => t.id === tab)), a.href); }
});

test('every part gives an answer for the example, and asks quietly for what is missing', () => {
  for (const p of parts) assert.ok(run(p.name).items.length > 0, p.name);
  for (const p of parts) {
    try { run(p.name, blank()); } catch (e) { assert.equal(e.name, 'InputError', `${p.name}: ${e.stack}`); assert.ok(e.quiet, `${p.name} is not quiet: ${e.message}`); assert.ok(e.message.length < 120, e.message); }
  }
  refuses(() => run('body/body/bmi-calculator', blank({ weight: '70' })), /^Enter your height to see this\.$/);
  refuses(() => run('food/day/macro-calculator', blank()), /^Enter male or female, your age, your height and your weight to see this\.$/);
  refuses(() => run('readings/pressure/blood-pressure-log', blank()), /^Add a reading to see this\.$/);
});

test('sizes as people type them', () => {
  const h = T.readHeight;
  assert.equal(h('172'), '172'); assert.equal(h('172 cm'), '172'); assert.equal(h('1.72 m'), '172'); assert.equal(h('1.72'), '172');
  for (const t of ["5'8", '5\'8"', '5 ft 8 in', '5ft8', '5 feet 8 inches', '5.8', '5’8”']) assert.equal(h(t), '172.7', t); // 68 in x 2.54 = 172.72
  assert.equal(h('5.10'), '177.8'); assert.equal(h('5.1'), '154.9'); assert.equal(h('6 ft'), '182.9'); assert.equal(h('6'), '182.9'); assert.equal(h('68 in'), '172.7');
  for (const t of ['', 'tall', "5'13", '9.9', '5.12']) assert.equal(h(t), t); // left for the app to refuse
  assert.equal(T.sayHeight('5.10'), '5 ft 10 in'); assert.equal(T.sayHeight("5'8"), '172.7 cm'); assert.equal(T.sayHeight('172'), '5 ft 8 in'); assert.equal(T.sayHeight('x'), '');
  assert.equal(T.readWeight('158 lb'), '71.7'); assert.equal(T.readWeight('72 kg'), '72'); assert.equal(T.readWeight('72'), '72');
  const waist = T.readTape(60);
  assert.equal(waist('36'), '91.4'); assert.equal(waist('92'), '92'); assert.equal(waist('36 in'), '91.4'); assert.equal(waist('58 cm'), '58'); assert.equal(waist('0'), '0');
  assert.equal(run('body/body/bmi-calculator', facts({ height: "5'8", weight: '158 lb' })).items[0].value, '24.0'); // 71.7 / 1.727^2
});

test('my body: one set of measurements, sums by hand', () => {
  const b = run('body/body/bmi-calculator');
  assert.equal(item(b, 'BMI'), '25.7'); assert.equal(item(b, 'Category'), 'Overweight');             // 76 / 1.72^2 = 25.69
  assert.equal(item(b, 'Healthy weight for your height'), '54.7 – 68.0 kg');                         // 18.5 and 23 x 2.9584
  assert.equal(item(run('body/body/bmi-calculator', facts({ asian: false })), 'Healthy weight for your height'), '54.7 – 74.0 kg');
  // 86.010 x log10(92 - 38) - 70.041 x log10(172) + 36.76, in inches: 21.26 and 67.72 -> 114.18 - 128.23 + 36.76 = 22.7
  assert.ok(Math.abs(parseFloat(item(run('body/body/body-fat-calculator'), 'Body fat')) - 22.7) < 0.2);
  assert.equal(item(run('body/body/waist-to-hip-ratio'), 'Waist-to-hip ratio'), '0.93');               // 92 / 99
  assert.equal(item(run('body/body/ideal-weight-calculator'), 'A weight to aim for'), 'about 61.2 kg'); // (54.7 + 67.7) / 2
  refuses(() => run('body/body/bmi-calculator', facts({ age: '12' })), /18 and over/);
  refuses(() => run('body/body/body-fat-calculator', facts({ sex: 'female', hip: '' })), /Enter your hips/);
});

test('the pointer on the scale always stands in the category of the app', () => {
  const NAME = { Underweight: 'Low', Healthy: 'Healthy', Overweight: 'Over', Obese: 'Obese' };
  for (const asian of [true, false]) for (let kg = 40; kg <= 120; kg += 0.7) {
    const r = run('body/body/bmi-calculator', facts({ weight: String(L.round(kg, 1)), asian })), b = r.scale.bands[r.scale.now];
    assert.ok(r.scale.at <= b.to && (r.scale.now === 0 || r.scale.at >= r.scale.bands[r.scale.now - 1].to), `${kg} kg`);
    assert.equal(b.label, NAME[item(r, 'Category')], `${kg} kg, ${asian}`);
  }
  const FAT = { 'Essential fat': 'Too low', Athletes: 'Athlete', Fitness: 'Fit', Average: 'Average', Obese: 'High' };
  for (const sex of ['male', 'female']) for (let w = 60; w <= 120; w += 3) {
    let r; try { r = run('body/body/body-fat-calculator', facts({ sex, waist: w + ' cm', neck: '36' })); } catch (e) { continue; }
    const n = r.scale.now, at = r.scale.bands[n]; assert.ok(r.scale.at <= at.to && (n === 0 || r.scale.at >= r.scale.bands[n - 1].to), `${sex} ${w} ${r.scale.at}`); assert.equal(at.label, FAT[item(r, /^Category/)], `${sex} ${w} ${r.scale.at}`);
  }
});

test('calories: one figure everywhere, and no unsafe goal', () => {
  // 10 x 76 + 6.25 x 172 - 5 x 35 + 5 = 1,665; x 1.375 = 2,289
  const r = run('food/day/macro-calculator');
  assert.equal(item(r, 'Calories a day'), '2,289 kcal'); assert.equal(item(run('food/day/bmr-and-calorie-calculator'), /^Calories to maintain/), '2,289 kcal a day');
  assert.match(item(r, 'Protein'), /^68 g /); assert.match(item(run('food/day/protein-intake-calculator'), /^Protein to aim/), /^68 g/);   // 0.9 g x 76 kg
  assert.equal(item(run('food/day/macro-calculator', facts({ goal: '1' })), 'Calories a day'), '1,739 kcal');                          // 0.5 kg x 7,700 / 7 = 550 less
  assert.match(item(run('food/day/protein-intake-calculator', facts({ aim: '65', protein: 'muscle' })), /^Protein to aim/), /^124 g/); // 1.9 g x 65 kg = 123.5
  assert.match(item(run('food/day/macro-calculator', facts({ aim: '65', protein: 'muscle' })), 'Protein'), /^124 g/);
  // The food log starts with the same target.
  const p = find('food/log/calorie-counter'); assert.equal(Core.defaults(Core.ownInputs(p.part, p.tab, app, facts()), facts()).goal, '2289');
  // 10 x 50 + 6.25 x 150 - 5 x 45 - 161 = 1,051.5; x 1.2 = 1,262; less 275 = 987
  const small = { sex: 'female', age: '45', height: '150', weight: '50', activity: 'sedentary' };
  assert.equal(item(run('food/day/macro-calculator', facts({ ...small, goal: '2' })), 'Take care'), 'Below the usual safe minimum of 1,200');
  refuses(() => run('food/day/macro-calculator', facts({ ...small, goal: '1' })), /fewer than 800 kcal/);
  refuses(() => run('food/day/macro-calculator', facts({ height: '170', weight: '45', goal: '1' })), /already below the healthy range/);
  assert.ok(run('food/day/macro-calculator', facts({ height: '170', weight: '45', goal: '5' })));
});

test('my facts start the other tools', () => {
  assert.equal(item(run('water/day/water-intake-calculator'), 'Daily water'), '2.5 litres');                         // 33 ml x 76 kg
  assert.equal(T.awake({ wake: '07:00', bed: '23:00' }), 16); assert.equal(T.awake({ wake: '09:30', bed: '01:00' }), 15.5); assert.equal(T.awake({ wake: '', bed: 'x' }), 16);
  assert.equal(item(run('move/steps/steps-to-distance-converter'), 'Distance'), '7.12 km');                                            // 10,000 x 0.414 x 1.72 m
  assert.equal(item(run('move/pulse/heart-rate-zone-calculator'), 'Maximum heart rate'), '184 bpm');                                   // 208 - 0.7 x 35
  assert.equal(item(run('water/ramadan/ramadan-hydration-planner'), 'Glasses'), '10 × 250 ml = 2.50 L');            // the same 2.5 litres
});

test('a dose by weight never starts with my own weight', () => {
  const p = find('medicine/dose/dosage-by-weight-calculator'), v = Core.defaults(Core.ownInputs(p.part, p.tab, app, facts()), facts());
  for (const k of ['weight', 'mgPerKg', 'dosesPerDay', 'strengthMg', 'strengthMl', 'maxSingle', 'maxDaily']) assert.equal(v[k], '', k);
  assert.match(p.tab.about, /doctor or pharmacist/);
});

test('logs: newest first on the page, oldest first for the sums, and errors name the row as shown', () => {
  const day = ago(3), rows = [{ date: day, time: '', sys: '120', dia: '78', pulse: '' }, { date: day, time: '', sys: '150', dia: '95', pulse: '' }];
  const r = run('readings/pressure/blood-pressure-log', blank({ pressure: rows }));
  assert.deepEqual(r.plot.rows.map(x => x[1]), ['150', '120']); // entered first, drawn first
  assert.match(r.items[0].value, /^135\/87 /);                  // (150 + 120) / 2 and (95 + 78) / 2 = 86.5
  refuses(() => run('readings/pressure/blood-pressure-log', blank({ pressure: [rows[0], { date: day, sys: '80', dia: '120' }, rows[1]] })), /^Row 2:/);
  refuses(() => run('readings/pressure/blood-pressure-log', blank({ pressure: [{ date: day, sys: '', dia: '' }, rows[0], { date: day, sys: '900', dia: '80' }] })), /row 3 systolic/i);
  // A row just added holds only today's date, and changes nothing.
  assert.match(run('readings/pressure/blood-pressure-log', blank({ pressure: [{ date: ago(0), time: '08:00', sys: '', dia: '', pulse: '' }, ...rows] })).items[0].label, /2 readings/);
  refuses(() => run('food/log/calorie-counter', blank({ food: [{ date: day, food: 'para', qty: '1', kcal: '' }] })), /Type the kcal for “para”/);
  assert.equal(run('food/log/calorie-counter', blank({ food: [{ date: day, food: 'Rotis', qty: '3', kcal: '' }] })).items[0].value, '360 kcal');
});

test('periods: both cards work with the same cycle', () => {
  // 28, 29 and 28 days apart: 28 on average, so 28 days after the last one, and ovulation 14 days before that.
  const long = n => L.longDate(L.parseDate(ago(n), 'day'));
  assert.equal(item(run('cycle/cycle/period-tracker'), 'Next period expected'), long(17 - 28));
  assert.match(item(run('cycle/cycle/ovulation-calculator'), 'Estimated ovulation'), new RegExp('^' + long(3)));
  assert.equal(T.lastPeriod(facts()), ago(17)); assert.equal(T.lastPeriod({ periods: [{ start: ago(-5) }, { start: ago(40) }, { start: 'x' }] }), ago(40)); // not one in the future
  const p = find('cycle/pregnancy/pregnancy-due-date-calculator'); assert.equal(Core.defaults(Core.ownInputs(p.part, p.tab, app, facts()), facts()).date, ago(17));
  assert.equal(item(run('cycle/pregnancy/pregnancy-due-date-calculator', null, { date: ago(100) }), 'Days to go'), '180'); // 280 - 100
});

test('my child: vaccines and growth from one date of birth', () => {
  const v = run('child/child/vaccination-schedule-child', facts({ childBorn: ago(43), childDone: 'birth' }));
  assert.match(v.items[0].value, /^6 weeks visit was due on .*1 day ago/); assert.deepEqual(v.table.columns, ['Age', 'Due date', 'Vaccines', 'Status']);
  assert.equal(v.table.rows[1][2], 'OPV-1, Pentavalent-1, PCV-1, Rota-1'); assert.equal(v.table.rows.length, 6);
  const g = run('child/child/child-growth-percentile'); assert.match(g.items[0].label, /^Weight-for-age/); assert.match(g.items[0].value, /^8\.6 kg: 53rd percentile/); // WHO: 8.5 kg is the middle for a girl of 10 months
  assert.match(run('child/child/child-growth-percentile', facts({ childKg: '' })).items[0].label, /-for-age/);
});

test('search: questions about health', () => {
  const me = facts(), say = (t, m) => { const a = A.answer(t, m || me); return a && a.value; };
  assert.equal(say("bmi 72 kg 5'8"), '24.1: Overweight'); assert.equal(say('bmi 72 172'), '24.3: Overweight'); assert.equal(say('72 kg 172 cm', facts({ asian: false })), '24.3: Healthy'); assert.equal(say('bmi'), '25.7: Overweight');
  assert.equal(say('10000 steps'), '7.12 km'); assert.equal(say('10k steps'), '7.12 km');
  assert.equal(say('walk 30 min', facts({ weight: '70' })), '129 kcal');              // 3.5 MET x 3.5 x 70 / 200 x 30 = 128.6
  assert.equal(say('cricket 1 hour 30 min', facts({ weight: '70' })), '529 kcal');    // 4.8 x 3.5 x 70 / 200 x 90 = 529.2
  assert.equal(say('2 paratha'), '520 kcal'); assert.equal(say('calories in 3 rotis'), '360 kcal'); assert.equal(say('calories in banana'), '105 kcal');
  assert.equal(say('bp 135/88'), 'Stage 1 hypertension'); assert.equal(say('118/76'), 'Normal'); assert.equal(say('190/125'), 'Hypertensive crisis'); assert.match(A.answer('bp 190/100', me).extra, /emergency care now/); assert.doesNotMatch(A.answer('bp 180/100', me).extra, /emergency/);
  assert.equal(say('sugar 140 fasting'), '7.8 mmol/L'); assert.equal(say('sugar 7.8 mmol'), '141 mg/dL'); assert.match(A.answer('sugar 60', me).extra, /^Low/); assert.match(A.answer('sugar 150 after meal', me).extra, /2 hours after/);
  assert.equal(say('10 km in 55 min'), '5:30 per km'); assert.equal(say('5k in 25 min'), '5:00 per km'); assert.equal(say('80 kg x 5'), '92.5 kg once');
  assert.equal(say('due date 2026-11-01').slice(0, 25), 'Due Sunday, 8 August 2027'.slice(0, 25)); // 280 days later
  assert.equal(say("5'8"), '172.7 cm'); assert.equal(say('172 cm'), '5 ft 8 in'); assert.equal(say('154 lb'), '69.9 kg'); assert.equal(say('12*8'), '96'); assert.equal(say('200/2'), '100');
  for (const t of ['', 'pregnancy', '30 min', '100', 'sugar 5000', '500 ml', 'steps', '9 abc', 'bmi 9999 kg 1 cm', 'x'.repeat(300)]) assert.equal(A.answer(t, me), null, t);
  assert.equal(A.minutes('1:30:00'), 90); assert.equal(A.minutes('25:30'), 25.5); assert.equal(A.date('1 Foo 2026'), null);
});

test('tools are found by what people call them, in Urdu words too', () => {
  const first = q => (Core.search(T.tools, q)[0] || {}).path;
  const want = { bmi: 'body', motapa: 'body', bp: 'readings', diabetes: 'readings/sugar', neend: 'sleep', pani: 'water', roza: 'water/ramadan', dawa: 'medicine', hamal: 'cycle', pregnancy: 'cycle/pregnancy', bacha: 'child', teeka: 'child/child', hiit: 'workout', breathing: 'sleep/breathe', eye: 'breaks', cricket: 'move/burn', roti: 'food/log' };
  for (const q of Object.keys(want)) assert.ok(String(first(q)).startsWith(want[q].split('/')[0]), `${q}: ${first(q)}`);
});
