// Which tools Planner & Travel has, which existing apps each one merges, and what a person types only once (PROFILE).
// See shared/suite-core.js for how a tool is put together.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), require('../../shared/suite-core.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteTools = factory(root.SmallLib, root.SuiteCore, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, Core, app) {
  'use strict';
  const meta = { id: 'planner-travel', name: 'Planner & Travel', icon: 'calendar', tagline: 'Plan your day and your trips in one place: to-dos, timers, notes, time zones, packing and travel money',
    description: 'To-do lists, day planner, calendar, timers, world clock, notes, habits, goals, chores, trip budget, itinerary, packing, visa papers, flights and travel money. Works offline; nothing leaves your device.',
    others: [{ name: 'Business Desk', href: '../business/index.html' }, { name: 'Calculator & Converter', href: '../calculator-converter/index.html' }, { name: 'Design Studio', href: '../design-media/index.html' }, { name: 'Developer & Security Toolbox', href: '../dev-security/index.html' }, { name: 'Family Organiser', href: '../family/index.html' }, { name: 'Health Planner', href: '../health/index.html' }, { name: 'Money Planner', href: '../money/index.html' }, { name: 'Study Desk', href: '../study/index.html' }, { name: 'Writing Desk', href: '../text-writing/index.html' }],
    scripts: ['tools.js', 'answer.js', 'screens.js'] };

  const text = x => String(x === undefined || x === null ? '' : x).trim();
  /** The ISO date `n` days after `iso`, or '' when either cannot be read. */
  function addDays(iso, n) {
    const m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(text(iso)), k = Math.round(Number(text(n)));
    if (!m || !Number.isFinite(k)) return '';
    const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3] + k));
    return d.toISOString().slice(0, 10);
  }
  const ahead = n => () => addDays(L.todayISO(), n);

  // ---------- what a person types once: the trip ----------
  // blank is the value: none of these is personal, so they keep their example until changed, and are never cleared by themselves.
  const PROFILE = {
    tripStart: { id: 'tripStart', label: 'First day of the trip', type: 'date', value: ahead(30), help: 'Typed once: the itinerary, budget, hotels, packing and visa papers use it.' },
    tripDays: { id: 'tripDays', label: 'Days', type: 'number', value: '4' },
    travellers: { id: 'travellers', label: 'Travellers', type: 'number', value: '4' }
  };
  Object.keys(PROFILE).forEach(k => { PROFILE[k].me = k; PROFILE[k].blank = PROFILE[k].value; });
  /** The last day of the trip: the first day and one day less than its length. */
  const lastDay = me => (Number(text(me.tripDays)) >= 1 ? addDays(me.tripStart, Number(text(me.tripDays)) - 1) : '');
  const trip = keys => keys.map(k => PROFILE[k]);

  const one = (id, name, words, slug, more, tab) => Object.assign({ id, name, words, parts: [Object.assign({ app: slug }, more)] }, tab);
  /** A tab whose app ticks (a clock, a countdown, a stopwatch): the page shows it again each time the app asks. */
  const ticks = (id, name, words, slug, more) => one(id, name, words, slug, more, { tick: true });
  const is = (id, ...values) => v => values.includes(String(v[id]));
  const zones = slug => app(slug).spec.inputs.find(i => i.id === 'from').options;
  const zoneName = (slug, z) => (zones(slug).find(o => o.value === z) || { label: z }).label.replace(/\s*\(.*$/, '');

  const tools = [
    // ---------- Plan the day ----------
    { id: 'tasks', name: 'To-do lists', icon: 'unlink', group: 'Plan the day', blurb: 'Tasks with due dates, a board, urgent or important, and jobs that repeat', words: 'todo to do tasks list jobs', tabs: [
      one('todo', 'To-do list', 'todo to-do task list due overdue priority done', 'to-do-list', { open: 'table' }),
      one('board', 'Board', 'kanban board columns backlog doing done cards wip', 'kanban-board', { open: 'table' }),
      one('matrix', 'Urgent or important', 'eisenhower matrix urgent important priority quadrant delegate', 'eisenhower-matrix', { open: 'table' }),
      one('repeat', 'Repeating jobs', 'recurring repeat weekly monthly daily routine schedule', 'recurring-task-planner', { open: 'table' })] },
    { id: 'day', name: 'My day', icon: 'calendar', group: 'Plan the day', blurb: 'A plan for today, a month calendar, dates ahead and good times to sleep', words: 'planner schedule date', tabs: [
      ticks('plan', 'Day plan', 'daily planner time blocks schedule today hours free time', 'daily-planner', { open: 'table' }),
      one('calendar', 'Calendar', 'month calendar notes dates events', 'simple-calendar', { open: 'table' }),
      { id: 'dates', name: 'Dates ahead', words: 'add days weeks months business working days week number iso deadline', shared: [{ use: 'add-days-to-date/date', label: 'Date (blank = today)' }], parts: [
        { app: 'add-days-to-date', name: 'Days later or earlier', from: s => ({ date: s.date }), when: { weekend: is('unit', 'business') }, showOptions: true },
        { app: 'week-number-finder', name: 'Week number', from: s => ({ date: s.date }) }] },
      one('sleep', 'Sleep times', 'sleep bedtime wake up cycles alarm', 'sleep-calculator', { open: 'table' })] },
    { id: 'timers', name: 'Timers', icon: 'clock', group: 'Plan the day', blurb: 'Pomodoro, stopwatch with laps, countdown and focus sounds', words: 'timer alarm clock', tabs: [
      { id: 'pomodoro', name: 'Pomodoro', words: 'pomodoro focus study work break 25 minutes', live: { start: 'Start focus', awake: true }, parts: [{ app: 'pomodoro-timer', name: 'Pomodoro', hide: ['running'] }] },
      ticks('stopwatch', 'Stopwatch', 'stopwatch laps lap time running', 'stopwatch-with-laps', { open: 'table' }),
      ticks('countdown', 'Countdown', 'countdown days until event left', 'countdown-timer', { own: {
        event: { fromMe: () => 'Your trip', help: 'Starts as the trip under Trip planner.' }, target: { fromMe: me => (/^\d{4}-\d\d-\d\d$/.test(text(me.tripStart)) ? me.tripStart + 'T00:00' : '') } } }),
      { id: 'sound', name: 'Focus sounds', words: 'white pink brown noise focus sound sleep rain', live: { key: 'play', start: 'Play' }, parts: [{ app: 'focus-sound-generator', name: 'Focus sound', hide: ['play'], after: keepTurning }] }] },
    { id: 'time', name: 'World time', icon: 'globe', group: 'Plan the day', blurb: 'Clocks around the world, a meeting time for every city, flights and jet lag', words: 'time zone zones', tabs: [
      ticks('clock', 'World clock', 'world clock time in city abroad dubai london', 'world-clock', { open: 'table' }),
      one('meet', 'Meeting time', 'time zone meeting planner overlap working hours call', 'time-zone-meeting-planner', { open: 'table' }),
      { id: 'flight', name: 'Flight & jet lag', words: 'flight time arrival landing duration jet lag bedtime', side: true,
        shared: [{ use: 'flight-time-calculator/from', label: 'Flying from' }, { use: 'flight-time-calculator/to', label: 'Flying to' }, { use: 'flight-time-calculator/depDate', label: 'Departure date (local)' }], parts: [
          { app: 'flight-time-calculator', name: 'Flight time', from: s => ({ from: s.from, to: s.to, depDate: s.depDate }), when: { arrDate: is('mode', 'arrival'), arrTime: is('mode', 'arrival'), duration: is('mode', 'duration') }, showOptions: true },
          { app: 'jet-lag-planner', name: 'Jet lag plan', from: s => ({ from: s.from, to: s.to, date: s.depDate }), open: 'table',
            need: s => { const bad = [s.from, s.to].find(z => !zones('jet-lag-planner').some(o => o.value === z)); return bad ? `The jet lag plan has no clock for ${zoneName('flight-time-calculator', bad)}. Pick a city nearby in the same time zone.` : ''; } }] }] },

    // ---------- Notes & goals ----------
    { id: 'notes', name: 'Notes & journal', icon: 'diary', group: 'Notes & goals', blurb: 'Quick notes, a diary and three good things a day', words: 'note write diary', tabs: [
      one('notes', 'Notes', 'notes pad memo search', 'notes-pad', { open: 'table' }),
      one('journal', 'Journal', 'daily journal diary entry streak', 'daily-journal'),
      one('gratitude', 'Gratitude', 'gratitude thankful good things', 'gratitude-journal')] },
    { id: 'lists', name: 'Checklists & links', icon: 'lines', group: 'Notes & goals', blurb: 'Checklists to tick, and your links as bookmarks and a start page', words: 'list check', tabs: [
      one('checklist', 'Checklist', 'checklist tick items sections print', 'checklist-maker', { lead: 'text' }),
      { id: 'links', name: 'Bookmarks', words: 'links start page home page quick links favourites tags', side: true,
        shared: [{ use: 'bookmark-organizer/bookmarks', id: 'links', label: 'Your links', help: 'Typed once for both. The first tag is the group on your start page.' }], parts: [
          { app: 'bookmark-organizer', name: 'Bookmarks', from: s => ({ bookmarks: s.links }), open: 'table' },
          { app: 'password-free-quick-links', name: 'Start page', from: s => ({ links: startLinks(s.links) }) }] }] },
    { id: 'goals', name: 'Habits & goals', icon: 'target', group: 'Notes & goals', blurb: 'Habit streaks, goals with key results, books to read and a weekly review', words: 'habit goal progress', tabs: [
      one('habits', 'Habits', 'habit tracker streak daily', 'habit-tracker'),
      one('okr', 'Goals', 'goal okr objectives key results progress', 'goal-planner-okr', { open: 'table' }),
      one('reading', 'Reading list', 'reading list books pages', 'reading-list-tracker', { open: 'table' }),
      one('review', 'Weekly review', 'weekly review reflect week', 'weekly-review-template', { lead: 'text' })] },
    { id: 'decide', name: 'Decide', icon: 'scales', group: 'Notes & goals', blurb: 'Score your options, or weigh the pros and cons', words: 'decision choose choice compare', tabs: [
      one('matrix', 'Score options', 'decision matrix weighted score criteria compare options', 'decision-matrix', { open: 'table' }),
      one('pros', 'Pros and cons', 'pros cons for against weigh', 'pros-and-cons-list')] },

    // ---------- Work & home ----------
    { id: 'work', name: 'Work hours', icon: 'salary', group: 'Work & home', blurb: 'Time on projects, a timesheet with overtime, shift rotas and what a meeting costs', words: 'work hours office staff', tabs: [
      one('tracker', 'Time tracker', 'time tracker projects hours billable log', 'time-tracker', { open: 'table' }),
      one('timesheet', 'Timesheet', 'timesheet hours overtime pay week', 'timesheet-calculator', { open: 'table' }),
      one('shifts', 'Shift rota', 'shift schedule rota roster staff morning night', 'shift-schedule-planner', { open: 'table' }),
      ticks('meeting', 'Meeting cost', 'meeting cost salary people minutes', 'meeting-cost-calculator')] },
    { id: 'home', name: 'Home & family', icon: 'kitchen', group: 'Work & home', blurb: 'Groceries, a week of meals, chores and who is coming', words: 'family house', tabs: [
      one('grocery', 'Grocery list', 'grocery shopping list sabzi bazaar whatsapp', 'grocery-list', { lead: 'text' }),
      one('meals', 'Meal plan', 'meal planner week menu recipes ingredients', 'meal-planner', { open: 'table' }),
      one('chores', 'Chore chart', 'chores rota cleaning dishes kids', 'chore-chart', { open: 'table' }),
      one('guests', 'Guests', 'rsvp guests invite party wedding headcount', 'event-rsvp-counter', { open: 'table' })] },

    // ---------- Travel ----------
    { id: 'trip', name: 'Trip planner', icon: 'plane', group: 'Travel', blurb: 'Day-by-day plan, budget, hotels, leave around holidays and distances', words: 'trip travel holiday tour', tabs: [
      { id: 'itinerary', name: 'Itinerary', words: 'itinerary plan day by day schedule', side: true, shared: trip(['tripStart', 'tripDays']), parts: [
        { app: 'travel-itinerary-builder', name: 'Itinerary', from: s => ({ start: s.tripStart, days: s.tripDays }), lead: 'text', showOptions: true }] },
      { id: 'budget', name: 'Budget', words: 'trip budget cost per person per day', side: true, shared: trip(['tripStart', 'tripDays', 'travellers']), parts: [
        { app: 'trip-budget-planner', name: 'Trip budget', from: s => ({ start: s.tripStart, days: s.tripDays, people: s.travellers }), showOptions: true }] },
      one('hotels', 'Hotels', 'hotel compare cost nights room tax breakfast', 'hotel-cost-comparator', { open: 'table', own: {
        checkIn: { fromMe: me => me.tripStart, help: 'Starts as the first day of the trip.' }, checkOut: { fromMe: lastDay }, guests: { fromMe: me => me.travellers } } }),
      one('leave', 'Leave & holidays', 'holiday planner leave long weekend public holidays break', 'holiday-planner', { open: 'table' }),
      one('distance', 'Distance', 'distance km miles route coordinates map', 'distance-calculator', { open: 'table' })] },
    { id: 'pack', name: 'Before you go', icon: 'bag', group: 'Travel', blurb: 'A packing list, bag weights, visa papers, Hajj and Umrah, and phrases', words: 'packing documents prepare', tabs: [
      { id: 'packing', name: 'Packing list', words: 'packing list pack clothes suitcase', side: true, shared: trip(['tripDays', 'travellers']), parts: [
        { app: 'packing-list-generator', name: 'Packing list', from: s => ({ days: s.tripDays, people: s.travellers }), lead: 'text', showOptions: true }] },
      one('weight', 'Bag weight', 'luggage baggage weight kg limit allowance suitcase', 'travel-packing-weight', { open: 'table' }),
      one('visa', 'Visa papers', 'visa documents checklist passport embassy', 'visa-document-checklist', { open: 'table', own: {
        travel: { fromMe: me => me.tripStart, help: 'Starts as the first day of the trip.' }, back: { fromMe: lastDay } } }),
      one('hajj', 'Hajj & Umrah', 'hajj umrah ihram checklist makkah', 'hajj-and-umrah-checklist', { open: 'table', when: { day8: v => v.trip !== 'umrah' } }),
      one('phrases', 'Phrasebook', 'phrases phrasebook language arabic turkish words say', 'travel-phrasebook', { open: 'table' })] },
    { id: 'money', name: 'Travel money', icon: 'wallet', group: 'Travel', blurb: 'What you spent, cash to carry and the fuel bill for a road trip', words: 'money currency', tabs: [
      one('expenses', 'Expenses', 'trip expenses spent log currency budget', 'trip-expense-log', { open: 'table' }),
      one('cash', 'Cash to carry', 'currency cash exchange dollars dirham riyal', 'currency-cash-planner', { open: 'table' }),
      one('fuel', 'Fuel split', 'fuel petrol road trip split share car', 'road-trip-fuel-splitter', { open: 'table' })] }
  ];

  /** Links for the start page from the shared list: the first tag is the group. */
  function startLinks(rows) {
    return (Array.isArray(rows) ? rows : []).map(r => {
      const tag = text(r.tags).split(',').map(text).find(Boolean) || '';
      return { group: tag ? tag[0].toUpperCase() + tag.slice(1) : 'Links', name: text(r.title), url: text(r.url) };
    });
  }
  /** A sound with no end has no ring to fill: each minute fills it once, so the timer keeps going. */
  function keepTurning(r) {
    const m = /^(\d+):(\d\d) so far$/.exec(String((r.items[0] || {}).value));
    return r.bars || !m ? r : Object.assign({}, r, { bars: [{ label: 'This minute', value: Number(m[2]), max: 60, display: `${m[1]}:${m[2]}` }] });
  }

  const GROUPS = ['Plan the day', 'Notes & goals', 'Work & home', 'Travel'];
  const EXAMPLES = ['time in dubai', '90 days from today', 'week number', 'wake up at 6:30', 'days until 2027-06-10', 'thank you in arabic', 'fuel 600 km 12 km/l'];
  return { meta, tools, GROUPS, EXAMPLES, PROFILE, addDays, lastDay, startLinks, keepTurning };
});
