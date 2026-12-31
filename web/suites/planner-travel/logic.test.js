const test = require('node:test');
const assert = require('node:assert/strict');
const T = require('./tools.js');
const A = require('./answer.js');
const Core = require('../../shared/suite-core.js');
const app = slug => require('../../apps/' + slug + '/logic.js');
const facts = more => { const me = {}; Object.keys(T.PROFILE).forEach(k => { me[k] = Core.defaultOf(T.PROFILE[k]); }); return Object.assign(me, more); };
const parts = [];
for (const tool of T.tools) for (const tab of tool.tabs) for (const part of tab.parts) parts.push({ tool, tab, part, name: `${tool.id}/${tab.id}/${Core.partKey(part)}` });
const find = name => { const p = parts.find(x => x.name === name); assert.ok(p, name); return p; };
/** The part's result as the page works it out, with what is typed once in `me`. */
function run(name, shared, own, more) {
  const p = find(name), me = facts(more), list = Core.sharedInputs(p.tab, app), s = Core.defaults(list, me);
  list.forEach(i => { if (i.me) s[i.id] = me[i.me]; });
  Object.assign(s, shared);
  const inputs = Core.ownInputs(p.part, p.tab, app, me), o = Core.defaults(inputs, me);
  inputs.forEach(i => { if (i.me) o[i.id] = me[i.me]; });
  if (p.tab.check) p.tab.check(Core.plain(list, s), me);
  return Core.compute(p.part, p.tab, app, s, Object.assign(o, own), me);
}
/** The single app's own result for its defaults with `v` over them. */
const alone = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
const item = (r, label) => { const i = r.items.find(x => (label instanceof RegExp ? label.test(x.label) : x.label === label)); assert.ok(i, `no ${label} in ${r.items.map(x => x.label)}`); return i.value; };
const refuses = (fn, re) => assert.throws(fn, e => e.name === 'InputError' && re.test(e.message));
const TRIP = { tripStart: '2027-04-09', tripDays: '4', travellers: '2' };
const LIVE = { 'timers/pomodoro/pomodoro-timer': ['running'], 'timers/sound/focus-sound-generator': ['play'] }; // the Start button of a timer

test('the 50 planner and travel apps are here, once, and in no other suite', () => {
  const here = Core.appsOf(T.tools), others = new Set(['money', 'calculator-converter', 'health', 'text-writing'].flatMap(id => Core.appsOf(require(`../${id}/tools.js`).tools)));
  const list = 'pomodoro-timer to-do-list kanban-board habit-tracker eisenhower-matrix daily-planner meeting-cost-calculator countdown-timer stopwatch-with-laps world-clock time-zone-meeting-planner add-days-to-date week-number-finder notes-pad checklist-maker goal-planner-okr decision-matrix pros-and-cons-list time-tracker shift-schedule-planner reading-list-tracker bookmark-organizer weekly-review-template focus-sound-generator simple-calendar event-rsvp-counter daily-journal gratitude-journal recurring-task-planner timesheet-calculator sleep-calculator packing-list-generator grocery-list meal-planner chore-chart password-free-quick-links trip-budget-planner travel-itinerary-builder visa-document-checklist jet-lag-planner distance-calculator travel-packing-weight currency-cash-planner road-trip-fuel-splitter flight-time-calculator hotel-cost-comparator hajj-and-umrah-checklist travel-phrasebook holiday-planner trip-expense-log'.split(' ');
  assert.equal(list.length, 50); assert.equal(here.length, 50);
  assert.deepEqual(list.filter(s => !here.includes(s)), []);
  assert.deepEqual(here.filter(s => others.has(s)), []);
  assert.equal(T.tools.length, 13);
  assert.equal(parts.length, 50); // each app is one card, so none is hidden inside another
});

test('every option of every app can still be set: each input is asked for, comes from a shared box, or is a timer\'s Start button', () => {
  for (const p of parts) {
    assert.equal(p.part.fix, undefined, p.name); assert.deepEqual(p.part.hide || [], LIVE[p.name] || [], p.name);
    if (LIVE[p.name]) assert.equal(p.tab.live.key || 'running', LIVE[p.name][0], p.name);
    const me = facts(), asked = new Set(Core.ownInputs(p.part, p.tab, app, me).map(i => i.id));
    const given = Object.keys(p.part.from ? p.part.from(Core.defaults(Core.sharedInputs(p.tab, app), me), {}, me) : {});
    for (const i of app(p.part.app).spec.inputs) assert.ok(asked.has(i.id) || given.includes(i.id) || (LIVE[p.name] || []).includes(i.id), `${p.name}: ${i.id}`);
  }
});

