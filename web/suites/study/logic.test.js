const test = require('node:test');
const assert = require('node:assert/strict');
const T = require('./tools.js');
const A = require('./answer.js');
const Core = require('../../shared/suite-core.js');
const app = slug => require('../../apps/' + slug + '/logic.js');
const facts = more => { const me = {}; Object.keys(T.PROFILE).forEach(k => { me[k] = Core.defaultOf(T.PROFILE[k]); }); return Object.assign(me, more); };
const parts = [];
for (const tool of T.tools) for (const tab of tool.tabs) for (const part of tab.parts) parts.push({ tool, tab, part, name: `${tool.id}/${tab.id}/${Core.partKey(part)}` });
const find = name => { const p = parts.find(x => x.name === name); assert.ok(p, name); return p; };
/** The part's result as the page works it out, with what is typed once in `me`. */
function run(name, shared, own, more) {
  const p = find(name), me = facts(more), list = Core.sharedInputs(p.tab, app), s = Core.defaults(list, me);
  list.forEach(i => { if (i.me) s[i.id] = me[i.me]; });
  Object.assign(s, shared);
  const inputs = Core.ownInputs(p.part, p.tab, app, me), o = Core.defaults(inputs, me);
  inputs.forEach(i => { if (i.me) o[i.id] = me[i.me]; });
  if (p.tab.check) p.tab.check(Core.plain(list, s), me);
  return Core.compute(p.part, p.tab, app, s, Object.assign(o, own), me);
}
const item = (r, label) => { const i = r.items.find(x => (label instanceof RegExp ? label.test(x.label) : x.label === label)); assert.ok(i, `no ${label} in ${r.items.map(x => x.label)}`); return i.value; };
const refuses = (fn, re) => assert.throws(fn, e => e.name === 'InputError' && re.test(e.message));
const MERGED = ('gpa-calculator cgpa-calculator percentage-to-cgpa-converter marks-percentage-calculator flashcards multiplication-table-generator math-practice-generator ' +
  'quadratic-equation-solver unit-circle-reference periodic-table prime-number-checker statistics-calculator probability-calculator matrix-calculator equation-balancer-chemistry ' +
  'molar-mass-calculator physics-formula-solver exam-countdown-planner study-timetable-maker quiz-maker vocabulary-builder spelling-practice times-table-quiz typing-tutor ' +
  'significant-figures-calculator scientific-notation-converter grade-curve-calculator attendance-percentage-calculator islamic-inheritance-calculator hijri-date-converter').split(' ');

test('the 30 study apps are here, each once, in 11 tools, and in no other suite', () => {
  const here = Core.appsOf(T.tools), others = new Set(['money', 'health', 'text-writing', 'calculator-converter'].flatMap(id => Core.appsOf(require(`../${id}/tools.js`).tools)));
  const study = new Set(require('../../../catalog/ideas.json').ideas.filter(i => i.platform === 'web' && i.category === 'Education & Study').map(i => i.slug));
  assert.equal(here.length, 30); assert.deepEqual([...here].sort(), [...MERGED].sort());
  assert.deepEqual(here.filter(s => !study.has(s)), []);
  assert.deepEqual(here.filter(s => others.has(s)), []);
  assert.equal(T.tools.length, 11);
  for (const t of T.tools) assert.ok(T.GROUPS.includes(t.group), t.id);
});

test('every option of every app can still be set: each input is asked for or comes from a shared box', () => {
  for (const p of parts) {
    assert.equal(p.part.fix, undefined, p.name); assert.equal(p.part.hide, undefined, p.name);
    const me = facts(), asked = new Set(Core.ownInputs(p.part, p.tab, app, me).map(i => i.id));
    const given = Object.keys(p.part.from ? p.part.from(Core.defaults(Core.sharedInputs(p.tab, app), me), {}, me) : {});
    for (const i of app(p.part.app).spec.inputs) assert.ok(asked.has(i.id) || given.includes(i.id), `${p.name}: ${i.id}`);
  }
});

test('every part gives an answer for its example, and the same answer as its single app', () => {
  for (const p of parts) {
    const r = run(p.name);
    assert.ok(r.items.length > 0, p.name);
    if (p.part.from) continue;
    // What the person types once is handed over under the app's own name; with that, the app gives the very same result.
    const own = {}, me = facts();
    Core.ownInputs(p.part, p.tab, app, me).forEach(i => { if (i.me) own[i.id] = me[i.me]; });
    assert.deepEqual(r, app(p.part.app).spec.compute(Object.assign(Core.defaults(app(p.part.app).spec.inputs), own)), p.name);
  }
});

