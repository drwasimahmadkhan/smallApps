// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const page = require('../../tests/suite-page.js')(__dirname);
const { HTML, boot, $, $$, wait, goTo, put, labelled, card, stored, key } = page;
const main = (w, name) => card(w, name).querySelector('.su-main strong').textContent;
const button = (w, re) => { const b = $$(w, 'button').find(x => re.test(x.textContent)); assert.ok(b, 'no button ' + re); return b; };
const example = /This is an example/;

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs.map(x => t.id + '/' + x.id)).join()").split(',');
  assert.ok(paths.length > 25);
  // The dose page has no example on purpose; the test below fills it in.
  await page.everyPage(w, paths.filter(p => p !== 'medicine/dose'));
  w.close();
});

test('a dose by weight: empty until every number is typed, then worked out from them', async () => {
  const w = await boot('#/medicine/dose', { me: { weight: '80', height: '180' } });
  assert.match($(w, '.su-about').textContent, /doctor or pharmacist/); assert.match($(w, '.su-result').textContent, /Step 1/); assert.equal(labelled(w, 'Weight').value, '');
  const fill = (id, v) => { const i = w.SmallApps['dosage-by-weight-calculator'].spec.inputs.find(x => x.id === id); put(w, labelled(w, i.label), v); };
  // 12 kg x 15 mg = 180 mg a dose; 120 mg in 5 mL is 24 mg in 1 mL, so 7.5 mL
  for (const [id, v] of [['weight', '12'], ['mgPerKg', '15'], ['dosesPerDay', '4'], ['strengthMg', '120'], ['strengthMl', '5'], ['maxSingle', '1000'], ['maxDaily', '4000']]) fill(id, v);
  await wait(120);
  const text = $(w, '.su-result').textContent; assert.match(text, /7\.5 mL/); assert.match(text, /180 mg/);
  assert.equal(stored(w).me.weight, '80', 'the weight of the patient is not mine');
  w.close();
});

test('from the first visit to my own figures: enter once, used everywhere', async () => {
  const w = await boot();
  button(w, /Start with my body/).click(); await wait(20);
  assert.equal(w.location.hash, '#/body/body');
  assert.equal($$(w, '.su-seg input:checked').length, 0, 'male or female is not chosen for the person');
  assert.match(card(w, 'Weight for my height').textContent, /Enter your height and your weight to see this/); assert.equal($(w, '.su-problem:not([hidden])'), null);
  put(w, labelled(w, 'Height'), "5'4"); put(w, labelled(w, 'Weight (kg)'), '58'); put(w, labelled(w, 'Age (years)'), '29');
  const female = $$(w, '.su-seg input')[1]; female.checked = true; female.dispatchEvent(new w.Event('change', { bubbles: true })); await wait(120);
  assert.equal(main(w, 'Weight for my height'), '21.9');                                    // 58 / 1.626^2 = 21.94
  assert.equal(labelled(w, 'Height').closest('.su-field').querySelector('.su-words').textContent, '162.6 cm');
  assert.equal(card(w, 'Weight for my height').querySelector('.su-bandnames .su-here').textContent, 'Healthy');
  await goTo(w, '#/move/pulse'); assert.equal(labelled(w, 'Age (years)').value, '29');
  await goTo(w, '#/food/day'); assert.equal(main(w, 'Each day'), '1,774 kcal');               // (580 + 1,016.25 - 145 - 161) x 1.375 = 1,774
  await goTo(w, '#/');
  assert.deepEqual($$(w, '.su-glance strong').map(x => x.textContent), ['BMI 21.9', '1,774 kcal', '1.9 litres', 'Add a reading']); // 33 ml x 58 kg = 1.91
  w.close();
});

test('a log starts empty, and its example goes with the first reading', async () => {
  const w = await boot('#/readings/pressure');
  assert.match($(w, '.su-banner').textContent, example); assert.equal($$(w, '.su-rows tbody tr').length, 0); assert.match($(w, '.su-main').textContent, /5 readings/);
  const add = async (sys, dia) => { button(w, /^Add a reading$/).click(); const [, , a, b] = $$(w, '.su-rows tbody tr')[0].querySelectorAll('input'); assert.equal(w.document.activeElement, a, 'the first empty box is ready to type in'); put(w, a, sys); put(w, b, dia); await wait(120); };
  await add('142', '91');
  assert.match($(w, '.su-main').textContent, /Average \(1 readings?\)142\/91/); assert.equal($(w, '.su-banner').hidden, true);
  await add('128', '81'); assert.match($(w, '.su-main').textContent, /135\/86/);
  assert.equal($$(w, '.su-rows tbody tr').length, 2); assert.equal($$(w, '.su-rows tbody tr')[0].querySelectorAll('input')[2].value, '128', 'the newest is on top');
  assert.equal(stored(w).me.pressure.length, 2); assert.match(stored(w).me.pressure[0].date, /^\d{4}-\d\d-\d\d$/);
  for (let i = 0; i < 9; i++) await add('120', '78');
  assert.equal($$(w, '.su-rows tbody tr').length, 8); button(w, /^Show all 11$/).click(); assert.equal($$(w, '.su-rows tbody tr').length, 11);
  // No example is left anywhere else either.
  await goTo(w, '#/readings/sugar'); assert.match($(w, '.su-result').textContent, /Add a reading to see this/);
  await goTo(w, '#/body'); assert.equal(labelled(w, 'Weight (kg)').value, '');
  w.close();
});