test('every part gives an answer for its example', () => {
  for (const p of parts) assert.ok(run(p.name).items.length > 0, p.name);
});

test('the trip is typed once: itinerary, budget, hotels, packing, visa papers and the countdown use it', () => {
  const it = run('trip/itinerary/travel-itinerary-builder', null, null, TRIP);
  assert.equal(item(it, 'Dates'), 'Fri 9 Apr 2027 to Mon 12 Apr 2027'); assert.equal(item(it, 'Length'), '4 days, 3 nights');
  // 8,000 x 2 rooms x 3 nights + 2,500 x 2 people x 4 days + 12,000 x 4 days + 30,000 + 3,000 x 2 = 152,000; and 10% more
  const b = run('trip/budget/trip-budget-planner', null, null, TRIP);
  assert.equal(item(b, /^Trip total/), 'Rs 167,200 (plan Rs 152,000 + buffer Rs 15,200)'); assert.equal(item(b, 'Per person'), 'Rs 83,600');
  assert.match(item(b, 'Dates'), /^Friday, 9 April 2027 to Monday, 12 April 2027, 3 nights$/);
  // Pine Guest House: 9,000 x 3 nights + 2,000 once + breakfast 1,000 x 2 guests x 3 days
  const h = run('trip/hotels/hotel-cost-comparator', null, null, TRIP);
  assert.equal(item(h, 'Stay'), '3 nights, 2 guests, 1 room'); assert.equal(item(h, 'Cheapest stay'), 'Pine Guest House: Rs 35,000');
  assert.deepEqual(run('pack/packing/packing-list-generator', null, null, TRIP), alone('packing-list-generator', { days: '4', people: '2' }));
  assert.equal(item(run('pack/visa/visa-document-checklist', null, null, TRIP), 'Trip length'), '4 days (2027-04-09 to 2027-04-12)');
  // A box that only starts as the trip can still be changed on its own.
  assert.equal(item(run('trip/hotels/hotel-cost-comparator', null, { checkOut: '2027-04-10' }, TRIP), 'Stay'), '1 night, 2 guests, 1 room');
  const c = run('timers/countdown/countdown-timer', null, { from: '2027-04-01T00:00', live: false }, TRIP);
  assert.equal(c.items[0].label, 'Time left to Your trip'); assert.equal(c.items[0].value, '8 days 0 h 0 min 0 s');
  assert.equal(T.lastDay({ tripStart: '2027-02-27', tripDays: '3' }), '2027-03-01'); assert.equal(T.lastDay({ tripStart: '', tripDays: '3' }), '');
});

test('one date for days ahead and its week number; one flight for its times and the jet lag plan', () => {
  assert.equal(item(run('day/dates/add-days-to-date', { date: '2027-01-01' }), 'Date'), '2027-04-01'); // 30 + 28 + 31 + 1 days
  assert.equal(item(run('day/dates/add-days-to-date', { date: '2027-01-01' }, { n: '10', unit: 'business' }), 'Date'), '2027-01-15'); // Mon 4 to Fri 15, no weekends
  assert.equal(item(run('day/dates/week-number-finder', { date: '2027-01-01' }), 'ISO week'), 'Week 53 of 2026 (2026-W53)');
  const fl = { from: 'Asia/Karachi', to: 'Asia/Dubai', depDate: '2027-03-01' };
  // 10:00 in Lahore is 09:00 in Dubai; three hours later it is 12:00 there.
  assert.equal(item(run('time/flight/flight-time-calculator', fl, { depTime: '10:00', mode: 'duration', duration: '3:00' }), /^Arrives/), '2027-03-01 12:00 (same day)');
  const jet = run('time/flight/jet-lag-planner', fl);
  assert.match(item(jet, 'Time difference'), /is 1 h behind .* on 2027-03-01$/);
  assert.deepEqual(jet, alone('jet-lag-planner', { from: 'Asia/Karachi', to: 'Asia/Dubai', date: '2027-03-01' }));
  refuses(() => run('time/flight/jet-lag-planner', { from: 'Asia/Muscat', to: 'Europe/London', depDate: '2027-03-01' }), /no clock for Oman\. Pick a city nearby/);
});

