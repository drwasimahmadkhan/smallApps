// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const page = require('../../tests/suite-page.js')(__dirname);
const { HTML, boot, $, $$, wait, goTo, put, labelled, card, stored, key } = page;
const main = (w, name) => card(w, name).querySelector('.su-main strong').textContent;
const button = (w, re) => $$(w, 'button').find(b => re.test(b.textContent));

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs.map(x => t.id + '/' + x.id)).join()").split(',');
  assert.ok(paths.length > 35);
  await page.everyPage(w, paths);
  w.close();
});

test('from the first visit to my own figures: enter once, used everywhere, kept on this device', async () => {
  const w = await boot();
  assert.match($(w, '.su-banner').textContent, /once/); assert.equal($(w, '.su-glance'), null);
  button(w, /Start with my month/).click(); await wait(20);
  assert.equal(w.location.hash, '#/budget/budget');
  const income = labelled(w, 'Money that comes in each month');
  assert.equal(income.value, ''); assert.equal($(w, '.su-banner'), null);
  assert.match($(w, '.su-problem:not([hidden])').textContent, /Type the money that comes in/);
  assert.equal($(w, '.su-rows tbody input').value, 'Rent'); // usual costs stay as a reminder, without amounts
  put(w, income, '2 lakh'); put(w, $$(w, '.su-rows tbody .su-num input')[0], '50,000'); await wait(120);
  assert.equal(main(w, 'What is left'), 'Rs 150,000');
  assert.equal(income.closest('.su-field').querySelector('.su-words').textContent, '200,000');
  assert.equal(stored(w).me.income, '2 lakh');
  // Another tool starts with the same income, and the first page shows how things stand.
  await goTo(w, '#/home/afford'); assert.equal(labelled(w, 'Income of the household each month').value, '200000');
  await goTo(w, '#/');
  assert.equal($(w, '.su-glance strong').textContent, 'Rs 150,000');
  assert.match($(w, '.su-glance').textContent, /Enter your debts/);
  w.close();
});

test('debts entered in one tool cost money in the budget and count in the net worth', async () => {
  const me = { income: '100,000', costs: [{ name: 'Rent', amount: '30,000', kind: 'need' }], own: [{ name: 'Bank', amount: '500,000', kind: 'cash' }], owe: [], gold: '', silver: '' };
  const w = await boot('#/debts/plan', { me });
  $(w, '.su-add').click();
  const [name, balance, , pay] = $$(w, '.su-rows tbody input');
  put(w, name, '<img src=x onerror=alert(1)>'); put(w, balance, '1 lakh'); put(w, pay, '20,000'); await wait(120);
  assert.match(main(w, 'Smallest debt first'), /\d{4}$/); assert.equal($(w, 'main img'), null);
  await goTo(w, '#/budget/budget'); assert.equal(main(w, 'What is left'), 'Rs 50,000');   // 100,000 - 30,000 - 20,000
  await goTo(w, '#/wealth/own'); assert.equal(main(w, 'Net worth'), '400,000');
  assert.equal(main(w, 'Zakat'), '12,000');                                              // 2.5% of 500,000 - 20,000 due now
  await goTo(w, '#/'); assert.deepEqual($$(w, '.su-glance strong').slice(0, 3).map(x => x.textContent), ['Rs 50,000', '400,000', '12,000']);
  w.close();
});

test('once I change one figure, examples from other pages are never mixed into mine', async () => {
  const w = await boot('#/budget/budget');
  assert.ok($(w, '.su-banner')); assert.equal(main(w, 'What is left'), 'Rs 15,000');
  assert.equal(labelled(w, 'Saved for this so far').value, '300000');                     // the example bank balance
  put(w, labelled(w, 'Money that comes in each month'), '200,000'); await wait(120);
  assert.equal(main(w, 'What is left'), 'Rs 95,000');                                    // 200,000 - 105,000 of costs on this page; no example loans
  assert.equal(labelled(w, 'Saved for this so far').value, '0'); assert.equal($(w, '.su-banner').hidden, true);
  await goTo(w, '#/debts/plan'); assert.equal($$(w, '.su-rows tbody .su-num input')[0].value, '');
  await goTo(w, '#/'); assert.deepEqual($$(w, '.su-glance strong').map(x => x.textContent), ['Rs 95,000', 'Enter what you have and owe', 'Enter what you have and owe', 'Enter your debts']);
  w.close();
});

