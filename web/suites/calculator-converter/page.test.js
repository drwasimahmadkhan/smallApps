// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const SCRIPTS = [...HTML.matchAll(/<script src="([^"]+)"><\/script>/g)].map(m => fs.readFileSync(path.join(__dirname, m[1]), 'utf8')).join('\n;\n');
const KEY = 'smallapps:suite:calculator-converter';

async function boot(hash, saved) {
  const dom = new JSDOM(HTML.replace(/<script[^>]*><\/script>/g, ''), { url: 'http://localhost/web/suites/calculator-converter/index.html' + (hash || ''), runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  w.scrollTo = () => {};
  w.problems = [];
  w.addEventListener('error', e => w.problems.push(String(e.error || e.message)));
  w.console.error = (...a) => w.problems.push(a.map(String).join(' '));
  if (saved) w.localStorage.setItem(KEY, typeof saved === 'string' ? saved : JSON.stringify(saved));
  w.eval(SCRIPTS);
  return w;
}
const $ = (w, s) => w.document.querySelector(s), $$ = (w, s) => [...w.document.querySelectorAll(s)];
const wait = ms => new Promise(r => setTimeout(r, ms));
async function goTo(w, hash) { w.location.hash = hash; await wait(20); }
function put(w, input, value) { input.value = value; input.dispatchEvent(new w.Event(input.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); }
const labelled = (w, text) => { const l = $$(w, '.su-label').find(x => x.textContent === text && !x.closest('[hidden]')); assert.ok(l, 'no field ' + text); return w.document.getElementById(l.htmlFor) || l.parentNode.querySelector('.su-seg, .su-rows'); };
const card = (w, name) => $$(w, '.su-card').find(c => (c.querySelector('h2') || {}).textContent === name);
const stored = w => JSON.parse(w.localStorage.getItem(KEY) || '{}');
function key(w, el, k) { el.dispatchEvent(new w.KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true })); }

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs ? t.tabs.map(x => t.id + '/' + x.id) : [t.id]).concat(SuiteUnits.QUANTITIES.map(q => 'convert/' + q.id)).join()").split(',');
  assert.ok(paths.length > 50);
  for (const p of paths) {
    await goTo(w, '#/' + p);
    assert.ok($(w, '.su-main strong, .su-units b, .su-calc-in, .su-go'), p);
    assert.equal($$(w, '.su-problem:not([hidden])').map(x => x.textContent).join(), '', p);
    const ids = $$(w, '[id]').map(x => x.id); assert.equal(new Set(ids).size, ids.length, 'ids on ' + p);
    for (const c of $$(w, 'main input, main select, main textarea')) assert.ok(c.getAttribute('aria-label') || (c.labels && c.labels.length), `${p}: a field without a name`);
  }
  assert.deepEqual(w.problems, []);
  w.close();
});

test('first page lists all tools; a favourite is kept and shown first', async () => {
  const w = await boot();
  assert.equal($$(w, '.su-tile').length, w.eval('SuiteTools.tools.length'));
  await goTo(w, '#/room');
  assert.equal(w.document.title, 'Room planner · Calculator & Converter');
  assert.equal($(w, '.su-nav [aria-current]').textContent, 'Room planner');
  $(w, '.su-star').click();
  await goTo(w, '#/');
  assert.deepEqual(stored(w).fav, ['room']);
  assert.equal($(w, '.su-home section h2').textContent, 'Favourites');
  assert.equal($(w, '.su-tile b').textContent, 'Room planner');
  w.close();
});

test('search: an answer, Enter opens it, and the values are in the converter', async () => {
  const w = await boot(), s = $(w, '.su-search');
  put(w, s, '5 ft 8 in to cm');
  assert.equal($(w, '.su-answer strong').textContent, '172.72 cm');
  assert.equal(s.getAttribute('aria-expanded'), 'true');
  key(w, s, 'Enter'); await wait(20);
  assert.equal(w.location.hash, '#/convert/length'); // the values are in the form, not left in the address
  assert.equal($(w, 'input.su-value').value, '5 ft 8 in');
  assert.equal($(w, 'output.su-value').textContent, '172.72');
  $(w, '.su-swap').click(); // 5.6667 cm in feet
  assert.equal($(w, 'input.su-value').value, '5.666666667');
  assert.equal($(w, '[aria-label=From]').value, 'cm');
  assert.equal($(w, 'output.su-value').textContent, '0.18591'); // 5.666666667 / 30.48
  w.close();
});

test('search: tools by name, arrow keys, Escape, and nothing found', async () => {
  const w = await boot(), s = $(w, '.su-search');
  put(w, s, 'dates');
  key(w, s, 'ArrowDown');
  assert.equal($$(w, '.su-found [role=option]').findIndex(o => o.getAttribute('aria-selected') === 'true'), Math.min(1, $$(w, '.su-found [role=option]').length - 1));
  key(w, s, 'Escape'); assert.equal($(w, '.su-found').hidden, true); assert.equal(s.value, 'dates');
  put(w, s, 'paint'); key(w, s, 'Enter'); await wait(20);
  assert.equal(w.location.hash, '#/room');
  put(w, s, 'zzzz'); assert.match($(w, '.su-none').textContent, /Nothing found/);
  put(w, s, '5 kg to cm'); assert.match($(w, '.su-none').textContent, /Weight cannot be turned into length/);
  put(w, s, '<img src=x onerror=alert(1)>'); assert.equal($(w, '.su-found img'), null);
  w.close();
});

