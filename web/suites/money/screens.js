// The first page of the Money suite: how things stand, from what the person entered once. Starts the page.
(function () {
  'use strict';
  const L = window.SmallLib, Core = window.SuiteCore, T = window.SuiteTools, { el, start } = window.SuiteUI;
  const TILES = [
    { path: 'budget/budget', part: 'left', name: 'Left each month', of: r => r.items[0], todo: 'Enter income and costs' },
    { path: 'wealth/own', part: 'net-worth-calculator', name: 'Net worth', todo: 'Enter what you have and owe', small: r => Core.inWords(Number(r.items[0].value.replace(/[^\d.-]/g, ''))) },
    { path: 'wealth/own', part: 'zakat-calculator', name: 'Zakat this year', todo: 'Enter what you have and owe', small: r => (r.items[3].value === 'Yes' ? '2.5% of what counts' : 'Below the nisab') },
    { path: 'debts/plan', part: 'snowball', name: 'Free of debt by', todo: 'Enter your debts', small: r => r.items.find(i => /^Total interest/.test(i.label)).value + ' interest until then' }];
  /** Four tiles, each a link to where its figure comes from. Before anything is entered: an invitation instead. */
  function top(ctx) {
    if (!ctx.started()) return el('div', { class: 'su-banner su-first' }, [el('p', { text: 'Write your income, costs, savings and debts once. Your budget, zakat, net worth and debt plan are then worked out from them, and stay on this device.' }),
      el('button', { type: 'button', class: 'su-btn su-go', text: 'Start with my month', onclick: () => ctx.startMine('budget/budget') })]);
    return el('section', { 'aria-label': 'How things stand' }, [el('div', { class: 'su-glance' }, TILES.map(t => {
      const { result: r } = ctx.resultOf(t.path, t.part), main = r && r.items[0];
      return el('a', { href: ctx.href(t.path), class: r ? null : 'su-todo' }, [el('span', { text: r && t.part === 'left' ? main.label : t.name }), el('strong', { text: r ? main.value.replace(/\.00$/, '') : t.todo }), r && t.small && t.small(r) ? el('small', { text: t.small(r) }) : null]);
    }))]);
  }
  const short = { budget: 'Budget', wealth: 'Zakat', debts: 'Debts', loan: 'Loan' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, profile: T.PROFILE, also: T.ALSO, answer: window.SuiteAnswer.answer, screens: {}, top, bar: ['budget', 'wealth', 'debts', 'loan'],
    hint: 'Type loan 10 lakh 12% 5 years, or zakat', none: 'Nothing found. Try loan 10 lakh 12% 5 years, zakat on 5 lakh, or a word like committee.' });
})();
