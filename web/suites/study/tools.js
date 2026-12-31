// Which tools the Study Desk has, which existing apps each one merges, and what a person types only once (PROFILE).
// See shared/suite-core.js for how a tool is put together.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteTools = factory(root.SmallLib, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, app) {
  'use strict';
  const meta = { id: 'study', name: 'Study Desk', icon: 'desk', tagline: 'Marks, GPA, maths and science helpers, flashcards, quizzes and a study plan in one place',
    description: 'Marks percentage, GPA and CGPA, attendance, times tables, maths and chemistry solvers, flashcards, quizzes, spelling, typing, exam planner and Hijri dates. Works offline; nothing leaves your device.',
    others: [{ name: 'Business Desk', href: '../business/index.html' }, { name: 'Calculator & Converter', href: '../calculator-converter/index.html' }, { name: 'Design Studio', href: '../design-media/index.html' }, { name: 'Developer & Security Toolbox', href: '../dev-security/index.html' }, { name: 'Family Organiser', href: '../family/index.html' }, { name: 'Health Planner', href: '../health/index.html' }, { name: 'Money Planner', href: '../money/index.html' }, { name: 'Planner & Travel', href: '../planner-travel/index.html' }, { name: 'Writing Desk', href: '../text-writing/index.html' }],
    scripts: ['tools.js', 'answer.js', 'screens.js'] };

  const text = x => String(x === undefined || x === null ? '' : x).trim();
  const input = (slug, id) => app(slug).spec.inputs.find(i => i.id === id);

  // ---------- what a person types once ----------
  // Neither is a fact about the person to be cleared with care, so both keep their starting value (blank is the value).
  const PROFILE = {
    scale: Object.assign({}, input('cgpa-calculator', 'scale'), { id: 'scale', me: 'scale', label: 'My CGPA is out of', help: 'Set once: the CGPA and the CGPA to percentage tools both use it.' }),
    tables: Object.assign({}, input('multiplication-table-generator', 'numbers'), { id: 'tables', me: 'tables', label: 'Tables I am learning', value: '7', help: 'Like 7, or 2-5, or 7, 8. The table and the quiz both use it.' })
  };
  Object.keys(PROFILE).forEach(k => { PROFILE[k].blank = PROFILE[k].value; });
  /** An app's own input that shows, and keeps, one of the things typed once. */
  const typedOnce = k => ({ me: k, label: PROFILE[k].label, help: PROFILE[k].help });

  /** A tab with one app. Its answer is often a sheet to work on (questions, a plan), so that is shown first: lead 'text'. */
  const one = (id, name, words, slug, more) => ({ id, name, words, parts: [Object.assign({ app: slug }, more)] });
  const sheet = more => Object.assign({ lead: 'text' }, more);

  // The typing tutor times from the first key typed into an empty box. The page works a result out a moment after the key
  // (so a fast typist is two or three keys in by then); the first key is given to the tutor on its own so its clock starts.
  let lastTyped = '';
  function firstKey(shared, own) {
    const typed = String(own.typed === undefined || own.typed === null ? '' : own.typed).replace(/^ +/, '');
    if (typed && !lastTyped && typed.length <= 3 && !text(own.seconds)) {
      try { app('typing-tutor').spec.compute(Object.assign({}, own, { typed: typed[0], seconds: '' })); } catch (e) { if (e.name !== 'InputError') throw e; }
    }
    lastTyped = typed;
  }

  /** The marks of a class (as the grade curve reads them) as a plain list of numbers for the statistics. */
  function classMarks(s) {
    const total = Number(text(s.total).replace(/,/g, ''));
    return app('grade-curve-calculator').parseMarks(s.marks, total > 0 ? total : 1e9).map(x => x.mark).join(', ');
  }

  const tools = [
    { id: 'marks', name: 'Marks & attendance', icon: 'percent', group: 'Marks & grades', blurb: 'Marks percentage and grade, attendance, and a whole class\'s results', words: 'result card exam score obtained total', tabs: [
      one('marks', 'Marks %', 'marks percentage obtained total grade board matric fsc subject result', 'marks-percentage-calculator'),
      one('attendance', 'Attendance', 'attendance classes attended held bunk miss 75 shortage', 'attendance-percentage-calculator'),
      { id: 'class', name: 'Class results', words: 'teacher class marks curve average mean median grade curve scale moderate', about: 'Type the class\'s marks once: they are curved and summed up together.',
        shared: [{ use: 'grade-curve-calculator/marks', rows: 7 }, { use: 'grade-curve-calculator/total' }], check: s => { classMarks(s); },
        parts: [
          { app: 'grade-curve-calculator', name: 'Curve the marks', from: s => ({ marks: s.marks, total: s.total }), open: 'table' },
          { app: 'statistics-calculator', name: 'Class statistics', from: s => ({ data: classMarks(s) }) }] }] },
    { id: 'gpa', name: 'GPA & CGPA', icon: 'gauge', group: 'Marks & grades', blurb: 'Semester GPA, CGPA and the GPA you need, CGPA to percentage', words: 'grade point average university semester credit hours', tabs: [
      one('gpa', 'Semester GPA', 'gpa semester courses grades credit hours quality points', 'gpa-calculator'),
      one('cgpa', 'CGPA', 'cgpa cumulative semesters target needed', 'cgpa-calculator', { own: { scale: typedOnce('scale') } }),
      one('convert', 'CGPA ↔ percentage', 'cgpa to percentage percent to cgpa convert hec cbse', 'percentage-to-cgpa-converter', { own: { scale: typedOnce('scale') } })] },

    { id: 'tables', name: 'Tables & practice sums', icon: 'table', group: 'Maths', blurb: 'Times tables to print, a timed tables quiz and sum worksheets', words: 'multiplication pahara kids school practice', tabs: [
      one('table', 'Times tables', 'table multiplication times chart print pahara', 'multiplication-table-generator', sheet({ own: { numbers: typedOnce('tables') } })),
      one('quiz', 'Tables quiz', 'times table quiz test timed speed', 'times-table-quiz', sheet({ own: { tables: typedOnce('tables') } })),
      one('sums', 'Sum worksheets', 'worksheet sums addition subtraction multiplication division practice generator', 'math-practice-generator', sheet({}))] },
    { id: 'solve', name: 'Maths solvers', icon: 'maths', group: 'Maths', blurb: 'Quadratic equations, matrices, the unit circle and primes', words: 'algebra solve maths math', tabs: [
      one('quadratic', 'Quadratic', 'quadratic equation roots discriminant vertex x squared', 'quadratic-equation-solver'),
      one('matrix', 'Matrices', 'matrix matrices determinant inverse transpose multiply', 'matrix-calculator'),
      one('trig', 'Unit circle', 'unit circle trigonometry trig sin cos tan angle radians degrees', 'unit-circle-reference'),
      one('primes', 'Primes & factors', 'prime number factors factorise factorization composite', 'prime-number-checker')] },
    { id: 'stats', name: 'Statistics & probability', icon: 'shares', group: 'Maths', blurb: 'Mean, median, mode and spread; combinations and chances', words: 'statistics probability data', tabs: [
      one('stats', 'Statistics', 'mean median mode average standard deviation variance range data', 'statistics-calculator'),
      one('probability', 'Probability', 'probability combinations permutations ncr npr odds chance lottery', 'probability-calculator')] },

    { id: 'chemistry', name: 'Chemistry', icon: 'drop', group: 'Science', blurb: 'The periodic table, molar mass and balancing equations', words: 'chemistry chemical', tabs: [
      one('elements', 'Periodic table', 'periodic table element atomic number symbol electron configuration', 'periodic-table', { open: 'table' }),
      one('molar', 'Molar mass', 'molar mass molecular weight formula moles grams', 'molar-mass-calculator'),
      one('balance', 'Balance an equation', 'balance chemical equation reaction coefficients', 'equation-balancer-chemistry')] },
    { id: 'physics', name: 'Physics & measurement', icon: 'bolt', group: 'Science', blurb: 'Physics formulas, significant figures and scientific notation', words: 'physics science numbers', tabs: [
      one('formulas', 'Physics formulas', 'physics formula speed acceleration force energy work power momentum', 'physics-formula-solver'),
      one('sigfigs', 'Significant figures', 'significant figures sig figs round', 'significant-figures-calculator'),
      one('notation', 'Scientific notation', 'scientific notation standard form e notation engineering powers of ten', 'scientific-notation-converter')] },

    { id: 'revise', name: 'Flashcards & quizzes', icon: 'diary', group: 'Revise & practise', blurb: 'Flashcards that come back when due, quizzes to share, new words', words: 'revise revision learn memorise test', tabs: [
      one('cards', 'Flashcards', 'flashcards cards spaced repetition revise memorise deck', 'flashcards', sheet({})),
      one('quiz', 'Quiz maker', 'quiz maker mcq multiple choice questions test share code', 'quiz-maker', sheet({})),
      one('words', 'Vocabulary', 'vocabulary words meaning english new words', 'vocabulary-builder', sheet({}))] },
    { id: 'drills', name: 'Spelling & typing', icon: 'pen', group: 'Revise & practise', blurb: 'Spelling tests read aloud, and typing lessons', words: 'practise practice drill', tabs: [
      one('spelling', 'Spelling test', 'spelling test dictation words read aloud', 'spelling-practice', sheet({})),
      one('typing', 'Typing lessons', 'typing tutor lessons touch typing keyboard home row', 'typing-tutor', sheet({ check: firstKey }))] },

    { id: 'plan', name: 'Exam & study planner', icon: 'calendar', group: 'Plans & Islamic studies', blurb: 'Days to each exam with a study plan, and a weekly timetable', words: 'plan schedule exam study', tabs: [
      one('exams', 'Exam countdown', 'exam countdown days left date sheet study plan revision', 'exam-countdown-planner', sheet({})),
      one('timetable', 'Timetable', 'timetable weekly schedule study sessions subjects', 'study-timetable-maker', sheet({}))] },
    { id: 'islamic', name: 'Islamic studies', icon: 'moon', group: 'Plans & Islamic studies', blurb: 'Hijri dates, and the shares of an inheritance', words: 'islam islamiat', tabs: [
      one('hijri', 'Hijri dates', 'hijri islamic date calendar ramadan eid moon chand', 'hijri-date-converter'),
      one('inheritance', 'Inheritance shares', 'inheritance wirasat faraid shares estate heirs will wasiyyah', 'islamic-inheritance-calculator', { open: 'table' })] }
  ];
  const GROUPS = ['Marks & grades', 'Maths', 'Science', 'Revise & practise', 'Plans & Islamic studies'];
  const EXAMPLES = ['935/1100', '3.2 cgpa to percentage', 'table of 7', 'x^2 - 3x + 2 = 0', 'is 97 prime', 'molar mass H2SO4', 'sin 30', 'today in hijri'];
  const CALC = '../calculator-converter/index.html#/', WRITE = '../text-writing/index.html#/';
  const ALSO = [['Scientific calculator', 'calculator sum scientific', CALC + 'calculator', 'In Calculator & Converter'], ['Convert units', 'converter units length mass', CALC + 'convert', 'In Calculator & Converter'],
    ['Typing speed test', 'typing speed test wpm', WRITE + 'speak/typing', 'In Writing Desk'], ['Word counter', 'essay word count counter', WRITE + 'count', 'In Writing Desk']]
    .map(([name, words, href, note]) => ({ name, words, href, note }));
  return { meta, tools, GROUPS, EXAMPLES, ALSO, PROFILE, classMarks };
});
