// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const { TextEncoder } = require('util');
const page = require('../../tests/suite-page.js')(__dirname);
const { HTML, boot: open, $, $$, wait, goTo, put, labelled, card, stored, key } = page;
/** jsdom has no TextEncoder, which the start page uses to give its size; every browser has one. */
const boot = async (hash, saved) => { const w = await open(hash, saved); w.TextEncoder = TextEncoder; if (hash) await goTo(w, hash); return w; };
const main = (w, name) => (name ? card(w, name) : w.document).querySelector('.su-main strong').textContent;
const button = (w, re) => { const b = $$(w, 'button').find(x => re.test(x.textContent)); assert.ok(b, 'no button ' + re); return b; };
const tick = (w, box) => { box.checked = !box.checked; box.dispatchEvent(new w.Event('change', { bubbles: true })); };

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs.map(x => t.id + '/' + x.id)).join()").split(',');
  assert.equal(paths.length, 47);
  await page.everyPage(w, paths);
  w.close();
});

test('each of the 50 apps can be reached from the first page, with its own options', async () => {
  const w = await boot();
  const tools = JSON.parse(w.eval(`JSON.stringify(SuiteTools.tools.map(t => ({ id: t.id, tabs: t.tabs.map(tab => ({ id: tab.id, live: !!tab.live, parts: tab.parts.map(p => ({ app: p.app, name: p.name,
    label: SuiteCore.ownInputs(p, tab, s => SmallApps[s], {}).filter(i => !p.when || !p.when[i.id]).map(i => i.label)[0] })), many: tab.parts.length > 1 || (tab.shared || []).length > 0 })) })))`));
  const seen = new Set();
  for (const t of tools) {
    await goTo(w, '#/');
    assert.ok($(w, `a.su-tile[href="#/${t.id}"]`), t.id); assert.ok($(w, `.su-nav a[href="#/${t.id}"]`), t.id);
    for (const tab of t.tabs) {
      await goTo(w, '#/' + t.id); assert.ok($(w, `.su-tabs a[href="#/${t.id}/${tab.id}"]`), tab.id);
      await goTo(w, `#/${t.id}/${tab.id}`);
      for (const p of tab.parts) {
        if (tab.many) assert.ok(card(w, p.name), `${t.id}/${tab.id}: ${p.name}`);
        if (tab.live) assert.ok($(w, '.su-timer .su-go'), `${p.app}: its Start button`);
        if (p.label) assert.ok(labelled(w, p.label), `${p.app}: ${p.label}`);
        seen.add(p.app);
      }
    }
  }
  assert.equal(seen.size, 50);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('the trip is typed once: the budget, hotels, packing and visa papers follow it, and it is kept', async () => {
  const w = await boot('#/trip/budget');
  put(w, labelled(w, 'First day of the trip'), '2027-04-09'); put(w, labelled(w, 'Days'), '4'); put(w, labelled(w, 'Travellers'), '2'); await wait(150);
  assert.equal(main(w, 'Trip budget'), 'Rs 167,200 (plan Rs 152,000 + buffer Rs 15,200)');
  assert.deepEqual(stored(w).me, { tripStart: '2027-04-09', tripDays: '4', travellers: '2' });
  await goTo(w, '#/trip/itinerary'); assert.equal(labelled(w, 'First day of the trip').value, '2027-04-09');
  assert.match(card(w, 'Itinerary').textContent, /Fri 9 Apr 2027 to Mon 12 Apr 2027/);
  await goTo(w, '#/trip/hotels'); assert.equal(labelled(w, 'Check-in').value, '2027-04-09'); assert.equal(labelled(w, 'Check-out').value, '2027-04-12'); assert.equal(labelled(w, 'Guests').value, '2');
  assert.match($(w, '.su-result').textContent, /3 nights, 2 guests, 1 room/);
  await goTo(w, '#/pack/packing'); assert.equal(labelled(w, 'Days').value, '4'); assert.match(main(w, 'Packing list'), /4 days/);
  await goTo(w, '#/pack/visa'); assert.equal(labelled(w, 'Return date').value, '2027-04-12');
  await goTo(w, '#/'); assert.match($(w, '.su-glance').textContent, /Until your trip.*Friday, 9 April 2027/);
  w.close();
  const past = await boot('', { me: { tripStart: '2020-01-01' } });
  assert.match($(past, '.su-glance').textContent, /Your trip passed[\d,]+ days ago/); assert.deepEqual(past.problems, []);
  past.close();
});

test('a clock, a countdown and a stopwatch tick on their page, and stop when it is left', async () => {
  const w = await boot('#/timers/stopwatch'), sw = w.SmallApps['stopwatch-with-laps'];
  let now = 1000; sw.clock.now = () => now;
  tick(w, labelled(w, sw.spec.inputs[0].label)); await wait(150);
  assert.match($(w, '.su-main').textContent, /Running/);
  now = 6000; w.SmallRuntime.run(); assert.equal(main(w), '0:05.00');
  tick(w, labelled(w, sw.spec.inputs[1].label)); await wait(150);
  assert.match($(w, '.su-result').textContent, /Laps1/);
  await goTo(w, '#/time/clock');
  const cell = () => $(w, '.su-result').textContent, before = cell(), real = Date.now;
  w.SmallApps['world-clock'].clock.now = () => real() + 3600e3; w.SmallRuntime.run(); // an hour later
  assert.notEqual(cell(), before);
  await goTo(w, '#/notes/notes'); const notes = $(w, '.su-result'); w.SmallRuntime.run(); assert.equal($(w, '.su-result'), notes); // nothing else is redrawn
  assert.deepEqual(w.problems, []);
  w.close();
});

test('the pomodoro starts with one button and keeps its settings', async () => {
  const w = await boot('#/timers/pomodoro');
  assert.match($(w, '.su-timer').textContent, /Plan length1:55:00/);
  put(w, labelled(w, 'Focus session (minutes)'), '50'); await wait(150);
  assert.match($(w, '.su-timer').textContent, /Plan length3:35:00/); // 4 x 50 + 3 x 5 minutes
  button(w, /^Start focus$/).click(); await wait(20);
  assert.equal($(w, '.su-ringtext strong').textContent, '50:00'); assert.ok(button(w, /^Stop$/));
  await goTo(w, '#/tasks/todo'); assert.equal($(w, '.su-pill').hidden, false); // still running, a tap away
  assert.match($(w, '.su-pill').textContent, /^\d+:\d\d Focus/); $(w, '.su-pill').click(); await wait(20);
  assert.equal(w.location.hash, '#/timers/pomodoro'); button(w, /^Stop$/).click();
  assert.equal(stored(w)['v:timers/pomodoro'].parts['pomodoro-timer'].focus, '50');
  w.close();
});

test('a question in the search box opens its tool but never changes my trip', async () => {
  const w = await boot('', { me: { tripDays: '9' } }), s = $(w, '.su-search');
  put(w, s, 'time in dubai'); assert.match($(w, '.su-answer strong').textContent, /^\d\d:\d\d:\d\d$/);
  key(w, s, 'Enter'); await wait(50); assert.equal(w.location.hash, '#/time/clock');
  put(w, s, 'packing for beach 5 days'); assert.equal($(w, '.su-answer strong').textContent, '32 items');
  key(w, s, 'Enter'); await wait(50);
  assert.equal(w.location.hash, '#/pack/packing'); assert.equal(labelled(w, 'Days').value, '5'); assert.equal(labelled(w, 'Trip type').value, 'beach');
  assert.equal(stored(w).me.tripDays, '9');
  put(w, s, '90 days from 2027-01-01'); key(w, s, 'Enter'); await wait(50);
  assert.equal(w.location.hash, '#/day/dates'); assert.equal(main(w, 'Days later or earlier'), 'Thursday, 1 April 2027');
  put(w, s, 'sleep at 25:00'); assert.match($(w, '.su-none').textContent, /Type the time like/);
  put(w, s, 'kanban'); key(w, s, 'Enter'); await wait(20); assert.equal(w.location.hash, '#/tasks/board');
  put(w, s, 'zzzz'); assert.match($(w, '.su-none').textContent, /Nothing found/);
  put(w, s, '<img src=x onerror=alert(1)>'); assert.equal($(w, '.su-found img'), null);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('bad input is answered in words on the page', async () => {
  const w = await boot('#/money/fuel');
  put(w, labelled(w, 'Car mileage (km per litre)'), 'twelve'); await wait(150);
  assert.match($(w, '.su-problem').textContent, /mileage/i);
  await goTo(w, '#/time/flight'); put(w, labelled(w, 'Flying from'), 'Asia/Muscat'); await wait(150);
  assert.match(card(w, 'Jet lag plan').textContent, /no clock for Oman/); assert.equal(card(w, 'Flight time').querySelector('.su-problem'), null);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('damaged storage does no harm', async () => {
  for (const me of [5, [], { tripStart: 7, tripDays: ['x'], travellers: { a: 1 } }, { constructor: 'x' }, null]) {
    const w = await boot('#/trip/budget', { me, 'v:tasks/todo': { parts: { 'to-do-list': { tasks: 'oops' } } } });
    await goTo(w, '#/tasks/todo'); await goTo(w, '#/pack/visa'); await goTo(w, '#/'); assert.deepEqual(w.problems, [], JSON.stringify(me)); w.close();
  }
});

test('the page allows no outside code and loads each app once', () => {
  assert.match(HTML, /http-equiv="Content-Security-Policy" content="[^"]*script-src 'self'/);
  const src = [...HTML.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(src).size, src.length); assert.ok(src.every(s => !/^(https?:)?\/\//.test(s)));
  assert.equal(src.filter(s => s.startsWith('../../apps/')).length, 50);
  assert.ok(src.includes('../../shared/suite-timer.js'));
});