test('the workout timer: one button, a ring, and it goes on while another page is open', async () => {
  const w = await boot('#/workout/timer');
  let now = 1e12; w.SmallApps['workout-timer-hiit'].clock.now = () => now;
  const at = s => { now = 1e12 + s * 1000; w.SmallRuntime.run(); }, ring = () => $(w, '.su-ringtext').textContent;
  button(w, /^Start the workout$/).click();
  assert.equal(ring(), 'Get ready0:10'); assert.ok(button(w, /^Stop$/));
  at(12); assert.equal(ring(), 'Work · round 1 of 80:38'); assert.equal($(w, '.su-ringunder').textContent, 'Jumping jacks'); // 10 s to get ready, 2 s of 40 done
  at(55); assert.equal(ring(), 'Rest · round 1 of 80:15'); assert.match(w.document.title, /^0:15 Rest/);
  await goTo(w, '#/body'); at(71); assert.match($(w, '.su-pill').textContent, /^0:39 Work · round 2/); assert.equal($(w, '.su-pill').hidden, false);
  $(w, '.su-pill').click(); await wait(20);
  assert.equal(w.location.hash, '#/workout/timer'); assert.equal(ring(), 'Work · round 2 of 80:39'); assert.equal($(w, '.su-pill').hidden, true);
  at(471); assert.match($(w, '.su-live').textContent, /Workout complete/); assert.ok(button(w, /^Start the workout$/)); // 10 + 8 x 40 + 7 x 20 = 470 s
  button(w, /^Start the workout$/).click(); assert.equal(ring(), 'Get ready0:10', 'it starts again from the beginning');
  put(w, labelled(w, 'Work (seconds)'), '30'); assert.ok(button(w, /^Start the workout$/), 'a changed setting stops it'); await wait(120);
  assert.match($(w, '.su-timer').textContent, /6:30/);                                       // 470 - 8 x 10
  assert.equal(w.document.title, 'Workout · Health Planner'); assert.deepEqual(w.problems, []);
  w.close();
});

test('desk breaks: one start for the eyes and the back, and the nearer one is announced', async () => {
  const w = await boot('#/breaks/breaks');
  let now = 1e12; for (const a of ['eye-break-reminder-20-20-20', 'posture-reminder']) w.SmallApps[a].clock.now = () => now;
  button(w, /^Start reminders$/).click();
  assert.deepEqual($$(w, '.su-ringtext strong').map(x => x.textContent), ['20:00', '30:00']); assert.match(w.document.title, /^20:00 Next eye break/);
  now += 1205e3; w.SmallRuntime.run(); assert.deepEqual($$(w, '.su-ringtext').map(x => x.textContent), ['Look away now0:15', 'Next reminder in9:55']); assert.match(w.document.title, /^0:15 Look away now/);
  now += 600e3; w.SmallRuntime.run(); assert.match($$(w, '.su-live')[1].textContent, /Posture check.*Sit back/);
  button(w, /^Stop$/).click(); assert.equal(w.document.title, 'Desk breaks · Health Planner'); assert.match($(w, '.su-timer').textContent, /Breaks in your workday/); assert.doesNotMatch($(w, '.su-timer').textContent, /Tick/);
  w.close();
});

test('the fasting clock runs by itself, and only while its page is open', async () => {
  const w = await boot('#/water/fasting'), app = w.SmallApps['fasting-timer'];
  const start = app.parseLocal(labelled(w, 'Last meal finished').value, 'start'); let runs = 0;
  app.clock.now = () => { runs++; return start + 4 * 3600e3; }; w.SmallRuntime.run();
  assert.match($(w, '.su-ringtext').textContent, /12:00:00$/); assert.equal($(w, '.su-timer .su-go'), null);           // 16 h less 4
  await goTo(w, '#/body'); w.SmallRuntime.run(); runs = 0; w.SmallRuntime.run(); assert.equal(runs, 0);
  w.close();
});