test('room planner: one change updates every card, a mistake is said once, and only changes are kept', async () => {
  const w = await boot('#/room');
  assert.match(card(w, 'Floor tiles').textContent, /168\.0 sq ft/);
  put(w, labelled(w, 'Length'), '20'); await wait(120);
  assert.match(card(w, 'Floor tiles').textContent, /240\.0 sq ft/);          // 20 x 12
  assert.match(card(w, 'Concrete floor or roof').textContent, /80\.00 cft/); // 240 / 3
  assert.deepEqual(stored(w)['v:room/room'], { shared: { l: '20' }, parts: {} });
  put(w, labelled(w, 'Length'), 'abc'); await wait(120);
  assert.equal($$(w, '.su-problem:not([hidden])').length, 1);
  assert.match($(w, '.su-problem:not([hidden])').textContent, /valid number for the length/i);
  w.close();
});

test('fields that do not matter are hidden and labels follow the choice', async () => {
  const w = await boot('#/shapes/flat');
  const seen = () => $$(w, '.su-form .su-field').filter(f => !f.hidden).map(f => f.querySelector('.su-label').textContent);
  assert.deepEqual(seen(), ['Shape', 'Length (a)', 'Width (b)', 'Unit']);
  put(w, labelled(w, 'Shape'), 'circle'); await wait(120);
  assert.deepEqual(seen(), ['Shape', 'Radius (a)', 'Unit']);
  assert.equal($(w, '.su-main strong').textContent, '452.3893 ft²'); // pi x 12²
  w.close();
});

test('values are remembered, today stays fresh, and damaged storage does no harm', async () => {
  let w = await boot('#/percent/discount', { 'v:percent/discount': { shared: {}, parts: { 'discount-calculator': { price: '1000', discounts: 5, extra: 'x' } } } });
  assert.equal(labelled(w, 'Original price').value, '1000');
  assert.equal(labelled(w, 'Discounts % (comma separated)').value, '20, 10'); // the saved 5 was not text
  assert.equal($(w, '.su-main strong').textContent, '720.00'); // 1000 x 0.8 x 0.9
  $$(w, '.su-link').find(b => /Start again/.test(b.textContent)).click();
  assert.equal(labelled(w, 'Original price').value, '5,000');
  assert.equal(stored(w)['v:percent/discount'], undefined);
  w.close();
  for (const bad of ['{', '[]', '"x"', 'null', JSON.stringify({ calc: 5, fav: 'room', convert: [], theme: {}, quantity: 'constructor' })]) {
    w = await boot('#/calculator', bad); await goTo(w, '#/convert'); await goTo(w, '#/'); assert.deepEqual(w.problems, [], bad); assert.ok($(w, '.su-tile')); w.close();
  }
});

test('calculator: keys, percent, carrying on from the answer, and the history', async () => {
  const w = await boot('#/calculator'), box = $(w, '.su-calc-in');
  const press = s => { for (const k of s) $$(w, '.su-key').find(b => b.textContent === k).click(); };
  press('2500+10%'); assert.equal($(w, '.su-calc-out').textContent, '= 2,750');
  press('='); assert.equal(box.value, '2750');
  press('×2='); assert.equal(box.value, '5500');   // an operator carries on
  press('7'); assert.equal(box.value, '7');          // a digit starts again
  press('÷0='); assert.match($(w, '.su-calc-out').textContent, /Cannot divide by zero/); assert.equal(box.value, '7÷0');
  assert.deepEqual($$(w, '.su-tape b').map(b => b.textContent), ['5,500', '2,750']);
  press('C'); $$(w, '.su-tape button')[1].click(); assert.equal(box.value, '2750');
  press('C'); press(['sin', '3', '0', ')']); assert.equal($(w, '.su-calc-out').textContent, '= 0.5');
  $$(w, '.su-seg input')[1].click(); assert.match($(w, '.su-calc-out').textContent, /^= -0\.988/); // sin of 30 radians
  assert.equal(stored(w).calc.deg, false);
  $$(w, '.su-link').find(b => b.textContent === 'Clear history').click(); assert.deepEqual(stored(w).calc.tape, []);
  w.close();
});

test('converter: choosing the unit on the other side swaps them, and the marla size is used', async () => {
  const w = await boot('#/convert/area');
  assert.equal($(w, 'output.su-value').textContent, '225');
  put(w, labelled(w, 'Size of one marla'), '272.25'); assert.equal($(w, 'output.su-value').textContent, '272.25');
  put(w, $(w, '[aria-label=From]'), 'sqft'); assert.equal($(w, '[aria-label=To]').value, 'marla');
  put(w, $(w, 'input.su-value'), 'x'); assert.match($(w, '.su-problem').textContent, /valid number for the area/i); assert.equal($(w, 'output.su-value').textContent, '—');
  w.close();
});

test('a list of rows can be added to and removed from, and a button tool waits for its button', async () => {
  const w = await boot('#/power/electricity');
  const n = $$(w, '.su-rows tbody tr').length;
  $(w, '.su-add').click(); assert.equal($$(w, '.su-rows tbody tr').length, n + 1);
  $$(w, '.su-x')[0].click(); await wait(120); assert.equal($$(w, '.su-rows tbody tr').length, n);
  assert.equal($(w, '.su-rows tbody input').value, 'LED bulb');
  await goTo(w, '#/chance/coin');
  assert.match($(w, '.su-result').textContent, /Press Flip/);
  $(w, '.su-go').click(); assert.match($(w, '.su-main strong').textContent, /^(Heads|Tails)$/);
  w.close();
});

test('the page allows no outside code and loads each app once', () => {
  assert.match(HTML, /http-equiv="Content-Security-Policy" content="[^"]*script-src 'self'/);
  assert.match(HTML, /name="referrer" content="no-referrer"/);
  const src = [...HTML.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(src).size, src.length);
  assert.ok(src.every(s => !/^(https?:)?\/\//.test(s)));
});
