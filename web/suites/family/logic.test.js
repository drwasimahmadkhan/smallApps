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
/** The single app's own result for its defaults with `v` over them. */
const alone = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
const item = (r, label) => { const i = r.items.find(x => (label instanceof RegExp ? label.test(x.label) : x.label === label)); assert.ok(i, `no ${label} in ${r.items.map(x => x.label)}`); return i.value; };
const refuses = (fn, re) => assert.throws(fn, e => e.name === 'InputError' && re.test(e.message));
const SLUGS = ['family-expense-tracker', 'kids-reward-chart', 'baby-name-finder', 'recipe-box', 'home-inventory', 'plant-watering-schedule', 'utility-meter-log', 'rent-receipt-generator',
  'tenant-rent-tracker', 'event-planner', 'birthday-reminder-list', 'gift-ideas-tracker', 'family-tree-builder', 'emergency-contacts-card', 'maintenance-log', 'pet-care-tracker',
  'car-service-reminder', 'laundry-symbol-guide', 'moving-checklist', 'school-fee-planner', 'tuition-fee-tracker', 'electricity-load-planner', 'water-usage-calculator', 'guest-list-manager', 'secret-gift-exchange'];

test('all 25 Home & Family apps are here, once, in 11 tools, and in no other suite', () => {
  const here = Core.appsOf(T.tools), others = new Set(['money', 'health', 'text-writing', 'calculator-converter'].flatMap(id => Core.appsOf(require(`../${id}/tools.js`).tools)));
  const all = require('../../../catalog/ideas.json').ideas.filter(i => i.platform === 'web' && i.category === 'Home & Family').map(i => i.slug);
  assert.deepEqual(here.slice().sort(), SLUGS.slice().sort()); assert.deepEqual(all.slice().sort(), SLUGS.slice().sort());
  assert.equal(parts.length, 25); assert.equal(T.tools.flatMap(t => t.tabs).length, 24); // the event planner and the guest list share one tab
  assert.deepEqual(here.filter(s => others.has(s)), []);
  assert.equal(T.tools.length, 11);
});

test('every option of every app can still be set: each input is asked for or comes from a shared box', () => {
  for (const p of parts) {
    assert.equal(p.part.fix, undefined, p.name); assert.equal(p.part.hide, undefined, p.name); assert.equal(p.part.when, undefined, p.name);
    const me = facts(), asked = new Set(Core.ownInputs(p.part, p.tab, app, me).map(i => i.id));
    const given = Object.keys(p.part.from ? p.part.from(Core.defaults(Core.sharedInputs(p.tab, app), me), {}, me) : {});
    for (const i of app(p.part.app).spec.inputs) assert.ok(asked.has(i.id) || given.includes(i.id), `${p.name}: ${i.id}`);
    for (const i of Core.ownInputs(p.part, p.tab, app, me).filter(x => x.options)) assert.deepEqual(i.options, app(p.part.app).spec.inputs.find(x => x.id === i.id).options, `${p.name}: every choice of ${i.id}`);
  }
});

test('with nothing changed, every tool gives exactly what its single app gives', () => {
  const fixed = { 'secret-gift-exchange': { seed: '718317' } }; // the app draws a new number each time it opens
  for (const p of parts.filter(x => !x.part.from && !['maintenance-log'].includes(x.part.app))) {
    const own = fixed[p.part.app] || {};
    assert.deepEqual(run(p.name, null, own), alone(p.part.app, own), p.name);
  }
  // The repairs log starts with the car's odometer typed once (45,000 km) instead of its own example of 46,500.
  assert.deepEqual(run('car/repairs/maintenance-log'), alone('maintenance-log', { odos: 'Car: 45000' }));
});

