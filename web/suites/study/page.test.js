// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const page = require('../../tests/suite-page.js')(__dirname);
const { HTML, $, $$, wait, goTo, put, labelled, card, stored, key } = page;
/** The page, with what a browser has and jsdom lacks (the quiz maker makes its share code with them). */
const boot = async (hash, saved) => { const w = await page.boot(hash, saved); w.TextEncoder = TextEncoder; w.TextDecoder = TextDecoder; return w; };
const main = w => $(w, '.su-main strong').textContent;

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs.map(x => t.id + '/' + x.id)).join()").split(',');
  assert.equal(paths.length, 30);
  await page.everyPage(w, paths);
  w.close();
});

test('each of the 30 apps can be reached from the first page, with its own options', async () => {
  const w = await boot();
  const tools = JSON.parse(w.eval(`JSON.stringify(SuiteTools.tools.map(t => ({ id: t.id, tabs: t.tabs.map(tab => ({ id: tab.id, parts: tab.parts.map(p => ({ app: p.app, name: p.name,
    labels: SuiteCore.ownInputs(p, tab, s => SmallApps[s], {}).map(i => i.label) })), many: tab.parts.length > 1 || (tab.shared || []).length > 0 })) })))`));
  const seen = new Set();
  for (const t of tools) {
    await goTo(w, '#/');
    assert.ok($(w, `a.su-tile[href="#/${t.id}"]`), t.id); assert.ok($(w, `.su-nav a[href="#/${t.id}"]`), t.id);
    for (const tab of t.tabs) {
      if (t.tabs.length > 1) { await goTo(w, '#/' + t.id); assert.ok($(w, `.su-tabs a[href="#/${t.id}/${tab.id}"]`), tab.id); }
      await goTo(w, `#/${t.id}/${tab.id}`);
      for (const p of tab.parts) {
        if (tab.many) assert.ok(card(w, p.name), `${t.id}/${tab.id}: ${p.name}`);
        for (const label of p.labels) assert.ok(labelled(w, label), `${p.app}: ${label}`); // every option of the app is on the page
        seen.add(p.app);
      }
    }
  }
  assert.equal(seen.size, 30);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('the CGPA scale and the tables being learned are typed once', async () => {
  const w = await boot('#/gpa/cgpa');
  put(w, labelled(w, 'My CGPA is out of'), '5'); await wait(120);
  assert.equal(main(w), '3.18 / 5.0');
  assert.equal(stored(w).me.scale, '5');
  await goTo(w, '#/gpa/convert'); assert.equal(labelled(w, 'My CGPA is out of').value, '5'); assert.equal(main(w), '64.00%');
  await goTo(w, '#/tables/table'); put(w, labelled(w, 'Tables I am learning'), '3'); await wait(120);
  assert.match($(w, '.su-pre').textContent, /^Table of 3\n/);
  await goTo(w, '#/tables/quiz'); assert.equal(labelled(w, 'Tables I am learning').value, '3');
  assert.ok($(w, '.su-pre').textContent.split('\n').every(l => / 3 × \d+ = ____$/.test(l)));
  w.close();
});

test('a class\'s marks are typed once, and a bad line is said once, plainly', async () => {
  const w = await boot('#/marks/class');
  put(w, labelled(w, 'Marks (one student per line)'), 'Ali, 40\nSara, 60'); await wait(120);
  assert.equal(card(w, 'Class statistics').querySelector('.su-main strong').textContent, '50');
  put(w, labelled(w, 'Marks (one student per line)'), 'Ali, 40\nSara'); await wait(120);
  assert.match($(w, '.su-problem:not([hidden])').textContent, /Line 2 should be a name and a mark, like "Ali, 45"/);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('the tables quiz clock ticks by itself, as on its own page', async () => {
  const w = await boot('#/tables/quiz'), q = w.SmallApps['times-table-quiz'];
  let now = 1e6; q.clock.now = () => now;
  put(w, labelled(w, 'Answers (one per line, in order)'), '7'); await wait(150);
  assert.match(main(w), /^0:00 gone/);
  now += 5000; await wait(1150); // no key is pressed
  assert.match(main(w), /^0:05 gone, 1:55 left$/);
  now += 120000; await wait(1150);
  assert.match(main(w), /^Time's up!/);
  await goTo(w, '#/'); now += 1000; await wait(1100); assert.deepEqual(w.problems, []); // the tick stops away from the quiz
  w.close();
});

test('a question in the search box opens its tool with the values filled in', async () => {
  const w = await boot(), s = $(w, '.su-search');
  put(w, s, '935/1100'); assert.equal($(w, '.su-answer strong').textContent, '85.00%');
  key(w, s, 'Enter'); await wait(120);
  assert.equal(w.location.hash, '#/marks/marks'); assert.equal(labelled(w, 'Marks obtained').value, '935'); assert.equal(main(w), '85.00%');
  put(w, s, '1 ramadan 1448'); key(w, s, 'Enter'); await wait(120);
  assert.equal(w.location.hash, '#/islamic/hijri'); assert.equal(main(w), 'Monday, 8 February 2027');
  put(w, s, 'x^2 - 5x + 6 = 0'); assert.equal($(w, '.su-answer strong').textContent, '2 and 3');
  put(w, s, 'flashcards'); key(w, s, 'Enter'); await wait(20); assert.equal(w.location.hash, '#/revise');
  put(w, s, 'scientific calculator'); assert.match($(w, '.su-found').textContent, /In Calculator & Converter/);
  put(w, s, 'zzzz'); assert.match($(w, '.su-none').textContent, /Nothing found/);
  put(w, s, '<img src=x onerror=alert(1)>'); assert.equal($(w, '.su-found img'), null);
  w.close();
});

test('the first page shows my own figures once I have entered them', async () => {
  let w = await boot();
  assert.deepEqual($$(w, '.su-glance strong').map(x => x.textContent), ['Add your exams', 'Make your cards', 'Add your semesters', 'Enter your classes']);
  w.close();
  w = await boot('', { 'v:marks/attendance': { shared: {}, parts: { 'attendance-percentage-calculator': { held: '20', attended: '18' } } } });
  const tile = $$(w, '.su-glance a').find(a => a.getAttribute('href') === '#/marks/attendance');
  assert.equal(tile.querySelector('strong').textContent, '90.00%'); assert.equal(tile.querySelector('small').textContent, 'At or above 75%');
  w.close();
});

test('a flashcard review log and an exam list are kept on this device', async () => {
  const w = await boot('#/plan/exams');
  const rows = labelled(w, 'Exams');
  put(w, rows.querySelector('input'), 'Chemistry'); await wait(150);
  assert.equal(stored(w)['v:plan/exams'].parts['exam-countdown-planner'].subjects[0].subject, 'Chemistry');
  await goTo(w, '#/'); assert.match($$(w, '.su-glance small')[0].textContent, /Chemistry/);
  w.close();
});

test('damaged storage does no harm', async () => {
  for (const saved of [{ me: 5 }, { me: { scale: 7, tables: ['x'] } }, { 'v:gpa/cgpa': 'x', 'v:plan/exams': { parts: { 'exam-countdown-planner': { subjects: [5, null, 'a'] } } } }, '{bad json']) {
    const w = await boot('#/gpa/cgpa', saved); await goTo(w, '#/plan/exams'); await goTo(w, '#/tables/quiz'); await goTo(w, '#/'); assert.deepEqual(w.problems, [], JSON.stringify(saved)); w.close();
  }
});

test('the page allows no outside code and loads each app once', () => {
  assert.match(HTML, /http-equiv="Content-Security-Policy" content="[^"]*script-src 'self'/);
  const src = [...HTML.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(src).size, src.length); assert.ok(src.every(s => !/^(https?:)?\/\//.test(s)));
  assert.equal(src.filter(s => s.startsWith('../../apps/')).length, 30);
});