test('one list of links makes both the bookmarks and the start page; the first tag is the group', () => {
  const links = [{ title: 'Dawn', url: 'https://www.dawn.com', tags: 'news, pakistan' }, { title: 'Gmail', url: 'mail.google.com', tags: '' }];
  const b = run('lists/links/bookmark-organizer', { links });
  assert.equal(item(b, 'Bookmarks'), '2'); assert.equal(item(b, 'Untagged'), '1');
  const start = run('lists/links/password-free-quick-links', { links });
  assert.deepEqual(start, alone('password-free-quick-links', { links: [{ group: 'News', name: 'Dawn', url: 'https://www.dawn.com' }, { group: 'Links', name: 'Gmail', url: 'mail.google.com' }] }));
  assert.equal(item(start, 'Your start page'), '2 links in 2 groups');
});

test('the same results as the single apps, checked by hand', () => {
  // 600 km at 12 km a litre is 50 litres; at Rs 265 that is Rs 13,250.
  const fuel = run('money/fuel/road-trip-fuel-splitter', null, { distance: '600', mileage: '12', price: '265', riders: [], extras: '0' });
  assert.equal(item(fuel, 'Fuel needed'), '50.0 litres'); assert.match(item(fuel, 'Fuel cost'), /^Rs 13,250\b/);
  // Five 90-minute cycles and 15 minutes to fall asleep before 06:30
  assert.match(item(run('day/sleep/sleep-calculator', null, { mode: 'wake', time: '06:30' }), 'Go to bed at'), /^22:45/);
  // Two people at Rs 3,000 an hour for half an hour
  assert.equal(item(run('work/meeting/meeting-cost-calculator', null, { people: [{ role: 'Team', count: '2', pay: '3000', per: 'hour' }], minutes: '30' }), /^Cost of this/), '3,000.00');
  // 09:00 to 17:30 less a 30-minute break is 8 hours
  assert.equal(item(run('work/timesheet/timesheet-calculator', null, { days: [{ day: 'Mon', start: '09:00', end: '17:30', break: '30' }] }), 'Total hours'), '8:00 (8.00 h)');
  assert.equal(item(run('tasks/todo/to-do-list', null, { tasks: [{ task: 'Pay bill', due: '2027-01-02', priority: 'high', done: 'no' }], today: '2027-01-05' }), 'Overdue'), '1');
  assert.deepEqual(run('home/grocery/grocery-list'), alone('grocery-list', {}));
  assert.deepEqual(run('trip/leave/holiday-planner'), alone('holiday-planner', {}));
  assert.deepEqual(run('money/expenses/trip-expense-log'), alone('trip-expense-log', {}));
});

test('bad input gets the app\'s own friendly message', () => {
  refuses(() => run('money/fuel/road-trip-fuel-splitter', null, { mileage: 'abc' }), /mileage/i);
  refuses(() => run('day/sleep/sleep-calculator', null, { time: '25:00' }), /time|hour/i);
  refuses(() => run('trip/budget/trip-budget-planner', null, null, { tripDays: '0' }), /day/i);
  refuses(() => run('day/dates/week-number-finder', null, { year: '2027', week: '60' }), /week/i);
  refuses(() => run('pack/phrases/travel-phrasebook', null, { search: 'zzzz' }), /No phrase/);
});

test('the stopwatch counts and takes laps through the suite, on the app\'s own clock', () => {
  const sw = app('stopwatch-with-laps'), real = sw.clock.now;
  let now = 1000;
  sw.clock.now = () => now;
  try {
    sw.resetForTest();
    run('timers/stopwatch/stopwatch-with-laps', null, { running: false });
    run('timers/stopwatch/stopwatch-with-laps', null, { running: true });
    now = 6000;
    const r = run('timers/stopwatch/stopwatch-with-laps', null, { running: true, lap: true });
    assert.equal(item(r, 'Running'), '0:05.00'); assert.equal(item(r, 'Laps'), '1');
    now = 8500; assert.equal(item(run('timers/stopwatch/stopwatch-with-laps', null, { running: false, lap: true }), 'Paused'), '0:07.50');
  } finally { sw.clock.now = real; sw.resetForTest(); }
  assert.ok(find('timers/stopwatch/stopwatch-with-laps').tab.tick); assert.ok(find('time/clock/world-clock').tab.tick);
});