test('hand-checked results', () => {
  const day = { today: '2026-12-31' };
  // 1,500 + 2,500 in December: Rs 4,000, all paid by Ammi.
  const spent = run('spending/expenses/family-expense-tracker', null, { log: [{ date: '2026-12-01', paidBy: 'Ammi', category: 'groceries', amount: '1,500', note: '' }, { date: '2026-12-09', paidBy: 'Ammi', category: 'bills', amount: '2500', note: 'Gas' }], month: '', budget: '' });
  assert.equal(item(spent, /^Spent/), 'Rs 4,000.00');
  // One monthly fee of 10,000 for 12 months: Rs 120,000 a year, Rs 10,000 a month to set aside.
  const fees = run('spending/school/school-fee-planner', null, { fees: [{ child: 'Ali', item: 'Tuition', amount: '10000', often: 'monthly', discount: '0' }] });
  assert.match(item(fees, 'Fees this year'), /^Rs 120,000\b/); assert.equal(item(fees, 'Set aside each month'), 'Rs 10,000');
  // Two receipts of Rs 30,000 from January: Rs 60,000 in all.
  const rent = run('rent/receipt/rent-receipt-generator', null, { rent: '30000', months: '2', first: '2027-01' });
  assert.equal(item(rent, 'Total rent received'), 'Rs 60,000'); assert.match(rent.text, /RENT RECEIPT No\. 2[\s\S]*February 2027/);
  // A 20-litre bucket bath 5 times a day: 100 litres a day.
  assert.match(item(run('bills/water/water-usage-calculator', null, { uses: [{ name: 'Bath', litres: '20', times: '5', per: 'day' }] }), 'Water a day'), /^100(\.0)? litres/);
  // 3,000 W on 230 V: 13.0 A.
  assert.match(item(run('bills/load/electricity-load-planner', null, { list: [{ name: 'Geyser', watts: '3000', qty: '1', kind: 'plain', need: 'must' }] }), /^Everything on at once/), /^3\.00 kW \(13\.0 A\)/);
  // A plant watered every 7 days, last on 24 December: next on 31 December, that is today.
  assert.match(item(run('care/plants/plant-watering-schedule', null, Object.assign({ plants: [{ name: 'Rose', every: '7', last: '2026-12-24' }] }, day)), 'Water today'), /^Rose\b/);
  // 100 g twice a day from a 3 kg bag: 200 g a day, 15 days.
  assert.equal(item(run('care/pets/pet-care-tracker', null, day), 'One bag lasts'), '15 days');
  // Born 1990-12-25: next birthday 2027-12-25, aged 37.
  const b = run('dates/birthdays/birthday-reminder-list', null, Object.assign({ people: [{ name: 'Ali', born: '1990-12-25' }] }, day));
  assert.deepEqual(b.table.rows[0].slice(0, 2).concat(b.table.rows[0][4]), ['Ali', '2027-12-25', '37']);
});