test('an answer from the search box opens its tool, and never changes what I entered', async () => {
  const w = await boot('', { me: { weight: '80', height: '180', age: '40', sex: 'male' } }), s = $(w, '.su-search');
  put(w, s, 'bmi 60 kg 170 cm'); key(w, s, 'Enter'); await wait(120);
  assert.equal(labelled(w, 'Weight (kg)').value, '60'); assert.equal(main(w, 'Weight for my height'), '20.8'); assert.equal(stored(w).me.weight, '80');
  await goTo(w, '#/'); await goTo(w, '#/body'); assert.equal(labelled(w, 'Weight (kg)').value, '80');
  put(w, s, 'badminton 45 min'); key(w, s, 'Enter'); await wait(20);
  assert.equal(w.location.hash, '#/move/burn'); assert.equal($$(w, '.su-rows tbody tr').length, 1); assert.equal($(w, '.su-rows tbody select').value, 'badminton'); assert.equal($(w, '.su-main strong').textContent, '347 kcal'); // 5.5 x 3.5 x 80 / 200 x 45 = 346.5
  for (const bad of ['[{"activity":{"a":1},"minutes":["x"],"<b>":1}]', '{"a":1}', 'x', '[1,null]']) { await goTo(w, '#/'); await goTo(w, '#/move/burn?rows=' + encodeURIComponent(bad)); assert.ok($(w, '.su-result').textContent.length > 5, bad); }
  assert.deepEqual(w.problems, []);
  w.close();
});

test('text a person types is only ever text', async () => {
  const w = await boot('#/child/child', { me: { childName: '<img src=x onerror=alert(1)>', childBorn: '2026-06-01', childSex: 'girl', symptoms: [{ date: '2026-12-01', time: '', symptom: '<svg onload=alert(1)>', severity: '5', note: '' }] } });
  assert.match(card(w, 'Vaccines').textContent, /<img src=x/); await goTo(w, '#/diary/symptoms'); assert.match($(w, '.su-result').textContent, /<svg onload/); await goTo(w, '#/');
  assert.equal($(w, 'main img, main [onload], main [onerror]'), null);
  w.close();
});

test('a copy of my data goes out as a file and comes back; another file is refused', async () => {
  const w = await boot('', { me: { weight: '80', height: '180' }, fav: ['body'] });
  let saved = null; w.URL.createObjectURL = b => { saved = b; return 'blob:x'; }; w.URL.revokeObjectURL = () => {}; w.HTMLAnchorElement.prototype.click = function () { this.ownerDocument.defaultView.savedAs = this.download; };
  button(w, /^Save a copy of my data$/).click(); assert.match(w.savedAs, /^health-\d{4}-\d\d-\d\d\.json$/);
  const text = await new Promise(r => { const f = new w.FileReader(); f.onload = () => r(f.result); f.readAsText(saved); });
  assert.equal(JSON.parse(text).data.me.weight, '80');
  const give = async t => { const pick = $(w, '.su-backup input'); Object.defineProperty(pick, 'files', { configurable: true, value: [new w.File([t], 'x.json')] }); pick.dispatchEvent(new w.Event('change')); await wait(60); };
  await give('{"suite":"money","data":{}}'); assert.match($(w, '.su-backup').textContent, /not a copy of Health Planner data/); await give('junk'); assert.match($(w, '.su-backup').textContent, /not a copy/);
  await give(text.replace('"80"', '"64"')); assert.equal(stored(w).me.weight, '80', 'nothing changes before it is confirmed');
  button(w, /^Use this copy$/).click(); await wait(20); assert.equal(stored(w).me.weight, '64'); assert.match($(w, '.su-glance').textContent, /BMI 19\.8/); // 64 / 1.8^2 = 19.75
  w.close();
});

test('damaged storage does no harm', async () => {
  for (const me of [5, [], { weight: 7, pressure: 'x', food: { a: 1 } }, { pressure: [null, 5, {}], medicines: [{ name: 5 }] }, { constructor: 'x', periods: [] }, null]) {
    const w = await boot('#/body', { me }); for (const p of ['readings/pressure', 'medicine/times', 'cycle/cycle', 'food/log', '']) await goTo(w, '#/' + p); assert.deepEqual(w.problems, [], JSON.stringify(me)); w.close();
  }
});

test('the page allows no outside code and loads each app once', () => {
  assert.match(HTML, /http-equiv="Content-Security-Policy" content="[^"]*script-src 'self'/);
  const src = [...HTML.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(src).size, src.length); assert.ok(src.every(s => !/^(https?:)?\/\//.test(s))); assert.ok(src.includes('../../shared/suite-timer.js'));
});
