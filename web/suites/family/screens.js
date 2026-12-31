// The first page of the Family Organiser: what is coming up, from what is kept in the tools. Starts the page.
(function () {
  'use strict';
  const T = window.SuiteTools, { el, start } = window.SuiteUI;
  const value = (r, re) => (r.items.find(i => re.test(i.label)) || r.items[0]).value;
  const before = (s, sep) => String(s).split(sep)[0], after = (s, sep) => String(s).split(sep).slice(1).join(sep);
  const TILES = [
    { path: 'dates/birthdays', part: 'birthday-reminder-list', name: () => 'Next birthday', of: r => before(value(r, /^Next birthday/), ', '), small: r => after(value(r, /^Next birthday/), ', '), todo: 'Add a birthday' },
    { path: 'events/plan', part: 'event-planner', name: r => r.items[0].label, of: r => before(r.items[0].value, ' ('), small: r => value(r, /^Guests$/), todo: 'Plan an event' },
    { path: 'spending/expenses', part: 'family-expense-tracker', name: r => r.items[0].label, of: r => String(r.items[0].value).replace(/\.00$/, ''), small: r => value(r, /^Biggest category/), todo: 'Add an expense' },
    { path: 'car/service', part: 'car-service-reminder', name: () => 'Car: next due', of: r => before(value(r, /^Next due/), ': '), small: r => after(value(r, /^Next due/), ': '), todo: 'Add a service' }];
  /** Four tiles of what is coming up, each a link to the tool it comes from. */
  function top(ctx) {
    return el('section', { 'aria-label': 'Coming up' }, [el('div', { class: 'su-glance' }, TILES.map(t => {
      const { result: r } = ctx.resultOf(t.path, t.part);
      return el('a', { href: ctx.href(t.path), class: r ? null : 'su-todo' }, [el('span', { text: r ? t.name(r) : t.name({ items: [{ label: 'Event' }] }) }), el('strong', { text: r ? t.of(r) : t.todo }), r ? el('small', { text: t.small(r) }) : null]);
    }))]);
  }
  const short = { spending: 'Spending', events: 'Events', dates: 'Birthdays', bills: 'Bills' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, profile: T.PROFILE, also: T.ALSO, answer: window.SuiteAnswer.answer, screens: {}, top, bar: ['spending', 'events', 'dates', 'bills'],
    hint: 'Type iron 2 dots, names meaning light, or a tool', none: 'Nothing found. Try names meaning light, iron 2 dots, birthday 1990-12-25, or a word like rent.' });
})();
