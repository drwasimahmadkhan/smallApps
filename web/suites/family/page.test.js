// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const page = require('../../tests/suite-page.js')(__dirname);
const { HTML, boot, $, $$, wait, goTo, put, labelled, card, stored, key } = page;
const main = (w, name) => card(w, name).querySelector('.su-main strong').textContent;

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs.map(x => t.id + '/' + x.id)).join()").split(',');
  assert.equal(paths.length, 24);
  await page.everyPage(w, paths);
  w.close();
});

test('each of the 25 apps can be reached from the first page, with its own options', async () => {
  const w = await boot();
  const tools = JSON.parse(w.eval(`JSON.stringify(SuiteTools.tools.map(t => ({ id: t.id, tabs: t.tabs.map(tab => ({ id: tab.id, parts: tab.parts.map(p => ({ app: p.app, name: p.name,
    labels: SuiteCore.ownInputs(p, tab, s => SmallApps[s], {}).map(i => i.label) })), shared: SuiteCore.sharedInputs(tab, s => SmallApps[s]).map(i => i.label), many: tab.parts.length > 1 || (tab.shared || []).length > 0 })) })))`));
  const seen = new Set();
  for (const t of tools) {
    await goTo(w, '#/');
    assert.ok($(w, `a.su-tile[href="#/${t.id}"]`), t.id); assert.ok($(w, `.su-nav a[href="#/${t.id}"]`), t.id);
    for (const tab of t.tabs) {
      if (t.tabs.length > 1) { await goTo(w, '#/' + t.id); assert.ok($(w, `.su-tabs a[href="#/${t.id}/${tab.id}"]`), tab.id); }
      await goTo(w, `#/${t.id}/${tab.id}`);
      for (const l of tab.shared) assert.ok(labelled(w, l), `${tab.id}: ${l}`);
      for (const p of tab.parts) {
        if (tab.many) { assert.ok(card(w, p.name), `${t.id}/${tab.id}: ${p.name}`); card(w, p.name).querySelector('.su-adjust').open = true; }
        for (const l of p.labels) assert.ok(labelled(w, l), `${p.app}: ${l}`); // every option is on the page
        seen.add(p.app);
      }
    }
  }
  assert.equal(seen.size, 25);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('the first page shows what is coming up, and links to every other suite', async () => {
  const w = await boot();
  assert.deepEqual($$(w, '.su-glance span').map(x => x.textContent), ['Next birthday', 'Ayesha\'s birthday party', 'Spent in all months', 'Car: next due']);
  assert.deepEqual($$(w, '.su-glance a').map(a => a.getAttribute('href')), ['#/dates/birthdays', '#/events/plan', '#/spending/expenses', '#/car/service']);
  assert.equal($$(w, '.su-glance strong')[2].textContent, 'Rs 160,700');
  assert.equal($$(w, '.su-glance strong')[3].textContent, 'Coolant');
  const links = $$(w, '.su-navfoot a').map(a => a.getAttribute('href')), fs = require('fs'), path = require('path');
  for (const id of ['calculator-converter', 'money', 'health', 'text-writing']) assert.ok(links.includes(`../${id}/index.html`), id);
  for (const href of links) assert.ok(fs.existsSync(path.join(__dirname, href)), href);
  assert.ok($(w, '.su-backup')); // a copy of every list can be saved as a file
  w.close();
});

test('one guest list is typed once for the plan and the headcount, and kept on this device', async () => {
  const w = await boot('#/events/plan');
  const rows = () => $$(w, '.su-shared .su-rows tbody tr');
  assert.equal(rows().length, 6);
  assert.match(main(w, 'The plan'), /to go|today|ago/); // how far off Ayesha's birthday party is
  assert.match(card(w, 'The plan').textContent, /14 coming, 5 maybe, 2 no reply, 6 not coming/);
  [...rows()].slice(1).forEach(() => rows()[1].querySelector('.su-x').click()); await wait(120); // only the Khan family is left
  assert.equal(rows().length, 1);
  assert.match(card(w, 'The plan').textContent, /4 coming, 0 maybe, 0 no reply, 0 not coming/);
  assert.match(main(w, 'Headcount & tables'), /^4 people in 1 party/);
  const kids = rows()[0].querySelector('td[data-label="Children"] input');
  put(w, kids, '5'); await wait(120);
  assert.match(card(w, 'The plan').textContent, /7 coming/); assert.match(main(w, 'Headcount & tables'), /^7 people/);
  put(w, kids, 'many'); await wait(120);
  assert.match(card(w, 'Headcount & tables').querySelector('.su-problem').textContent, /children for Khan family/);
  put(w, kids, '1'); await wait(120);
  assert.equal(stored(w)['v:events/plan'].shared.guests.length, 1);
  await goTo(w, '#/'); await goTo(w, '#/events/plan'); assert.equal(rows().length, 1); assert.match(card(w, 'The plan').textContent, /3 coming/);
  w.close();
});

test('the odometer typed on Car service starts the Repairs log', async () => {
  const w = await boot('#/car/service');
  put(w, labelled(w, 'Odometer now (km)'), '47,000'); await wait(120);
  assert.equal(stored(w).me.odo, '47,000');
  await goTo(w, '#/car/repairs'); assert.equal(labelled(w, 'Odometer now (one per line, Item: km)').value, 'Car: 47,000');
  await goTo(w, '#/car/service'); put(w, labelled(w, 'Odometer now (km)'), '39000'); await wait(120);
  await goTo(w, '#/car/repairs');
  assert.match($(w, '.su-problem').textContent, /odometer for Car \(39,000 km\) is lower than the reading logged/);
  w.close();
});

test('bad input is answered in plain words', async () => {
  const w = await boot('#/spending/expenses');
  put(w, $$(w, '.su-rows tbody td[data-label^="Amount"] input')[0], 'lots'); await wait(120);
  assert.match($(w, '.su-problem').textContent, /amount/i); assert.ok($(w, '.su-problem').textContent.length < 160);
  await goTo(w, '#/dates/exchange'); put(w, labelled(w, 'People (one name per line)'), 'Ali\nSara'); await wait(120);
  assert.equal($(w, '.su-problem').textContent, 'Add at least 3 people, one name per line.');
  await goTo(w, '#/kids/names'); put(w, labelled(w, 'Starts with (optional letter)'), '7'); await wait(120);
  assert.match($(w, '.su-problem').textContent, /one letter from A to Z/);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('a question in the search box opens its tool with the value filled in', async () => {
  const w = await boot(), s = $(w, '.su-search');
  put(w, s, 'rent receipt 45000'); assert.equal($(w, '.su-answer strong').textContent, 'Rs 45,000 (Rupees Forty-Five Thousand Only)');
  key(w, s, 'Enter'); await wait(120);
  assert.equal(w.location.hash, '#/rent/receipt'); assert.equal(labelled(w, 'Monthly rent (Rs)').value, '45000');
  put(w, s, 'iron 2 dots'); key(w, s, 'Enter'); await wait(120);
  assert.equal(w.location.hash, '#/kitchen/laundry'); assert.equal(labelled(w, 'Search all symbols (for example "two dots" or "shade")').value, 'iron 2 dots');
  put(w, s, 'secret santa Ali, Sara, Bilal'); key(w, s, 'Enter'); await wait(120);
  assert.equal(w.location.hash, '#/dates/exchange'); assert.equal(labelled(w, 'People (one name per line)').value, 'Ali\nSara\nBilal');
  assert.equal($(w, '.su-main strong').textContent, '3');
  put(w, s, 'birthday 1990-12-25'); assert.match($(w, '.su-answer').textContent, /Copy/); // nothing is added to my list
  put(w, s, 'wedding'); assert.ok($$(w, '.su-hit b').some(b => b.textContent === 'Wedding budget'));
  put(w, s, 'tenant'); key(w, s, 'Enter'); await wait(20); assert.equal(w.location.hash, '#/rent/tenants');
  put(w, s, 'zzzz'); assert.match($(w, '.su-none').textContent, /Nothing found/);
  put(w, s, '<img src=x onerror=alert(1)>'); assert.equal($(w, '.su-found img'), null);
  w.close();
});

test('damaged storage does no harm', async () => {
  for (const saved of [{ me: 5 }, { me: { odo: [] } }, { 'v:events/plan': { shared: { guests: 'x' } } }, { 'v:events/plan': { shared: { guests: [null, 5, { name: 7 }] } } }, '{broken']) {
    const w = await boot('#/events/plan', saved); await goTo(w, '#/car/repairs'); await goTo(w, '#/'); assert.deepEqual(w.problems, [], JSON.stringify(saved)); w.close();
  }
});

test('the page allows no outside code and loads each app once', () => {
  assert.match(HTML, /http-equiv="Content-Security-Policy" content="[^"]*script-src 'self'/);
  const src = [...HTML.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(src).size, src.length); assert.ok(src.every(s => !/^(https?:)?\/\//.test(s)));
  assert.equal(src.filter(s => s.startsWith('../../apps/')).length, 25);
});