test('a price or a rate is not a personal fact: changing it keeps the examples, and is used everywhere', async () => {
  const w = await boot('#/wealth/own');
  put(w, labelled(w, 'Silver price per tola'), '5k'); await wait(120);
  assert.ok(!$(w, '.su-banner').hidden); assert.equal(stored(w).me.own, undefined);
  put(w, $(w, '.su-search'), 'zakat on 2.5 lakh'); assert.equal($(w, '.su-answer strong').textContent, 'None due'); // the nisab is 52.5 x 5,000 = 262,500
  await goTo(w, '#/'); assert.equal($(w, '.su-glance'), null);
  w.close();
});

test('a question in the search box opens its tool but never changes what I entered', async () => {
  const w = await boot('', { me: { salary: '90,000', income: '80,000' } }), s = $(w, '.su-search');
  put(w, s, 'tax on 2 lakh salary'); assert.equal($(w, '.su-answer strong').textContent, 'Rs 13,000 a month');
  key(w, s, 'Enter'); await wait(120);
  assert.equal(w.location.hash, '#/salary/tax'); assert.equal(labelled(w, 'Taxable salary per month').value, '200000'); assert.equal(main(w, 'Income tax'), 'Rs 13,000');
  put(w, labelled(w, 'Bonus this year'), '10'); await wait(120);
  assert.equal(stored(w).me.salary, '90,000');
  await goTo(w, '#/'); await goTo(w, '#/salary/tax'); assert.equal(labelled(w, 'Taxable salary per month').value, '90,000');
  put(w, s, 'loan 10 lakh 12% 5 years'); key(w, s, 'Enter'); await wait(20);
  assert.equal(labelled(w, 'Loan amount').value, '1000000'); assert.equal(main(w, 'Bank loan (reducing balance)'), '22,244');
  put(w, s, '1.5 crore'); assert.equal($(w, '.su-answer strong').textContent, 'Rs 15,000,000'); assert.match($(w, '.su-answer').textContent, /Copy/);
  put(w, s, 'discount'); assert.match($(w, '.su-found').textContent, /In Calculator & Converter/);
  w.close();
});

test('clearing my own figures takes two presses', async () => {
  const w = await boot('#/salary/tax', { me: { salary: '90,000', income: '80,000' } });
  button(w, /^Clear what is entered here$/).click(); assert.equal(stored(w).me.salary, '90,000');
  button(w, /^Press again to clear it$/).click(); await wait(20);
  assert.equal(stored(w).me.salary, ''); assert.equal(stored(w).me.income, '80,000'); // only what this page asks for
  assert.equal(labelled(w, 'Taxable salary per month').value, '');
  w.close();
});

test('charts draw the figures of the table and can be read with the keyboard', async () => {
  const w = await boot('#/grow/plan'), c = card(w, 'What it grows to');
  const svg = c.querySelector('svg.su-plot, .su-plot svg');
  assert.match(svg.getAttribute('aria-label'), /Balance: .* at the end/); assert.equal(c.querySelectorAll('.su-line').length, 2);
  assert.deepEqual([...c.querySelectorAll('.su-legend span')].map(x => x.textContent), ['Balance', 'Paid in']);
  svg.dispatchEvent(new w.Event('focus')); key(w, svg, 'End');
  assert.match(c.querySelector('.su-tip').textContent, /Year 10.*2,319,154.*1,300,000/); // the last row of the table
  key(w, svg, 'Home'); assert.match(c.querySelector('.su-tip').textContent, /Year 1/);
  await goTo(w, '#/loan/loan');
  // 1,000,000 of 1,334,666.80 is 74.9%, and the shares add up to 100.
  assert.equal(card(w, 'Bank loan (reducing balance)').querySelector('.su-split').textContent, '75%25%');
  assert.equal(card(w, 'Same rate, but flat').querySelector('.su-split').textContent.split('%').filter(Boolean).reduce((t, n) => t + Number(n), 0), 100);
  w.close();
});

test('damaged storage does no harm', async () => {
  for (const me of [5, [], { income: 7, costs: 'x', owe: { a: 1 } }, { constructor: 'x', costs: [] }, { costs: [null, 5, {}], owe: [[1]] }, null]) {
    const w = await boot('#/budget/budget', { me }); await goTo(w, '#/wealth/own'); await goTo(w, '#/'); assert.deepEqual(w.problems, [], JSON.stringify(me)); w.close();
  }
});

test('the page allows no outside code and loads each app once', () => {
  assert.match(HTML, /http-equiv="Content-Security-Policy" content="[^"]*script-src 'self'/);
  const src = [...HTML.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(src).size, src.length); assert.ok(src.every(s => !/^(https?:)?\/\//.test(s)));
});