test('results match sums worked out by hand', () => {
  assert.equal(item(run('marks/marks/marks-percentage-calculator', null, { obtained: '935', total: '1100' }), 'Percentage'), '85.00%'); // 935 / 1100 = 0.85
  // A 4 × 3 + B+ 3.33 × 4 + A- 3.67 × 2 = 32.66 points over 9 credit hours = 3.63
  assert.equal(item(run('gpa/gpa/gpa-calculator'), 'Semester GPA'), '3.63');
  // 26 of 40 is 65%; (26 + 16) / (40 + 16) = 75% exactly
  const att = run('marks/attendance/attendance-percentage-calculator', null, { held: '40', attended: '26' });
  assert.equal(item(att, 'Current attendance'), '65.00% (26 of 40)'); assert.equal(item(att, /^Attend in a row/), '16 classes (then 75.00%)');
  assert.equal(item(run('solve/quadratic/quadratic-equation-solver', null, { a: '1', b: '-3', c: '2' }), 'Roots'), '1 and 2'); // (x − 1)(x − 2)
  assert.equal(item(run('stats/probability/probability-calculator', null, { n: '10', r: '3' }), /^Combinations/), '120'); // 10 × 9 × 8 / 6
  assert.equal(item(run('chemistry/molar/molar-mass-calculator', null, { formula: 'H2SO4', amount: '' }), 'Molar mass'), '98.072 g/mol'); // 2 × 1.008 + 32.06 + 4 × 15.999
  // Wife 1/8, father 1/6, mother 1/6, two daughters 2/3 = 27/24: shares are cut to 27 parts, the wife's 3 of 2,700,000 is 300,000
  const inh = run('islamic/inheritance/islamic-inheritance-calculator');
  assert.equal(item(inh, 'Divide the estate into'), '27 equal parts'); assert.equal(inh.table.rows[0][6], 'Rs 300,000.00');
  assert.equal(item(run('islamic/hijri/hijri-date-converter', null, { dir: 'h2g', hd: '1', hm: '9', hy: '1448' }), 'Gregorian date'), 'Monday, 8 February 2027');
});

test('the CGPA scale is set once for the CGPA and the conversion', () => {
  const more = { scale: '5' };
  assert.equal(item(run('gpa/cgpa/cgpa-calculator', null, null, more), 'CGPA'), '3.18 / 5.0'); // 159.1 points / 50 credit hours
  assert.equal(item(run('gpa/convert/percentage-to-cgpa-converter', null, null, more), 'Percentage'), '64.00%'); // 3.2 / 5 × 100
  assert.equal(item(run('gpa/convert/percentage-to-cgpa-converter', null, { direction: 'p2c', value: '85' }, more), 'CGPA'), '4.25 / 5');
});

test('the tables being learned are typed once for the table and the quiz', () => {
  const more = { tables: '3, 4' };
  assert.match(run('tables/table/multiplication-table-generator', null, null, more).text, /^Table of 3\n[\s\S]*Table of 4\n/);
  const quiz = run('tables/quiz/times-table-quiz', null, null, more);
  assert.ok(quiz.text.split('\n').every(l => /^\s*\d+\) [34] × \d+ = ____$/.test(l)), quiz.text);
  refuses(() => run('tables/quiz/times-table-quiz', null, null, { tables: '25' }), /Tables must be from 1 to 20/);
});

test('a class\'s marks are typed once: curved, and summed up', () => {
  const marks = 'Ali, 45\nSara, 62\nBilal, 38\nHina, 71\nUsman, 55';
  assert.equal(item(run('marks/class/statistics-calculator', { marks }), 'Mean (average)'), '54.2'); // 271 / 5
  assert.equal(item(run('marks/class/statistics-calculator', { marks }), 'Median'), '55');
  assert.equal(item(run('marks/class/grade-curve-calculator', { marks }), 'Old class average'), '54.2 / 100 (54.2%)');
  assert.equal(item(run('marks/class/statistics-calculator', { marks: '40 50 60' }), 'Mean (average)'), '50'); // marks without names
  refuses(() => run('marks/class/statistics-calculator', { marks: 'Ali, 45\nSara' }), /Line 2 should be a name and a mark/);
  refuses(() => run('marks/class/grade-curve-calculator', { marks: 'Ali, 145' }), /mark on line 1/);
});

test('bad input gets the app\'s own plain message', () => {
  refuses(() => run('marks/marks/marks-percentage-calculator', null, { obtained: 'abc' }), /marks obtained|number/i);
  refuses(() => run('solve/primes/prime-number-checker', null, { n: '-5' }), /./);
  refuses(() => run('chemistry/molar/molar-mass-calculator', null, { formula: 'Xx2' }), /Xx/);
  refuses(() => run('revise/quiz/quiz-maker', null, { mode: 'take', code: '' }), /QZ1-/);
});

test('the typing lessons time from the first key, though the page works it out a moment later', () => {
  const t = app('typing-tutor'), real = t.clock.now;
  let now = 1000;
  t.clock.now = () => now;
  try {
    t.reset(); run('drills/typing/typing-tutor', null, { typed: '' });
    run('drills/typing/typing-tutor', null, { typed: 'asd' }); // three keys before the page looked
    now = 13000;
    // 10 characters right in 12 seconds: 10 / 5 words / 0.2 minutes = 10 words a minute.
    const r = run('drills/typing/typing-tutor', null, { typed: 'asdf jkl; ' });
    assert.equal(item(r, 'Time'), '12.0 s, timed from your first key'); assert.equal(item(r, 'Words per minute'), '10 net (10 gross)');
    // Pasted text is still not timed, as on the single app.
    run('drills/typing/typing-tutor', null, { typed: '' });
    assert.match(item(run('drills/typing/typing-tutor', null, { typed: 'asdf jkl; asdf' }), 'Time'), /^not timed/);
  } finally { t.clock.now = real; t.reset(); }
});

