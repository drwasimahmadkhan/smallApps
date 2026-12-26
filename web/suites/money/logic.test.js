const test = require('node:test');
const assert = require('node:assert/strict');
const T = require('./tools.js');
const A = require('./answer.js');
const Core = require('../../shared/suite-core.js');
const app = slug => require('../../apps/' + slug + '/logic.js');
const example = () => { const me = {}; Object.keys(T.PROFILE).forEach(k => { me[k] = Core.defaultOf(T.PROFILE[k]); }); return Core.plain(Object.keys(T.PROFILE).map(k => ({ ...T.PROFILE[k], id: k })), me); };
const blank = () => { const me = {}; Object.keys(T.PROFILE).forEach(k => { me[k] = Core.defaultOf({ ...T.PROFILE[k], value: T.PROFILE[k].blank }); }); return me; };
const parts = [];
for (const tool of T.tools) for (const tab of tool.tabs) for (const part of tab.parts) parts.push({ tool, tab, part, name: `${tool.id}/${tab.id}/${Core.partKey(part)}` });
const find = name => { const p = parts.find(x => x.name === name); assert.ok(p, name); return p; };
/** The part's result with the example facts (or `me`), as the page works it out. */
function run(name, shared, own, me) {
  const p = find(name), facts = me || example(), list = Core.sharedInputs(p.tab, app), s = Core.defaults(list, facts);
  list.forEach(i => { if (i.me) s[i.id] = facts[i.me]; });
  Object.assign(s, shared);
  const inputs = Core.ownInputs(p.part, p.tab, app, facts), o = Core.defaults(inputs, facts);
  inputs.forEach(i => { if (i.me) o[i.id] = facts[i.me]; });
  if (p.tab.check) p.tab.check(Core.plain(list, s), facts);
  return Core.compute(p.part, p.tab, app, s, Object.assign(o, own), facts);
}
const item = (r, label) => { const i = r.items.find(x => (label instanceof RegExp ? label.test(x.label) : x.label === label)); assert.ok(i, `no ${label} in ${r.items.map(x => x.label)}`); return i.value; };
const refuses = (fn, re) => assert.throws(fn, e => e.name === 'InputError' && re.test(e.message));

test('every Finance app is here, or in the Calculator & Converter suite', () => {
  const here = new Set(Core.appsOf(T.tools)), there = new Set(Core.appsOf(require('../calculator-converter/tools.js').tools));
  const all = require('../../../catalog/ideas.json').ideas.filter(i => i.platform === 'web' && i.category === 'Finance').map(i => i.slug);
  assert.equal(all.length, 50);
  assert.deepEqual(all.filter(s => !here.has(s) && !there.has(s)), []);
  assert.deepEqual([...here].filter(s => there.has(s)), [], 'no app is in both suites');
  // The search box sends people to the other suite for the rest: every such link must open a real page there.
  const other = require('../calculator-converter/tools.js').tools;
  for (const a of T.ALSO) {
    const [file, path] = a.href.split('#/'), [id, tab] = path.split('/'), tool = other.find(t => t.id === id);
    assert.equal(file, '../calculator-converter/index.html');
    assert.ok(tool && (!tab || tool.tabs.some(t => t.id === tab)), a.href);
  }
});

test('every part gives an answer for the example, and says what to enter when nothing is', () => {
  for (const p of parts) assert.ok(run(p.name).items.length > 0, p.name);
  for (const p of parts) {
    try { run(p.name, null, null, blank()); } catch (e) { assert.equal(e.name, 'InputError', `${p.name}: ${e.stack}`); assert.ok(e.message.length < 200); }
  }
  refuses(() => run('budget/budget/left', null, null, blank()), /Type the money that comes in each month/);
  refuses(() => run('wealth/own/zakat-calculator', null, null, blank()), /Type what you have and what you owe/);
  refuses(() => run('debts/plan/snowball', null, null, blank()), /No debts are entered/);
});

