// The first page of the Health suite: how things stand, from what the person entered once. Starts the page.
(function () {
  'use strict';
  const T = window.SuiteTools, { el, start } = window.SuiteUI;
  const get = (r, re) => (r.items.find(i => re.test(i.label)) || { value: '' }).value;
  // when: the facts without which the tile asks for them. A tile with `extra` is only shown when it has something to say.
  const TILES = [
    { path: 'body/body', part: 'bmi-calculator', name: 'Weight for my height', when: me => me.weight && me.height, todo: 'Enter height and weight', value: r => 'BMI ' + get(r, /^BMI$/), small: r => get(r, /^Category/) },
    { path: 'food/day', part: 'macro-calculator', name: 'Calories a day', when: me => T.complete(me), todo: 'Enter age, height and weight', value: r => get(r, /^Calories a day/), small: (r, me) => T.PROFILE.goal.options.find(o => o.value === String(me.goal)).label },
    { path: 'water/day', part: 'water-intake-calculator', name: 'Water a day', when: me => me.weight, todo: 'Enter your weight', value: r => get(r, /^Daily water/), small: r => get(r, /^Glasses/).replace('×', 'glasses of') },
    { path: 'readings/pressure', part: 'blood-pressure-log', name: 'Blood pressure', when: me => me.pressure.length, todo: 'Add a reading', value: r => get(r, /^Average \(/).split(' ')[0], small: r => get(r, /^Average \(/).split(': ')[1] + ', on average' },
    { path: 'readings/sugar', part: 'blood-sugar-log', name: 'Blood sugar', extra: true, when: me => me.sugar.length, value: r => get(r, /^Average of/).replace(/ \(.*/, ''), small: r => get(r, /^In target/) + ' in target' },
    { path: 'child/child', part: 'vaccination-schedule-child', name: 'Next vaccines', extra: true, when: me => me.childBorn, value: r => r.items[0].value.replace(/ visit .*?on (?:\w+, )?(.*?) \(.*/, ': $1').replace(/ visit is due today.*/, ': today'), small: (r, me) => me.childName }];
  /** Tiles that link to where each figure comes from. Before anything is entered: an invitation instead. */
  function top(ctx) {
    if (!ctx.started()) return el('div', { class: 'su-banner su-first' }, [el('p', { text: 'Enter your height, weight and age once. Your healthy weight, calories, water, pulse zones and more are then worked out from them, and stay on this device.' }),
      el('button', { type: 'button', class: 'su-btn su-go', text: 'Start with my body', onclick: () => ctx.startMine('body/body') })]);
    const me = ctx.facts();
    return el('section', { 'aria-label': 'How things stand' }, [el('div', { class: 'su-glance' }, TILES.map(t => {
      const r = t.when(me) ? ctx.resultOf(t.path, t.part).result : null;
      if (!r && t.extra) return null;
      const small = r && t.small ? t.small(r, me) : '';
      return el('a', { href: ctx.href(t.path), class: r ? null : 'su-todo' }, [el('span', { text: t.name }), el('strong', { text: r ? t.value(r, me) : t.todo }), small ? el('small', { text: small }) : null]);
    }))]);
  }
  const short = { body: 'Body', food: 'Food', readings: 'Readings', medicine: 'Medicines' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, profile: T.PROFILE, also: T.ALSO, answer: window.SuiteAnswer.answer, screens: {}, top, bar: ['body', 'food', 'readings', 'medicine'],
    hint: 'Type bmi 72 kg 5\'8, or 10000 steps', none: 'Nothing found. Try bmi 72 kg 5\'8, 10000 steps, 2 roti, or a word like pregnancy.' });
})();