test('a focus sound with no end still turns the ring, a minute at a time', () => {
  const r = T.keepTurning({ items: [{ label: 'Playing pink noise', value: '3:07 so far' }] });
  assert.deepEqual(r.bars, [{ label: 'This minute', value: 7, max: 60, display: '3:07' }]);
  const timed = { items: [{ label: 'Playing', value: '20:00 left' }], bars: [{ value: 300, max: 1500 }] };
  assert.equal(T.keepTurning(timed), timed);
  assert.equal(T.keepTurning({ items: [{ label: 'Ready', value: 'Tick "Play" to start' }] }).bars, undefined);
});

test('the search box answers short requests from the apps themselves', () => {
  const a = q => A.answer(q, facts());
  assert.match(a('time in dubai').value, /^\d\d:\d\d:\d\d$/); assert.equal(a('time in dubai').title, 'UAE (Dubai, Abu Dhabi)'); assert.match(a('time in dubai').extra, /1 h behind Pakistan/);
  assert.equal(a('what time is it in london').title, 'UK (London, Manchester)'); assert.equal(a('new york time').title, 'US East (New York)');
  assert.equal(a('45 working days from 2027-01-04').value, 'Monday, 8 March 2027');
  assert.deepEqual(a('3 months before 2027-06-01').go, { path: 'day/dates', params: { date: '2027-06-01', n: '-3', unit: 'months' } });
  assert.equal(a('3 months before 2027-06-01').value, 'Monday, 1 March 2027');
  assert.equal(a('week of 2027-03-05').value, 'Week 9 of 2027 (2027-W09)'); assert.equal(a('week 12 2027').value, 'Mon 22 Mar 2027 to Sun 28 Mar 2027');
  assert.equal(a('wake up at 6:30').value, '22:45 (10:45 pm)'); assert.equal(a('bed at 11pm').value, '06:45 (6:45 am)'); assert.equal(a('alarm 6am').go.params.time, '06:00');
  assert.equal(a('sleep at 25:00').kind, 'problem');
  assert.match(a('days until 2027-06-10').value, /^\d+ days /); assert.equal(a('countdown 2027-03-01 9:30').go.params.target, '2027-03-01T09:30');
  assert.equal(a('thank you in arabic').value, 'شكرا'); assert.equal(a('thank you in arabic').extra, 'shuk-ran');
  assert.match(a('zzz in french').title, /No phrase matches/);
  assert.equal(a('fuel 600 km 12 km/l').value, 'Rs 13,250'); assert.equal(a('petrol for 450 km at 14 kmpl 270').value, 'Rs 8,679'); // 450 / 14 x 270 = 8,678.57
  assert.equal(a('packing for beach 5 days').title, 'Beach holiday, 5 days, mild');
  for (const q of ['', 'pomodoro', '90 days', 'flight time', 'sleep 8 hours', 'x'.repeat(121)]) assert.equal(a(q), null, q);
  // Every page an answer opens is a real tab, and every value it fills is a field there.
  for (const q of ['time in dubai', '90 days from today', 'week of 2027-03-05', 'week 12 2027', 'wake up at 6:30', 'days until 2027-06-10', 'thank you in arabic', 'fuel 450 km 14 kmpl 270', 'packing for umrah 7 days']) {
    const { path, params } = a(q).go, [id, tab] = path.split('/'), t = T.tools.find(x => x.id === id).tabs.find(x => x.id === tab), me = facts();
    const ids = Core.sharedInputs(t, app).map(i => i.id).concat(...t.parts.map(p => Core.ownInputs(p, t, app, me).map(i => i.id)));
    for (const k of Object.keys(params || {})) assert.ok(ids.includes(k), `${q}: ${k}`);
  }
});

test('tools are found by what people call them', () => {
  const first = q => Core.search(T.tools, q)[0].path;
  assert.equal(first('pomodoro'), 'timers/pomodoro'); assert.equal(first('kanban'), 'tasks/board'); assert.equal(first('todo'), 'tasks');
  assert.equal(first('jet lag'), 'time/flight'); assert.equal(first('visa'), 'pack/visa'); assert.equal(first('packing'), 'pack/packing');
  assert.equal(first('bookmarks'), 'lists/links'); assert.equal(first('rsvp'), 'home/guests'); assert.equal(first('stopwatch'), 'timers/stopwatch');
  assert.equal(first('hotel'), 'trip/hotels'); assert.equal(first('umrah'), 'pack/hajj'); assert.equal(first('timesheet'), 'work/timesheet');
});