test('the month: income less costs and loan payments', () => {
  // 150,000 - needs 90,000 - wants 15,000 - loans 7,500 + 15,000 + 7,500 = 15,000
  const r = run('budget/budget/left');
  assert.equal(item(r, 'Left each month'), 'Rs 15,000'); assert.equal(item(r, 'Needs'), 'Rs 90,000'); assert.equal(item(r, 'Loan payments'), 'Rs 30,000'); assert.equal(item(r, 'In a year'), 'Rs 180,000');
  assert.deepEqual(r.table.rows[0], ['Rent', '35,000', '420,000', '23.3%']);
  const short = run('budget/budget/left', { income: '1 lakh' });
  assert.equal(item(short, 'Short each month'), 'Rs 35,000'); assert.match(short.note, /More goes out than comes in/);
  // A debt already paid off no longer costs anything a month.
  assert.equal(T.pays({ owe: [{ balance: '0', pay: '5000' }, { balance: '10', pay: '2,000' }] }), 2000);
  // 50% of 150,000 for needs, 30% for wants; 45,000 is left for savings and loans against 30,000 planned.
  const plan = run('budget/budget/budget-planner-50-30-20');
  assert.equal(item(plan, /^Needs at most/), '75,000'); assert.equal(item(plan, /^Wants at most/), '45,000'); assert.equal(plan.items[0].value, 'Ahead by 15,000');
  // Needs and loans, 120,000 a month, for 6 months; 300,000 in the bank covers 2.5.
  const fund = run('budget/budget/emergency-fund-calculator');
  assert.match(item(fund, 'Target fund'), /^720,000\.00/); assert.equal(item(fund, 'Your savings cover'), '2.5 months');
  refuses(() => run('budget/budget/left', { costs: [{ name: 'Rent', amount: 'lots', kind: 'need' }] }), /amount of Rent/);
});

test('zakat and net worth come from the same list', () => {
  // Cash 300,000 + shares 100,000 + gold 2 x 390,000 = 1,180,000, less 30,000 due this month = 1,150,000; 2.5% = 28,750. House and car do not count.
  const z = run('wealth/own/zakat-calculator');
  assert.equal(item(z, 'Zakat due'), '28,750.00'); assert.equal(item(z, 'Net zakatable wealth'), '1,150,000.00');
  // House 12,000,000 + car 2,500,000 + 1,180,000 = 15,680,000, less 595,000 owed.
  assert.equal(item(run('wealth/own/net-worth-calculator'), 'Net worth'), '15,085,000.00');
  // Below the nisab: 52.5 tola x 4,700 = 246,750.
  const poor = { own: [{ name: 'Cash', amount: '200,000', kind: 'cash' }], owe: [], gold: '', silver: '' };
  assert.equal(item(run('wealth/own/zakat-calculator', poor), 'Zakat due'), '0.00');
  assert.equal(item(run('wealth/own/zakat-calculator', { ...poor, own: [{ name: 'Goods', amount: '3 lakh', kind: 'business' }, { name: 'Lent', amount: '100000', kind: 'lent' }] }), 'Zakat due'), '10,000.00'); // 2.5% of 400,000
  refuses(() => run('wealth/own/net-worth-calculator', { gold: '2', goldRate: '' }), /Type the gold price per tola/);
  const owe = [{ balance: '100,000', pay: '20,000' }, { balance: '5,000', pay: '9,000' }, { balance: '1,000,000', pay: '10,000' }, { balance: '', pay: '500' }];
  assert.equal(T.zakatDebt(owe, 'month'), 35000);   // 20,000 + 5,000 + 10,000
  assert.equal(T.zakatDebt(owe, 'year'), 225000);   // 100,000 + 5,000 + 120,000
  assert.equal(T.zakatDebt(owe, 'all'), 1105000); assert.equal(T.zakatDebt(owe, 'none'), 0);
});

test('debts: both methods use the same list, and highest interest first costs no more', () => {
  const a = run('debts/plan/snowball'), b = run('debts/plan/avalanche'), n = r => Number(item(r, 'Total interest').replace(/\D/g, ''));
  assert.ok(n(b) <= n(a)); assert.ok(!a.items.some(i => /instead/.test(i.label)));
  // One debt of 60,000 without interest at 10,000 + 10,000 a month is gone in 3 months.
  const one = run('debts/plan/snowball', { owe: [{ name: 'Friend', balance: '60,000', rate: '', pay: '10,000' }], extra: '10,000', start: '2027-01-01' });
  assert.equal(item(one, 'Debt-free by'), 'March 2027');
});