test('the search box answers short requests from the apps themselves', () => {
  const a = q => A.answer(q, facts());
  assert.equal(a('935/1100').value, '85.00%'); assert.equal(a('935 out of 1100').extra, 'Grade A+');
  assert.deepEqual(a('935/1100').go, { path: 'marks/marks', params: { obtained: '935', total: '1100' } });
  assert.equal(a('attendance 26/40').value, '65.00% (26 of 40)');
  assert.equal(a('3.2 cgpa to percentage').value, '80.00%'); assert.equal(a('85% to cgpa').value, '3.40 / 4');
  assert.equal(A.answer('3.2 cgpa', facts({ scale: '5' })).value, '64.00%'); // the scale typed once
  assert.equal(a('table of 7').value, '7 × 1 = 7 … 7 × 10 = 70');
  assert.equal(a('is 97 prime').value, '97 is prime'); assert.equal(a('factors of 360').extra, 'Prime factors: 2^3 × 3^2 × 5');
  assert.equal(a('x^2 - 3x + 2 = 0').value, '1 and 2'); assert.equal(a('2x² + 3x - 5 = 0').value, '-2.5 and 1'); assert.equal(a('quadratic 1 -3 2').title, 'x² − 3x + 2 = 0');
  assert.deepEqual(A.quadratic('-x^2 + 4 = 0'), ['-1', '0', '4']);
  assert.equal(a('molar mass H2SO4').value, '98.072 g/mol'); assert.equal(a('NaCl molar mass').value, '58.440 g/mol');
  assert.equal(a('balance Fe + O2 -> Fe2O3').value, '4 Fe + 3 O₂ → 2 Fe₂O₃'); assert.equal(a('H2 + O2 = H2O').value, '2 H₂ + O₂ → 2 H₂O'); assert.equal(a('Balance CH4 + O2 -> CO2 + H2O').value, 'CH₄ + 2 O₂ → CO₂ + 2 H₂O');
  assert.equal(a('sin 30').value, '1/2'); assert.equal(a('tan pi/4').value, '1');
  assert.equal(a('mean 2 4 4 5').value, '3.75'); assert.equal(a('10C3').value, '120'); assert.equal(a('npr 10 3').value, '720');
  assert.equal(a('sig figs 0.00450').value, '3'); assert.equal(a('round 3.14159 to 3 sig figs').value, '3.14');
  assert.equal(a('0.000045 in scientific notation').value, '4.5 × 10⁻⁵');
  assert.equal(a('1 ramadan 1448').value, 'Monday, 8 February 2027'); assert.equal(a('9 dhul hijjah 1448').title, '9 Dhu al-Hijjah 1448 AH');
  assert.equal(a('2027-02-08 in hijri').value, '1 Ramadan 1448 AH');
  assert.equal(a('element fe').value, 'Iron'); assert.equal(a('atomic number 8').value, 'Oxygen');
  assert.equal(a('5 of 0').kind, 'problem'); assert.equal(a('element zzz').kind, 'problem');
  for (const q of ['', 'gpa', 'flashcards', 'sin x', '10 march 2027', 'GPA = 3.5', 'x'.repeat(201)]) assert.equal(a(q), null, q);
  // Every page an answer opens is a real tab, and every value it fills is a field there.
  for (const q of ['935/1100', 'attendance 26/40', '3.2 cgpa', '85% to cgpa', 'table of 7', 'is 97 prime', 'x^2 - 3x + 2 = 0', 'molar mass NaCl', 'balance H2 + O2 -> H2O', 'cos 60', 'median 1 2 3', '10C3', 'sig figs 0.5', 'round 2.55 to 2 sf', '45000 in scientific notation', 'today in hijri', '1 ramadan 1448', 'element fe']) {
    const { path, params } = a(q).go, [id, tab] = path.split('/'), t = T.tools.find(x => x.id === id).tabs.find(x => x.id === tab), me = facts();
    const ids = Core.sharedInputs(t, app).map(i => i.id).concat(...t.parts.map(p => Core.ownInputs(p, t, app, me).map(i => i.id)));
    for (const k of Object.keys(params)) assert.ok(ids.includes(k), `${q}: ${k}`);
  }
});

test('tools are found by what people call them', () => {
  const first = q => Core.search(T.tools, q)[0].path;
  assert.equal(first('cgpa'), 'gpa/cgpa'); assert.equal(first('attendance'), 'marks/attendance'); assert.equal(first('periodic table'), 'chemistry/elements');
  assert.equal(first('typing'), 'drills/typing'); assert.equal(first('pahara'), 'tables'); assert.equal(first('faraid'), 'islamic/inheritance');
  assert.equal(first('curve'), 'marks/class'); assert.equal(first('timetable'), 'plan/timetable'); assert.equal(first('worksheet'), 'tables/sums');
});
