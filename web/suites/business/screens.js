// The first page of the Business Desk: whose business it is, and four figures from the tools. Starts the page.
(function () {
  'use strict';
  const T = window.SuiteTools, { el, start } = window.SuiteUI;
  const first = (r, re) => (r.items.find(i => re.test(i.label)) || r.items[0]);
  const TILES = [
    { path: 'bills/invoice', part: 'invoice-generator', name: 'Invoice total', of: r => first(r, /^Total due/).value, small: r => 'Due ' + first(r, /^Due date/).value },
    { path: 'stock/stock', part: 'inventory-tracker', name: 'To reorder', of: r => first(r, /^Items to reorder/).value.split(':')[0], small: r => first(r, /^Out of stock/).value === 'None' ? 'Nothing out of stock' : 'Out of stock: ' + first(r, /^Out of stock/).value.replace(/^\d+:\s*/, '') },
    { path: 'money/pl', part: 'profit-and-loss-statement', name: 'Net profit', of: r => first(r, /^Net (profit|loss)/).value.split(' (')[0], small: r => (/\((.+)\)/.exec(first(r, /^Net (profit|loss)/).value) || ['', ''])[1] },
    { path: 'money/cashflow', part: 'cash-flow-forecast', name: 'Cash after 12 months', of: r => r.items[0].value, small: r => 'Runs out: ' + first(r, /^Cash runs out/).value }];
  /** Four tiles, each a link to the tool it comes from. With the example business: an offer to type one's own details. */
  function top(ctx) {
    const offer = ctx.started() ? null : el('div', { class: 'su-banner su-first' }, [el('p', { text: `These documents are for an example business, ${T.PROFILE.company.value}. Type your own details once: the invoice, quotation, receipt, purchase order, letterhead and card use them, and they stay on this device.` }),
      el('button', { type: 'button', class: 'su-btn su-go', text: 'Enter my business details', onclick: () => ctx.startMine('brand/details') })]);
    const tiles = el('div', { class: 'su-glance' }, TILES.map(t => {
      const { result: r, problem } = ctx.resultOf(t.path, t.part);
      return el('a', { href: ctx.href(t.path), class: r ? null : 'su-todo' }, [el('span', { text: t.name }), el('strong', { text: r ? t.of(r) : 'To fill in' }), el('small', { text: r ? t.small(r) : problem })]);
    }));
    return el('section', { 'aria-label': 'Your business at a glance' }, [offer, tiles]);
  }
  const short = { bills: 'Invoice', prices: 'Prices', stock: 'Stock', money: 'Profit' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, profile: T.PROFILE, answer: window.SuiteAnswer.answer, screens: {}, top, bar: ['bills', 'prices', 'stock', 'money'],
    hint: 'Type markup 25% on 800, or a tool', none: 'Nothing found. Try markup 25% on 800, cost 800 price 1000, loan 50 lakh 16% 3 years, or a word like invoice.' });
})();