test('one guest list feeds the event plan and the headcount', () => {
  // The example: Khan 2+2 yes, Ahmed 4+1 maybe, Sana and Imran 2 yes, Dr. Rizvi 2 no reply, Chaudhry 5+3 yes, Office 6 not coming.
  const plan = run('events/plan/event-planner', null, { today: '2026-12-31' }), heads = run('events/plan/guest-list-manager');
  assert.equal(item(plan, 'Guests'), '14 coming, 5 maybe, 2 no reply, 6 not coming');
  assert.equal(item(plan, 'Plan food for'), '19 to 21 people');                       // 14 + 5, and the 2 who have not replied
  assert.match(item(heads, 'Confirmed coming'), /^14 \(/);
  assert.equal(item(plan, "Ayesha's birthday party"), '10 days to go (Sunday, 10 January 2027)');
  const guests = [{ name: 'Mamu', group: '', adults: '', kids: '3', rsvp: 'pending', diet: '' }, { name: 'Phupho', group: '', adults: '2', kids: '', rsvp: 'yes', diet: 'veg' }];
  assert.deepEqual(T.toPlanner(guests), [{ who: 'Mamu', count: '3', rsvp: 'waiting' }, { who: 'Phupho', count: '2', rsvp: 'yes' }]);
  assert.equal(item(run('events/plan/event-planner', { name: 'Walima', guests }, { today: '2026-12-31' }), 'Guests'), '2 coming, 0 maybe, 3 no reply, 0 not coming');
  assert.match(item(run('events/plan/guest-list-manager', { guests }), 'Invited'), /^5 people in 2 parties/);
  // A figure that is not a number is said plainly by both cards.
  const bad = { guests: [{ name: 'Mamu', group: '', adults: 'two', kids: '0', rsvp: 'yes', diet: '' }] };
  refuses(() => run('events/plan/event-planner', bad), /Mamu/); refuses(() => run('events/plan/guest-list-manager', bad), /adults for Mamu/);
  refuses(() => run('events/plan/guest-list-manager', { guests: [] }), /^Add at least one guest or family\.$/);
});

test('the car odometer is typed once for Car service and the Repairs log', () => {
  assert.equal(item(run('car/service/car-service-reminder', null, null, { odo: '47000' }), 'Odometer now'), '47,000 km');
  const p = find('car/repairs/maintenance-log'), odos = Core.ownInputs(p.part, p.tab, app, facts({ odo: '47000' })).find(i => i.id === 'odos');
  assert.equal(Core.defaultOf(odos, facts({ odo: '47000' })), 'Car: 47000');
  refuses(() => run('car/repairs/maintenance-log', null, null, { odo: '39000' }), /odometer for Car .*lower than the reading logged/); // the last oil change was at 40,000
  assert.equal(Core.defaultOf(odos, facts({ odo: '' })), 'Car: 46,500'); // nothing typed: the app's own example
});

test('bad input gets a plain message, never a crash, in every tool', () => {
  for (const p of parts) {
    const me = facts(), inputs = Core.ownInputs(p.part, p.tab, app, me), own = Core.defaults(inputs, me), shared = Core.defaults(Core.sharedInputs(p.tab, app), me);
    const spoil = (list, v) => list.forEach(i => {
      if (i.type === 'number') v[i.id] = 'abc';
      else if (i.type === 'date') v[i.id] = '31/31/2026';
      else if (i.type === 'rows') v[i.id] = (v[i.id] || []).map(r => { const c = Object.assign({}, r); i.columns.forEach(k => { if (k.type === 'number') c[k.id] = '-x'; }); return c; });
    });
    spoil(inputs, own); spoil(Core.sharedInputs(p.tab, app), shared);
    try { Core.compute(p.part, p.tab, app, shared, own, me); } catch (e) { assert.equal(e.name, 'InputError', `${p.name}: ${e.message}`); assert.ok(e.message.length < 200, p.name); }
  }
});

test('the search box answers short requests from the apps themselves', () => {
  const a = q => A.answer(q);
  assert.equal(a('girl names meaning light').value, alone('baby-name-finder', { q: 'light', gender: 'g' }).items[1].label + ': halo of light around the moon');
  assert.deepEqual(a('girl names meaning light').go, { path: 'kids/names', params: { q: 'light', gender: 'g' } });
  assert.match(a('baby names starting with z').title, /^Names starting with Z: \d+ found$/);
  assert.equal(a('names xyzq').value, 'None found');
  assert.equal(a('iron 2 dots').value, 'Iron on medium, up to 150 °C (300 °F). For polyester, wool and silk.');
  assert.equal(a('laundry two dots').go.path, 'kitchen/laundry');
  assert.equal(A.birthday('25/12/1990'), '1990-12-25'); assert.equal(A.birthday('25 dec 1990'), '1990-12-25'); assert.equal(A.birthday('December 25'), '12-25'); assert.equal(A.birthday('xyz'), null);
  assert.match(a('birthday 1990-12-25').extra, /^\w+day, \d{4}-12-25, turns \d+$/); assert.equal(a('birthday 1990-12-25').go, null); // copied: no row is added to my list
  const draw = a('secret santa Ali, Sara, Bilal, Hina');
  assert.equal(draw.value.split(', ').length, 4); assert.deepEqual(draw.go, { path: 'dates/exchange', params: { people: 'Ali\nSara\nBilal\nHina', apart: '' } });
  assert.equal(a('secret santa Ali and Sara').kind, 'problem');
  assert.equal(a('rent receipt 45000').value, 'Rs 45,000 (Rupees Forty-Five Thousand Only)'); assert.equal(a('receipt 45k').value, 'Rs 45,000 (Rupees Forty-Five Thousand Only)');
  assert.equal(a('3000 watts in amps').value, '13.0 A'); assert.equal(a('1.5 kw to amps').value, '6.5 A');
  assert.deepEqual(a('recipe karahi').go, { path: 'kitchen/recipes', params: { search: 'karahi' } }); // my own recipes are searched on the page
  assert.deepEqual(a('cook with eggs, tomatoes').go, { path: 'kitchen/recipes', params: { have: 'eggs, tomatoes' } });
  for (const q of ['', 'rent', 'birthday xyz', 'x'.repeat(201)]) assert.equal(a(q), null, q);
  // Every page an answer opens is a real tab, and every value it fills is a field there.
  for (const q of T.EXAMPLES.concat('recipe karahi', 'cook with eggs', 'baby names starting with z')) {
    const r = a(q); assert.ok(r && r.kind === 'text', q);
    if (!r.go) continue;
    const { path, params } = r.go, [id, tab] = path.split('/'), t = T.tools.find(x => x.id === id).tabs.find(x => x.id === tab), me = facts();
    const ids = Core.sharedInputs(t, app).map(i => i.id).concat(...t.parts.map(p => Core.ownInputs(p, t, app, me).map(i => i.id)));
    for (const k of Object.keys(params || {})) assert.ok(ids.includes(k), `${q}: ${k}`);
  }
});

test('tools are found by what people call them', () => {
  const first = q => Core.search(T.tools, q)[0].path;
  assert.equal(first('chores'), 'kids'); assert.equal(first('wedding'), 'events'); assert.equal(first('secret santa'), 'dates/exchange');
  assert.equal(first('tenant'), 'rent/tenants'); assert.equal(first('oil change'), 'car/service'); assert.equal(first('inverter'), 'bills/load');
  assert.equal(first('laundry'), 'kitchen/laundry'); assert.equal(first('shajra'), 'people/tree'); assert.equal(first('tuition'), 'spending/tutors');
  assert.equal(first('blood group'), 'people/emergency'); assert.equal(first('moving'), 'things/moving'); assert.equal(first('dog'), 'care/pets');
});
