// The first page of Planner & Travel: a glance at today and the next trip. Starts the page.
(function () {
  'use strict';
  const T = window.SuiteTools, { el, start } = window.SuiteUI;
  const find = (r, re) => r.items.find(i => re.test(i.label));
  const value = (r, re) => (find(r, re) || r.items[0]).value;
  /** name, of (the big figure) and small, each from the result; title while there is none. */
  const TILES = [
    { path: 'tasks/todo', part: 'to-do-list', title: 'To-do list', name: () => 'Still to do', of: r => value(r, /^Still to do/), small: r => value(r, /^Overdue/) + ' overdue · ' + value(r, /^Due today/) + ' due today' },
    { path: 'day/plan', part: 'daily-planner', title: 'Day plan', name: r => (find(r, /^Right now/) ? 'Right now' : 'Day plan'),
      of: r => (find(r, /^Right now/) ? value(r, /^Right now/).replace(/\s*\(.*$/, '') : r.items[0].value), small: r => (find(r, /^Right now/) ? find(r, /^Right now/).label.replace(/^Right now\s*/, '').replace(/[()]/g, '') + ' · ' : r.items[0].label + ' · ') + value(r, /^Free time/) + ' free' },
    { path: 'goals/habits', part: 'habit-tracker', title: 'Habits', name: () => 'Habits today', of: r => r.items[0].value.replace(/\s*\(.*$/, ''), small: r => (r.items[1] ? r.items[1].label + ': ' + r.items[1].value.split(' · ')[0] : '') },
    { path: 'timers/countdown', part: 'countdown-timer', title: 'Countdown', name: r => (/passed$/.test(r.items[0].label) ? r.items[0].label : 'Until ' + r.items[0].label.replace(/^Time left to\s*/, '').replace(/^Your trip$/, 'your trip')),
      of: r => r.items[0].value.split(/\s+/).slice(0, 2).join(' ') + (/ ago$/.test(r.items[0].value) ? ' ago' : ''), small: r => value(r, /^When/) }];
  /** Four tiles, each a link to the tool it comes from. */
  function top(ctx) {
    return el('section', { 'aria-label': 'Today at a glance' }, [el('div', { class: 'su-glance' }, TILES.map(t => {
      const { result: r, problem } = ctx.resultOf(t.path, t.part);
      return el('a', { href: ctx.href(t.path), class: r ? null : 'su-todo' }, [el('span', { text: r ? t.name(r) : t.title }), el('strong', { text: r ? t.of(r) : 'Open' }), el('small', { text: r ? t.small(r) : problem })]);
    }))]);
  }
  const short = { tasks: 'To-do', day: 'My day', timers: 'Timers', trip: 'Trip' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, profile: T.PROFILE, answer: window.SuiteAnswer.answer, screens: {}, top, bar: ['tasks', 'day', 'timers', 'trip'],
    hint: 'Type time in dubai, 90 days from today, or a tool', none: 'Nothing found. Try time in london, week number, wake up at 6:30, thank you in arabic, or a word like packing.' });
})();