test('one loan: reducing, flat, and paying early agree with sums done by hand', () => {
  // 120,000 at 12% for 12 months: 1% a month on what is left gives 10,661.85; flat is (120,000 + 14,400) / 12 = 11,200.
  const loan = { amount: '1.2 lakh', rate: '12', tenure: '12', unit: 'months' };
  assert.equal(item(run('loan/loan/reducing', loan), /^Monthly inst/), '10,661.85');
  assert.equal(item(run('loan/loan/flat', loan), /^Monthly inst/), '11,200.00');
  // Paying all of it back at once saves all the interest: 12 x 10,661.85 - 120,000 = 7,942.2.
  const early = Number(item(run('loan/loan/prepayment-savings-calculator', loan, { lump: '119,999' }), 'Interest saved').replace(/,/g, ''));
  assert.ok(Math.abs(early - 7942) < 2, String(early));
  refuses(() => run('loan/loan/reducing', { ...loan, amount: '' }), /valid number for the loan amount/i);
  refuses(() => run('loan/loan/reducing', { ...loan, tenure: '0' }), /time/);
});

test('tax uses one table of slabs everywhere: tax year 2027', () => {
  assert.equal(item(run('salary/tax/income-tax-estimator-pakistan'), 'Tax per month'), 'Rs 6,000'); // 1.8m: 6,000 + 11% of 600,000
  assert.equal(item(run('salary/tax/income-tax-estimator-pakistan', { salary: '5 lakh' }), 'Tax for the year'), 'Rs 1,104,000'); // 6m: 976,000 + 32% of 400,000
  // The payslip starts with the same slabs, and follows when they are edited.
  assert.match(item(run('salary/payslip/salary-breakdown-calculator'), 'Income tax per month'), /^Rs 6,000 /);
  const me = { ...example(), slabs: [{ over: '0', rate: '10' }] };
  assert.match(item(run('salary/payslip/salary-breakdown-calculator', null, null, me), 'Income tax per month'), /^Rs 15,000 /); // 10% of 150,000
  assert.deepEqual(T.slabsUpTo([{ over: '0', rate: '0' }, { over: '600,000', rate: '1' }, { over: '', rate: '' }]), [{ upTo: '600,000', rate: '0' }, { upTo: '', rate: '1' }]);
  assert.equal(item(run('salary/tax/pay-raise-calculator'), 'New monthly salary'), '172,500.00'); // 15% more
});

test('facts entered once start other tools too, and can be changed there', () => {
  const p = find('home/afford/mortgage-affordability-calculator'), v = Core.defaults(Core.ownInputs(p.part, p.tab, app, example()), example());
  assert.equal(v.income, '150000'); assert.equal(v.debts, '30000');
  const empty = Core.defaults(Core.ownInputs(p.part, p.tab, app, blank()), blank());
  assert.equal(empty.income, '400,000'); // nothing entered: the app's own example
  const r = find('goals/retirement/retirement-corpus-planner');
  assert.equal(Core.defaults(Core.ownInputs(r.part, r.tab, app, example()), example()).expense, '105000');
});

test('profit on a sale and on each item sold', () => {
  // 2,000,000 to 2,600,000 in 4 years: the 4th root of 1.3 is 1.0678.
  assert.equal(item(run('invest/sold/cagr-calculator'), 'CAGR'), '6.78%');
  refuses(() => run('invest/sold/cagr-calculator', { to: '' }), /Choose both dates/);
  // Cost 700, price 1,200: 500 each, so 350,000 of fixed costs need 700 sales.
  assert.equal(item(run('trade/price/profit-margin-calculator'), 'Profit'), '500.00'); assert.equal(item(run('trade/price/break-even-calculator'), 'Break-even units'), '700');
});

