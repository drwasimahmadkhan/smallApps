// The first page of the Study Desk: the figures a student comes back for, once they are their own. Starts the page.
(function () {
  'use strict';
  const T = window.SuiteTools, { el, start } = window.SuiteUI;
  const get = (r, re) => (r.items.find(i => re.test(i.label)) || { value: '' }).value;
  // Each tile shows its figure once the tool it comes from has been changed from its example (kept as v:<path>).
  const TILES = [
    { path: 'plan/exams', part: 'exam-countdown-planner', name: 'Next exam', todo: 'Add your exams', value: r => r.items[0].value.split(' (')[0], small: r => (/\((.*)\)$/.exec(r.items[0].label) || ['', ''])[1] },
    { path: 'revise/cards', part: 'flashcards', name: 'Flashcards today', todo: 'Make your cards', value: r => r.items[0].value.split(' (')[0], small: r => (/\((.*)\)$/.exec(r.items[0].value) || ['', ''])[1] },
    { path: 'gpa/cgpa', part: 'cgpa-calculator', name: 'CGPA', todo: 'Add your semesters', value: r => r.items[0].value, small: r => get(r, /^Total credit hours/) + ' credit hours' },
    { path: 'marks/attendance', part: 'attendance-percentage-calculator', name: 'Attendance', todo: 'Enter your classes', value: r => r.items[0].value.split(' (')[0], small: r => get(r, /^Status/) }];
  function top(ctx) {
    return el('section', { 'aria-label': 'Your figures' }, [el('div', { class: 'su-glance' }, TILES.map(t => {
      const r = ctx.store.get('v:' + t.path) ? ctx.resultOf(t.path, t.part).result : null;
      return el('a', { href: ctx.href(t.path), class: r ? null : 'su-todo' }, [el('span', { text: t.name }), el('strong', { text: r ? t.value(r) : t.todo }), r && t.small(r) ? el('small', { text: t.small(r) }) : null]);
    }))]);
  }

  // The tables quiz asks to be worked out again every second while its clock runs, as on its own page (SmallRuntime.run).
  // Here that is the same as an edit of its answer box, so the clock and "Time's up" show without a key being pressed.
  if (!window.SmallRuntime) window.SmallRuntime = { run() {
    const label = [...document.querySelectorAll('.su-label')].find(l => l.firstChild.textContent === 'Answers (one per line, in order)' && !l.closest('[hidden]'));
    const box = label && document.getElementById(label.htmlFor);
    if (box && location.hash.indexOf('#/tables/quiz') === 0) box.dispatchEvent(new Event('input', { bubbles: true }));
  } };

  const short = { marks: 'Marks', gpa: 'GPA', revise: 'Revise', plan: 'Planner' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, profile: T.PROFILE, also: T.ALSO, answer: window.SuiteAnswer.answer, screens: {}, top, bar: ['marks', 'gpa', 'revise', 'plan'],
    hint: 'Type 935/1100, 3.2 cgpa, is 97 prime, or a tool', none: 'Nothing found. Try 935/1100, 85% to cgpa, table of 7, molar mass NaCl, or a word like flashcards.' });
})();
