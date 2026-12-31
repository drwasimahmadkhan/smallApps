// Which tools the Money suite has, which existing apps each one merges, and the facts a person enters only once (PROFILE).
// See shared/suite-core.js for how a tool is put together.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteTools = factory(root.SmallLib, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, app) {
  'use strict';
  const meta = { id: 'money', name: 'Money Planner', icon: 'wallet', words: true, tagline: 'Enter your income, costs and debts once; every plan uses them',
    description: 'Monthly budget, zakat, net worth, a plan to clear debts, loans, savings goals, investments, salary and tax. Works offline; nothing leaves your device.',
    apps: ['scientific-calculator'], others: [{ name: 'Calculator & Converter', href: '../calculator-converter/index.html' }, { name: 'Health Planner', href: '../health/index.html' }, { name: 'Writing Desk', href: '../text-writing/index.html' }, { name: 'Family Organiser', href: '../family/index.html' }, { name: 'Study Desk', href: '../study/index.html' }, { name: 'Business Desk', href: '../business/index.html' }, { name: 'Planner & Travel', href: '../planner-travel/index.html' }, { name: 'Design Studio', href: '../design-media/index.html' }, { name: 'Developer & Security Toolbox', href: '../dev-security/index.html' }],
    scripts: ['../../shared/suite-math.js', 'tools.js', 'answer.js', 'screens.js'] };

  const text = x => String(x === undefined || x === null ? '' : x).trim();
  const number = x => { const n = Number(text(x).replace(/,/g, '')); return text(x) !== '' && Number.isFinite(n) ? n : 0; };
  const sum = (rows, key, keep) => (Array.isArray(rows) ? rows : []).filter(r => !keep || keep(r)).reduce((t, r) => t + number(r[key]), 0);
  const rs = n => (n < 0 ? '−' : '') + 'Rs ' + L.fmt(Math.abs(n), 0);
  const str = n => String(Math.round(n * 100) / 100);
  const nextMonth = () => L.addMonths(L.parseDate(L.todayISO().slice(0, 8) + '01', 'today'), 1).toISOString().slice(0, 10);

  // ---------- what a person enters once ----------
  const COST_KINDS = [{ value: 'need', label: 'Need' }, { value: 'want', label: 'Want' }], OWN_KINDS = [{ value: 'cash', label: 'Cash, bank' }, { value: 'invest', label: 'Investment' }, { value: 'business', label: 'Trade goods' },
    { value: 'lent', label: 'Owed to me' }, { value: 'other', label: 'House, car' }];
  const rows = (id, label, rowName, columns, value, blank, help) => ({ id, me: id, label, type: 'rows', rowName, wide: true, columns, value, blank, help });
  const PROFILE = {
    income: { id: 'income', me: 'income', label: 'Money that comes in each month', type: 'number', value: '150,000', blank: '', wide: true, help: 'What reaches your hand or bank, after tax.' },
    costs: rows('costs', 'What goes out each month', 'cost', [{ id: 'name', label: 'Cost', placeholder: 'Rent' }, { id: 'amount', label: 'Amount', type: 'number' }, { id: 'kind', label: 'Kind', type: 'select', value: 'need', options: COST_KINDS }],
      [['Rent', '35,000', 'need'], ['Groceries', '30,000', 'need'], ['Electricity and gas', '12,000', 'need'], ['School fees', '8,000', 'need'], ['Petrol', '5,000', 'need'], ['Eating out', '7,000', 'want'], ['Shopping', '8,000', 'want']].map(([name, amount, kind]) => ({ name, amount, kind })),
      [['Rent', 'need'], ['Groceries', 'need'], ['Electricity and gas', 'need'], ['School fees', 'need'], ['Petrol', 'need'], ['Eating out', 'want'], ['Shopping', 'want']].map(([name, kind]) => ({ name, amount: '', kind })), 'Leave out loan payments: they come from your debts.'),
    own: rows('own', 'What I have', 'item', [{ id: 'name', label: 'Item', placeholder: 'Bank balance' }, { id: 'amount', label: 'Worth today', type: 'number' }, { id: 'kind', label: 'Kind', type: 'select', value: 'cash', options: OWN_KINDS }],
      [['Bank and cash', '300,000', 'cash'], ['Shares', '100,000', 'invest'], ['House', '12,000,000', 'other'], ['Car', '2,500,000', 'other']].map(([name, amount, kind]) => ({ name, amount, kind })),
      [['Bank and cash', 'cash'], ['Shares', 'invest'], ['House', 'other'], ['Car', 'other']].map(([name, kind]) => ({ name, amount: '', kind })), 'Gold and silver have their own boxes below. A plot or goods bought to sell again are trade goods.'),
    owe: rows('owe', 'What I owe', 'debt', [{ id: 'name', label: 'Debt', placeholder: 'Credit card' }, { id: 'balance', label: 'Still owed', type: 'number' }, { id: 'rate', label: 'Interest (%)', type: 'number' }, { id: 'pay', label: 'Paid a month', type: 'number' }],
      [{ name: 'Credit card', balance: '150,000', rate: '36', pay: '7,500' }, { name: 'Personal loan', balance: '400,000', rate: '22', pay: '15,000' }, { name: 'Phone instalment', balance: '45,000', rate: '0', pay: '7,500' }],
      [{ name: 'Credit card', balance: '', rate: '', pay: '' }], 'No debts? Leave the amounts empty.'),
    gold: { id: 'gold', me: 'gold', label: 'Gold (tola)', type: 'number', value: '2', blank: '' }, goldRate: { id: 'goldRate', me: 'goldRate', label: 'Gold price per tola', type: 'number', value: '390,000', help: 'About the price in late December 2026. Type today\'s.' },
    silver: { id: 'silver', me: 'silver', label: 'Silver (tola)', type: 'number', value: '0', blank: '' }, silverRate: { id: 'silverRate', me: 'silverRate', label: 'Silver price per tola', type: 'number', value: '4,700', help: 'About the price in late December 2026. Type today\'s: it sets the nisab.' },
    salary: { id: 'salary', me: 'salary', label: 'Taxable salary per month', type: 'number', value: '150,000', blank: '', wide: true, help: 'Before tax, without tax-free allowances.' },
    slabs: Object.assign({}, app('income-tax-estimator-pakistan').spec.inputs.find(i => i.id === 'slabs'), { me: 'slabs' }),
    rates: Object.assign({}, app('currency-converter-offline-rates').spec.inputs.find(i => i.id === 'rates'), { me: 'rates' })
  };
  ['slabs', 'rates', 'goldRate', 'silverRate'].forEach(k => { PROFILE[k].blank = PROFILE[k].value; }); // the law and the prices stay when a person clears the examples

  const needs = me => sum(me.costs, 'amount', r => r.kind !== 'want'), wants = me => sum(me.costs, 'amount', r => r.kind === 'want'), pays = me => sum(me.owe, 'pay', r => number(r.balance) > 0);
  const ofKind = (own, kind) => sum(own, 'amount', r => r.kind === kind);
  const orNone = n => (n > 0 ? str(n) : ''); // nothing entered yet: the app's own example is used

  function checkRows(list, keys, what) {
    (list || []).forEach((r, i) => keys.forEach(([k, label]) => { if (text(r[k]) !== '') L.num(r[k], `${label} of ${text(r.name) || what + ' ' + (i + 1)}`, { min: 0, max: 1e13 }); }));
  }
  function checkBudget(s, me) {
    if (text(s.income) === '') L.fail('Type the money that comes in each month.');
    L.num(s.income, 'the money that comes in', { positive: true, max: 1e13 });
    checkRows(s.costs, [['amount', 'the amount']], 'cost'); checkRows(me.owe, [['pay', 'the monthly payment']], 'debt');
  }
  /** Income less costs and loan payments. The rest of the month is drawn as one bar. */
  function leftOver(s, own, me) {
    const inc = number(s.income), n = needs(s), w = wants(s), p = pays(me), left = inc - n - w - p;
    const items = [left >= 0 ? { label: 'Left each month', value: rs(left), highlight: true } : { label: 'Short each month', value: rs(-left), highlight: true },
      { label: 'Needs', value: rs(n) }, { label: 'Wants', value: rs(w) }, { label: 'Loan payments', value: rs(p) }];
    if (left > 0) items.push({ label: 'In a year', value: rs(left * 12) });
    const list = (s.costs || []).filter(r => number(r.amount) > 0).sort((a, b) => number(b.amount) - number(a.amount));
    return { items, bars: [{ label: 'Needs', value: n }, { label: 'Wants', value: w }, { label: 'Loan payments', value: p }, { label: 'Left', value: Math.max(0, left), rest: true }].map(b => Object.assign(b, { display: rs(b.value) })),
      table: list.length ? { caption: 'Biggest costs first', columns: ['Cost', 'A month', 'A year', 'Of your income'], rows: list.map(r => [text(r.name) || 'Cost', L.fmt(number(r.amount), 0), L.fmt(number(r.amount) * 12, 0), L.pct(number(r.amount) / inc * 100, 1)]) } : undefined,
      note: left < 0 ? 'More goes out than comes in. The table shows the biggest costs first.' : p ? 'Loan payments are the monthly payments under Clear my debts.' : '' };
  }
  function checkWealth(s) {
    checkRows(s.own, [['amount', 'the worth']], 'item'); checkRows(s.owe, [['balance', 'the amount owed'], ['pay', 'the monthly payment']], 'debt');
    [['gold', 'gold'], ['goldRate', 'the gold price'], ['silver', 'silver'], ['silverRate', 'the silver price']].forEach(([k, l]) => { if (text(s[k])) L.num(s[k], l, { min: 0, max: 1e12 }); });
    [['gold', 'goldRate'], ['silver', 'silverRate']].forEach(([k, price]) => { if (number(s[k]) && !number(s[price])) L.fail(`Type the ${k} price per tola, so your ${k} can be counted.`); });
    if (!s.own.some(r => number(r.amount)) && !s.owe.some(r => number(r.balance)) && !number(s.gold) && !number(s.silver)) L.fail('Type what you have and what you owe.');
  }
  const assets = s => s.own.filter(r => number(r.amount)).map(r => ({ name: r.name, amount: r.amount })).concat(number(s.gold) * number(s.goldRate) ? [{ name: 'Gold', amount: str(number(s.gold) * number(s.goldRate)) }] : [], number(s.silver) * number(s.silverRate) ? [{ name: 'Silver', amount: str(number(s.silver) * number(s.silverRate)) }] : []);
  /** The part of the debts taken off before zakat: scholars differ, so the person chooses. */
  const zakatDebt = (owe, how) => (owe || []).filter(r => number(r.balance) > 0).reduce((t, r) => t + (how === 'all' ? number(r.balance) : how === 'year' ? Math.min(number(r.balance), number(r.pay) * 12) : how === 'month' ? Math.min(number(r.balance), number(r.pay)) : 0), 0);

  const debtRows = owe => (owe || []).filter(r => number(r.balance) > 0).map(r => ({ name: r.name, balance: r.balance, apr: text(r.rate) || '0', min: text(r.pay) || '0' }));
  function checkDebts(s) {
    checkRows(s.owe, [['balance', 'the amount owed'], ['pay', 'the monthly payment'], ['rate', 'the interest']], 'debt');
    if (!s.owe.some(r => number(r.balance) > 0)) L.fail('No debts are entered. If you have none, well done; otherwise type what is still owed.');
  }
  const drop = re => r => Object.assign(r, { items: r.items.filter(i => !re.test(i.label)) });
  const debtPart = (method, name, note) => ({ id: method, app: 'debt-snowball-planner', name, from: s => ({ debts: debtRows(s.owe), extra: s.extra, start: s.start }), fix: { method }, after: r => Object.assign(drop(/ instead$/)(r), { note }) });

  const inMonths = s => String(Math.round(number(s.tenure) * (s.unit === 'months' ? 1 : 12)));
  const LOAN = [{ use: 'loan-emi-calculator/amount' }, { use: 'loan-emi-calculator/rate', label: 'Interest a year (%)' }, { use: 'loan-emi-calculator/tenure', label: 'For' }, { use: 'loan-emi-calculator/unit', label: 'Years or months' }];
  function checkLoan(s) { L.num(s.amount, 'the loan amount', { positive: true, max: 1e12 }); L.num(s.rate, 'the interest', { min: 0, max: 100 }); L.num(inMonths(s), 'the time', { integer: true, min: 1, max: 600 }); }

  const slabsUpTo = slabs => { const s = slabs.filter(r => text(r.over) || text(r.rate)); return s.map((r, i) => ({ upTo: i + 1 < s.length ? s[i + 1].over : '', rate: r.rate })); };
  const is = (id, ...values) => v => values.includes(String(v[id]));
  const one = (id, name, words, slug, more) => ({ id, name, words, parts: [Object.assign({ app: slug }, more)] });

  const tools = [
    { id: 'budget', name: 'Monthly budget', icon: 'wallet', group: 'My money', blurb: 'What is left each month, and a safety fund', words: 'income expenses spending kharcha save saving 50/30/20', tabs: [
      { id: 'budget', name: 'My month', words: 'budget emergency fund', personal: true, side: true, shared: [PROFILE.income, PROFILE.costs], check: checkBudget, parts: [
        { id: 'left', name: 'What is left', sum: leftOver, split: 'Where the money goes' },
        { app: 'budget-planner-50-30-20', name: 'The 50/30/20 plan', from: s => ({ income: s.income, actualNeeds: str(needs(s)), actualWants: str(wants(s)) }), own: { needs: { label: 'Needs (%)' }, wants: { label: 'Wants (%)' }, savings: { label: 'Savings and debts (%)' } },
          after: r => { r.items.forEach(i => { i.label = i.label.replace(/ \(rent.*| \(eating.*/, ' at most').replace('Left to save', 'Left for savings and loans'); }); return Object.assign(r, { bars: undefined, highlightFirst: true, items: [r.items.find(i => /vs target/.test(i.label)) || r.items[0]].concat(r.items.filter(i => !/vs target/.test(i.label))) }); } },
        { app: 'emergency-fund-calculator', name: 'Safety fund', from: (s, own, me) => ({ essential: str(needs(s) + pays(me)) }), own: { saved: { label: 'Saved for this so far', fromMe: me => str(ofKind(me.own, 'cash')), help: 'Starts as the cash and bank money under Wealth & zakat.' }, months: { label: 'Fill it in how many months' }, job: { label: 'My income is' } },
          check: (s, own, me) => { if (!(needs(s) + pays(me) > 0)) L.fail('Type at least one cost you cannot skip.'); } }] },
      one('statement', 'Bank statement', 'transactions categories analyse csv expenses', 'expense-category-analyzer')] },
    { id: 'wealth', name: 'Wealth & zakat', icon: 'scales', group: 'My money', blurb: 'What you own and owe, and the zakat on it', words: 'net worth nisab assets gold silver property', tabs: [
      { id: 'own', name: 'Zakat & net worth', words: 'zakat nisab net worth assets', personal: true, side: true, shared: [PROFILE.own, PROFILE.owe, PROFILE.gold, PROFILE.goldRate, PROFILE.silver, PROFILE.silverRate], check: checkWealth, parts: [
        { app: 'zakat-calculator', name: 'Zakat', ask: [{ id: 'less', label: 'Take off my debts', type: 'select', value: 'month', options: [{ value: 'month', label: 'Only what is due this month' }, { value: 'year', label: 'Payments of the next 12 months' }, { value: 'all', label: 'Everything I still owe' }, { value: 'none', label: 'Nothing' }], help: 'Scholars differ on long loans. Ask one you trust.' }],
          from: (s, own) => ({ cash: str(ofKind(s.own, 'cash')), business: str(ofKind(s.own, 'business')), receivables: str(ofKind(s.own, 'lent')), investments: str(ofKind(s.own, 'invest')), gold: text(s.gold) || '0', goldRate: text(s.goldRate) || '0', silver: text(s.silver) || '0', silverRate: text(s.silverRate) || '0', debts: str(zakatDebt(s.owe, own.less)) }),
          fix: { goldUnit: 'tola', goldRateUnit: 'tola', silverUnit: 'tola', silverRateUnit: 'tola' }, own: { standard: { help: 'The silver nisab is lower, so it is the careful choice. For zakat taken by banks the government set Rs 503,529 in Ramadan 2026, when silver cost more.' } } },
        { app: 'net-worth-calculator', name: 'Net worth', from: s => ({ assets: assets(s), debts: s.owe.filter(r => number(r.balance)).map(r => ({ name: r.name, amount: r.balance })) }), after: r => Object.assign(r, { bars: undefined }) }] },
      one('gold', 'Gold price', 'tola karat making charges banwai jewellery sona', 'gold-price-calculator', { own: { rate: { fromMe: me => text(me.goldRate), help: 'Starts as the price under Zakat & net worth.' } }, when: { making: v => v.makingBasis !== 'none' } }),
      one('cash', 'Count cash', 'notes coins denomination till drawer in words', 'currency-denomination-counter')] },
    { id: 'debts', name: 'Clear my debts', icon: 'unlink', group: 'My money', blurb: 'The month you will be free, by two methods', words: 'debt free qarz payoff credit card snowball avalanche', tabs: [
      { id: 'plan', name: 'My plan', words: 'snowball avalanche debt payoff', personal: true, side: true, shared: [PROFILE.owe, { id: 'extra', label: 'Extra I can pay each month', type: 'number', value: '10,000' }, { id: 'start', label: 'Starting from', type: 'date', value: nextMonth }], check: checkDebts, parts: [
        debtPart('snowball', 'Smallest debt first', 'Each cleared debt adds its payment to the next one. The first debts are gone soonest, which keeps you going.'),
        debtPart('avalanche', 'Highest interest first', 'Each cleared debt adds its payment to the next one. This usually costs the least interest.')] },
      one('card', 'Credit card', 'card balance minimum payment apr', 'credit-card-payoff-calculator', { chart: { x: 'Month', y: ['Balance'], title: 'Balance still owed' } })] },
    { id: 'bills', name: 'Bills & subscriptions', icon: 'bill', group: 'My money', blurb: 'Which bill is due when, and what to cancel', words: 'reminder due date netflix electricity', tabs: [
      one('calendar', 'Due dates', 'bills calendar reminder', 'bill-reminder-planner', { lead: 'text' }), one('subscriptions', 'Subscriptions', 'netflix youtube gym cancel', 'subscription-cost-auditor'),
      one('electricity', 'Electricity bill', 'units slab wapda k-electric bijli', 'electricity-bill-estimator')] },

    { id: 'loan', name: 'Loan planner', icon: 'bank', group: 'Borrow & buy', blurb: 'The instalment, the true cost and what paying early saves', words: 'emi instalment installment interest markup car home qist', tabs: [
      { id: 'loan', name: 'One loan', words: 'emi instalment flat rate reducing prepay early', shared: LOAN, check: checkLoan, parts: [
        { id: 'reducing', app: 'loan-emi-calculator', name: 'Bank loan (reducing balance)', from: s => ({ amount: s.amount, rate: s.rate, tenure: s.tenure, unit: s.unit }), fix: { rateType: 'reducing' }, split: 'What you pay back', chart: { x: 'Month', y: ['Balance'], title: 'Balance still owed' } },
        { id: 'flat', app: 'loan-emi-calculator', name: 'Same rate, but flat', from: s => ({ amount: s.amount, rate: s.rate, tenure: s.tenure, unit: s.unit }), fix: { rateType: 'flat' }, split: 'What you pay back' },
        { app: 'prepayment-savings-calculator', name: 'Paying some of it early', from: s => ({ balance: s.amount, rate: s.rate, months: inMonths(s) }), own: { lump: { label: 'Paid early in one go' }, extra: { label: 'Extra each month' } }, after: r => Object.assign(r, { bars: undefined }) }] },
      one('compare', 'Compare offers', 'loan offers banks cheapest', 'loan-comparison-tool'), one('car', 'Car loan', 'car lease auto financing', 'car-loan-calculator'),
      one('lease', 'Lease or buy', 'lease ijarah car equipment', 'lease-vs-loan-calculator')] },
    { id: 'home', name: 'Buy a home', icon: 'room', group: 'Borrow & buy', blurb: 'The price you can afford, and whether renting is cheaper', words: 'house property mortgage rent', tabs: [
      one('afford', 'What I can afford', 'mortgage affordability house price', 'mortgage-affordability-calculator', { split: 'How the price is paid', own: { income: { label: 'Income of the household each month', fromMe: me => orNone(number(me.income)), help: 'Starts as the income in your monthly budget.' }, debts: { label: 'Loan payments you already have', fromMe: me => str(pays(me)), help: 'Starts as the payments under Clear my debts.' } } }),
      one('rent', 'Rent or buy', 'rent versus buy', 'rent-vs-buy-comparator', { chart: { x: 'Year', y: ['Cost of renting', 'Cost of buying'], names: { 'Cost of renting': 'Renting', 'Cost of buying': 'Buying' }, title: 'Total cost if you leave after each year' } })] },

    { id: 'goals', name: 'Save for something', icon: 'target', group: 'Save & invest', blurb: 'A goal, a committee, a wedding or retirement', words: 'saving goal target hajj umrah', tabs: [
      one('goal', 'A goal', 'save for hajj umrah phone laptop trip', 'savings-goal-tracker', { chart: { x: 'Month', y: ['Balance'], title: 'Your savings' } }), one('committee', 'Committee', 'bc rosca kameti chit fund', 'committee-rosca-planner'),
      one('wedding', 'Wedding', 'shadi barat walima catering guests', 'wedding-budget-planner'),
      one('retirement', 'Retirement', 'pension old age corpus', 'retirement-corpus-planner', { own: { expense: { label: 'Monthly costs today', fromMe: me => orNone(needs(me) + wants(me)), help: 'Starts as the costs in your monthly budget.' } }, chart: { x: 'Age', y: ['Balance'], title: 'Your savings at each age' } }),
      one('pocket', 'Pocket money', 'children kids allowance', 'pocket-money-planner')] },
    { id: 'grow', name: 'Grow savings', icon: 'grow', group: 'Save & invest', blurb: 'What money becomes, and what it will still buy', words: 'interest profit compound investment certificate', tabs: [
      { id: 'plan', name: 'Over the years', words: 'compound interest inflation double rule of 72', shared: [{ use: 'compound-interest-calculator/principal', label: 'I have now' }, { use: 'compound-interest-calculator/deposit', label: 'I add each month' }, { use: 'compound-interest-calculator/rate', label: 'Return a year (%)' }, { use: 'compound-interest-calculator/years', label: 'For how many years' }], parts: [
        { app: 'compound-interest-calculator', name: 'What it grows to', from: s => ({ principal: s.principal, deposit: s.deposit, rate: s.rate, years: s.years }), chart: { x: 'Year', y: ['Balance', 'Deposited'], names: { Deposited: 'Paid in' }, title: 'Balance and what you paid in' } },
        { app: 'inflation-impact-calculator', name: 'What prices will do', from: s => ({ amount: number(s.principal) > 0 ? s.principal : '100,000', years: s.years }), own: { rate: { label: 'Prices rise a year (%)' } } },
        { app: 'rule-of-72-calculator', name: 'Time to double', from: s => ({ rate: s.rate, amount: number(s.principal) > 0 ? s.principal : '100,000' }) }] },
      one('monthly', 'Raise it every year', 'sip monthly investment step up mutual fund', 'sip-investment-planner', { split: 'Where the money comes from', chart: { x: 'Year', y: ['Value', 'Total invested'], names: { 'Total invested': 'Paid in' }, title: 'Value and what you paid in' } }),
      one('deposit', 'Fixed deposit', 'term deposit certificate behbood national savings profit', 'fixed-deposit-calculator', { when: { freq: v => v.mode !== 'maturity' } }),
      one('simple', 'Simple interest', 'interest', 'simple-interest-calculator', { split: 'Principal and interest', when: { basis: is('unit', 'days') } })] },
    { id: 'invest', name: 'Shares & profit', icon: 'shares', group: 'Save & invest', blurb: 'The return on what you sold, average price and dividends', words: 'stock psx roi investment property sale', tabs: [
      { id: 'sold', name: 'Profit on a sale', words: 'roi cagr return plot property', shared: [{ use: 'roi-calculator/invested', label: 'Bought for' }, { use: 'roi-calculator/returned', label: 'Sold for, or worth now' }, { id: 'from', label: 'Bought on', type: 'date', value: '2022-07-01' }, { id: 'to', label: 'Sold on', type: 'date', value: '2026-07-01' }], parts: [
        { app: 'roi-calculator', name: 'Profit', from: s => ({ invested: s.invested, returned: s.returned, from: s.from, to: s.to }), own: { income: { label: 'Rent or dividends meanwhile' }, costs: { label: 'Fees, tax, repairs' } } },
        { app: 'cagr-calculator', name: 'Growth a year', from: s => ({ start: s.invested, end: s.returned, from: s.from, to: s.to }), fix: { years: '' }, check: s => { if (!text(s.from) || !text(s.to)) L.fail('Choose both dates to see the growth a year.'); } }] },
      one('average', 'Average price', 'share stock average buy down', 'stock-average-calculator'), one('dividends', 'Dividends', 'dividend yield income', 'dividend-yield-calculator')] },

    { id: 'salary', name: 'Salary & tax', icon: 'salary', group: 'Work & trade', blurb: 'Income tax, a raise and your pay by the hour', words: 'income tax fbr payslip take home tankhwah', tabs: [
      { id: 'tax', name: 'My salary', words: 'income tax slabs fbr raise increment hourly', personal: true, shared: [PROFILE.salary], check: s => { if (text(s.salary) === '') L.fail('Type your monthly salary.'); L.num(s.salary, 'the salary', { positive: true, max: 1e10 }); }, parts: [
        { app: 'income-tax-estimator-pakistan', name: 'Income tax', from: s => ({ salary: s.salary }), fix: { period: 'month' }, own: { slabs: { me: 'slabs' }, bonus: { label: 'Bonus this year' } }, hide: ['surcharge', 'surchargeOver'] },
        { app: 'pay-raise-calculator', name: 'After a raise', from: s => ({ salary: s.salary }), fix: { period: 'month' }, own: { value: { label: 'Raise' }, inflation: { label: 'Prices rose this year (%)' } }, labels: v => ({ value: { percent: 'Raise (%)', amount: 'Raise (amount)', new: 'New salary' }[v.mode] }) },
        { app: 'hourly-to-salary-converter', name: 'By the hour', from: s => ({ amount: s.salary }), fix: { from: 'month' } }] },
      one('payslip', 'Payslip', 'gross net allowance deduction provident fund eobi', 'salary-breakdown-calculator', { split: 'Where the gross pay goes', from: (s, own, me) => ({ slabs: slabsUpTo(me.slabs) }), own: { tax: { label: 'Take off income tax (slabs from My salary)' } } })] },
    { id: 'trade', name: 'Pricing & business', icon: 'tag', group: 'Work & trade', blurb: 'Profit on each sale, break-even and what to charge', words: 'shop selling margin markup freelancer', tabs: [
      { id: 'price', name: 'Profit & break-even', words: 'margin markup break even units', shared: [{ use: 'profit-margin-calculator/cost', label: 'One costs me', value: '700' }, { use: 'profit-margin-calculator/price', label: 'I sell it for', value: '1,200' }], parts: [
        { app: 'profit-margin-calculator', name: 'On each sale', from: s => ({ cost: s.cost, price: s.price }), fix: { mode: 'price' }, hide: ['pct'] },
        { app: 'break-even-calculator', name: 'To cover the month', from: s => ({ variable: s.cost, price: s.price }) }] },
      one('set', 'Set a price', 'margin markup selling price', 'profit-margin-calculator', { own: { mode: { value: 'margin' } }, when: { price: is('mode', 'price'), pct: is('mode', 'margin', 'markup') }, labels: v => ({ pct: v.mode === 'markup' ? 'Markup I want (%)' : 'Margin I want (%)' }) }),
      one('freelance', 'Freelance rate', 'hourly rate fiverr upwork', 'freelancer-rate-calculator', { split: 'Where the money goes' }), one('late', 'Late payment', 'invoice fee overdue', 'invoice-late-fee-calculator'),
      one('assets', 'Loss of value', 'depreciation asset machine', 'depreciation-calculator', { when: { wdv: is('method', 'wdv') }, chart: { x: 'Year', y: ['Closing value'], title: 'Value at the end of each year' } })] },
    { id: 'share', name: 'Split & compare', icon: 'people', group: 'Work & trade', blurb: 'Share trip costs, compare packs and change money', words: 'friends trip', tabs: [
      one('split', 'Split costs', 'friends trip share who owes hisab', 'expense-splitter'), one('packs', 'Compare packs', 'price per kg unit cheaper offer', 'price-per-unit-comparator'),
      one('currency', 'Change money', 'currency exchange dollar riyal dirham usd', 'currency-converter-offline-rates', { own: { rates: { me: 'rates' } } })] }
  ];
  const GROUPS = ['My money', 'Borrow & buy', 'Save & invest', 'Work & trade'];
  const EXAMPLES = ['loan 10 lakh 12% 5 years', 'zakat on 10 lakh', 'tax on 2 lakh salary', 'save 5 lakh in 2 years', '1.5 crore', '15% of 80,000'];
  const CALC = '../calculator-converter/index.html#/';
  const ALSO = [['Discount', 'sale off coupon', 'percent/discount'], ['Sales tax (GST)', 'vat gst tax', 'percent/tax'], ['Tip and split a bill', 'restaurant tip bill', 'percent/tip'], ['Trip fuel cost', 'petrol fuel travel trip', 'travel/trip'], ['Convert units', 'converter tola gram marla kg', 'convert'], ['Calculator', 'sum scientific', 'calculator']]
    .map(([name, words, path]) => ({ name, words, href: CALC + path, note: 'In Calculator & Converter' }));
  return { meta, tools, GROUPS, EXAMPLES, ALSO, PROFILE, leftOver, zakatDebt, slabsUpTo, needs, wants, pays };
});
