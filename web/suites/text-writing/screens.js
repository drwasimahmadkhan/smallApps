// The first page of the Writing Desk: a glance at the text typed once. Starts the page.
(function () {
  'use strict';
  const T = window.SuiteTools, { el, start } = window.SuiteUI;
  const value = (r, re) => (r.items.find(i => re.test(i.label)) || r.items[0]).value;
  const TILES = [
    { path: 'count/counts', part: 'word-counter', name: 'Words', of: r => value(r, /^Words$/), small: r => value(r, /^Characters$/) + ' characters' },
    { path: 'count/counts', part: 'word-counter', name: 'Reading time', of: r => value(r, /^Reading time/), small: r => 'Speaking: ' + value(r, /^Speaking time/) },
    { path: 'analyse/readability', part: 'readability-score', name: 'Reading ease', of: r => r.items[0].value.split(' · ')[0], small: r => r.items[0].value.split(' · ').slice(1).join(' · ') },
    { path: 'social/post', part: 'character-counter-for-social', name: 'On X (Twitter)', of: r => r.items[0].value.split(':')[0], small: r => r.items[0].value.split(': ').slice(1).join(': ') }];
  /** Four tiles about Your text, each a link to the tool it comes from. With the example text: an offer to type one's own. */
  function top(ctx) {
    const tiles = el('div', { class: 'su-glance' }, TILES.map(t => {
      const { result: r } = ctx.resultOf(t.path, t.part);
      return el('a', { href: ctx.href(t.path), class: r ? null : 'su-todo' }, [el('span', { text: t.name }), el('strong', { text: r ? t.of(r) : 'Type your text' }), r ? el('small', { text: t.small(r) }) : null]);
    }));
    const offer = ctx.started() ? null : el('div', { class: 'su-banner su-first' }, [el('p', { text: 'These figures are for an example text. Type or paste yours once: it is counted, checked, cleaned and changed in every tool under Your text, and stays on this device.' }),
      el('button', { type: 'button', class: 'su-btn su-go', text: 'Type my own text', onclick: () => ctx.startMine('count/counts') })]);
    return el('section', { 'aria-label': 'Your text at a glance' }, [offer, tiles]);
  }
  const short = { count: 'Count', clean: 'Clean', change: 'Change', documents: 'Letters' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, profile: T.PROFILE, answer: window.SuiteAnswer.answer, screens: {}, top, bar: ['count', 'clean', 'change', 'documents'],
    hint: 'Type 125000 in words, sos in morse, or a tool', none: 'Nothing found. Try 125000 in words, rot13 hello, uppercase hello, or a word like resume.' });
})();