test('a hidden field never matters', () => {
  for (const p of parts.filter(x => x.part.when)) {
    const inputs = Core.ownInputs(p.part, p.tab, app, example());
    for (const c of inputs.filter(i => i.type === 'select' && i.options.length < 8)) for (const o of c.options) {
      const own = { ...Core.defaults(inputs, example()), [c.id]: o.value }, hidden = inputs.filter(i => !Core.shown(p.part, i.id, own));
      if (!hidden.length) continue;
      assert.deepEqual(run(p.name, null, { [c.id]: o.value }).items, app(p.part.app).spec.compute(Object.assign(Core.defaults(app(p.part.app).spec.inputs), own)).items, `${p.name} ${c.id}=${o.value}`);
    }
  }
});

test('search: questions about money', () => {
  const say = (t, me) => { const a = A.answer(t, me || example()); return a && a.value; };
  assert.equal(say('loan 1.2 lakh 12% 12 months'), 'Rs 10,661.85 a month'); assert.equal(say('emi 120000 at 12% for 1 year'), 'Rs 10,661.85 a month');
  assert.equal(say('zakat on 10 lakh'), 'Rs 25,000'); assert.equal(say('zakat 1 lakh'), 'None due');
  assert.equal(say('tax on 2 lakh salary'), 'Rs 13,000 a month');      // 2.4m: 116,000 + 20% of 200,000 = 156,000
  assert.equal(say('tax on salary of 24 lakh a year'), 'Rs 13,000 a month');
  assert.equal(say('save 6 lakh in 2 years'), 'Rs 25,000 a month');
  assert.equal(say('1 lakh at 12% for 1 year'), 'Rs 112,682.50');      // 1.01 to the 12th
  assert.equal(say('100 usd to pkr'), '28,000.00 PKR'); assert.equal(say('100 usd to pkr', { ...example(), rates: 'USD = 300' }), '30,000.00 PKR');
  assert.equal(say('1.5 crore'), 'Rs 15,000,000'); assert.equal(say('1500000'), '15 lakh'); assert.equal(say('15% of 2 lakh'), '30,000'); assert.equal(say('2500 + 10%'), '2,750');
  for (const t of ['', 'committee', 'loan 5 lakh', '5 years', 'gst 18% 1000', '100 abc to pkr', '2026', 'zakat', '10 lakh zzz']) assert.equal(A.answer(t, example()), null, t);
  assert.equal(A.answer('zakat on 10 lakh', example()).go.params, undefined, 'a question never changes what a person entered');
});

test('tools are found by what people call them, in Urdu words too', () => {
  const first = q => (Core.search(T.tools, q)[0] || {}).path;
  assert.equal(first('zakat'), 'wealth/own'); assert.equal(first('committee'), 'goals/committee'); assert.equal(first('kameti'), 'goals/committee'); assert.equal(first('emi'), 'loan'); assert.equal(first('qarz'), 'debts');
  assert.equal(first('shadi'), 'goals/wedding'); assert.equal(first('bijli'), 'bills/electricity'); assert.equal(first('freelance'), 'trade/freelance'); assert.equal(first('dollar'), 'share/currency'); assert.equal(first('payslip'), 'salary/payslip');
});

test('amounts in words', () => {
  const read = Core.readAmount;
  assert.equal(read('10 lakh'), '1000000'); assert.equal(read('1 crore 25 lakh'), '12500000'); assert.equal(read('2.5 Lac'), '250000'); assert.equal(read('50k'), '50000'); assert.equal(read('Rs 5,000'), '5,000'); assert.equal(read('1 lakh 5,000'), '105000');
  for (const t of ['5 lakh 2 crore', 'abc', 'lakh', '12%', '1,50,000', '', '3 lakh 9 lakh']) assert.equal(read(t), t);
  assert.equal(read(undefined), undefined); assert.equal(read(5), 5);
  assert.equal(Core.inWords(1334666.8), '13.35 lakh'); assert.equal(Core.inWords(9999600), '1 crore'); assert.equal(Core.inWords(99999), ''); assert.equal(Core.inWords(-2.5e7), '−2.5 crore'); assert.equal(Core.inWords(NaN), '');
});
