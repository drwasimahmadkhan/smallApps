// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const page = require('../../tests/suite-page.js')(__dirname);
const { HTML, boot, $, $$, wait, goTo, put, labelled, card, stored, key } = page;
const button = (w, re) => $$(w, 'button').find(b => re.test(b.textContent));

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs.map(x => t.id + '/' + x.id)).join()").split(',');
  assert.equal(paths.length, 41);
  await page.everyPage(w, paths);
  w.close();
});

test('each of the 45 apps can be reached from the first page, with its own options', async () => {
  const w = await boot();
  const tools = JSON.parse(w.eval(`JSON.stringify(SuiteTools.tools.map(t => ({ id: t.id, tabs: t.tabs.map(tab => ({ id: tab.id, parts: tab.parts.map(p => ({ app: p.app, name: p.name,
    label: SuiteCore.ownInputs(p, tab, s => SmallApps[s], {}).filter(i => !p.when || !p.when[i.id]).map(i => i.label)[0] })), many: tab.parts.length > 1 || (tab.shared || []).length > 0 })) })))`));
  const seen = new Set();
  for (const t of tools) {
    await goTo(w, '#/');
    assert.ok($(w, `a.su-tile[href="#/${t.id}"]`), t.id); assert.ok($(w, `.su-nav a[href="#/${t.id}"]`), t.id);
    for (const tab of t.tabs) {
      if (t.tabs.length > 1) { await goTo(w, '#/' + t.id); assert.ok($(w, `.su-tabs a[href="#/${t.id}/${tab.id}"]`), tab.id); }
      await goTo(w, `#/${t.id}/${tab.id}`);
      for (const p of tab.parts) {
        if (tab.many) assert.ok(card(w, p.name), `${t.id}/${tab.id}: ${p.name}`);
        if (p.label) assert.ok(labelled(w, p.label), `${p.app}: ${p.label}`);
        seen.add(p.app);
      }
    }
  }
  assert.equal(seen.size, 45);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('business details typed once start the documents, and are kept on this device', async () => {
  const w = await boot();
  assert.match($(w, '.su-banner').textContent, /example business, Al-Noor Traders/);
  assert.equal($(w, '.su-glance strong').textContent, 'Rs 15,340');              // 20 × 350 + 5 × 1,200, with 18% tax
  button(w, /^Enter my business details$/).click(); await wait(20);
  assert.equal(w.location.hash, '#/brand/details'); assert.equal(labelled(w, 'Business name').value, ''); assert.equal(labelled(w, 'Phone').value, '');
  await goTo(w, '#/bills/invoice'); assert.match($(w, '.su-problem').textContent, /Enter your business name/);
  await goTo(w, '#/brand/details');
  put(w, labelled(w, 'Business name'), 'Bilal Electric'); put(w, labelled(w, 'Address (one line)'), 'Mall Road, Murree'); put(w, labelled(w, 'Phone'), '0333-1112223'); await wait(120);
  assert.equal(stored(w).me.company, 'Bilal Electric');
  assert.match(card(w, 'Letterhead').textContent, /Bilal Electric/);
  for (const [hash, label] of [['#/bills/invoice', 'Your business (name, address, phone, NTN)'], ['#/stock/po', 'Your company (name, address, phone)'], ['#/bills/receipt', 'Received by (your name or business)']]) {
    await goTo(w, hash);
    assert.equal(labelled(w, label).value, 'Bilal Electric\nMall Road, Murree\nPhone 0333-1112223', hash);
    assert.match($(w, '.su-pre').textContent, /^Bilal Electric\n/, hash);
  }
  // Changed by hand on one document: kept there, and the others still follow the details.
  await goTo(w, '#/bills/invoice'); put(w, labelled(w, 'Your business (name, address, phone, NTN)'), 'Branch 2\nKarachi'); await wait(120);
  await goTo(w, '#/'); await goTo(w, '#/bills/invoice'); assert.equal(labelled(w, 'Your business (name, address, phone, NTN)').value, 'Branch 2\nKarachi');
  await goTo(w, '#/bills/quote'); assert.match(labelled(w, 'Your business (name, address, phone)').value, /^Bilal Electric\n/);
  await goTo(w, '#/'); assert.equal($(w, '.su-banner'), null); assert.equal($(w, '.su-glance strong').textContent, 'Rs 15,340');
  w.close();
});

test('clearing my business details takes two presses', async () => {
  const w = await boot('#/brand/details', { me: { company: 'Bilal Electric', phone: '0333-1112223', tax: '17' } });
  button(w, /^Clear what is entered here$/).click(); assert.equal(stored(w).me.company, 'Bilal Electric');
  button(w, /^Press again to clear it$/).click(); await wait(20);
  assert.equal(stored(w).me.company, ''); assert.equal(stored(w).me.tax, '17'); // only what this page asks for
  assert.equal(labelled(w, 'Business name').value, '');
  w.close();
});

test('the tax rate and currency are typed once for the invoice, the purchase order and the price', async () => {
  const w = await boot('#/bills/invoice');
  put(w, labelled(w, 'Sales tax / GST (%)'), '0'); put(w, labelled(w, 'Currency'), '$'); await wait(120);
  assert.equal($(w, '.su-main strong').textContent, '$ 13,000.00');
  await goTo(w, '#/stock/po'); assert.equal(labelled(w, 'Sales tax / GST (%)').value, '0'); assert.equal($(w, '.su-main strong').textContent, '$ 56,140.00');
  await goTo(w, '#/prices/price'); assert.equal(card(w, 'Selling price with costs and tax').querySelector('.su-main strong').textContent, '1,340.00'); // 1,000 ÷ 0.75, rounded up to 10
  w.close();
});

test('a document is shown first, lined up in a fixed-width font, and can be downloaded', async () => {
  const w = await boot('#/bills/invoice'), made = [];
  w.URL.createObjectURL = blob => { made.push(blob); return 'blob:x'; }; w.URL.revokeObjectURL = () => {};
  const pre = $(w, '.su-result .su-pre');
  assert.equal(pre.className, 'su-pre su-mono'); assert.ok(!pre.closest('details'));
  assert.match(pre.textContent, /TOTAL DUE\s+Rs 15,340\.00/);
  button(w, /^Download invoice-INV-001\.txt$/).click(); assert.equal(made.length, 1);
  await goTo(w, '#/team/job'); assert.equal($(w, '.su-result .su-pre').className, 'su-pre'); // an advert is prose: it wraps
  w.close();
});

test('one cost and one target give the selling price and the markup side by side', async () => {
  const w = await boot('#/prices/price');
  put(w, labelled(w, 'Cost per item'), '1,200'); put(w, labelled(w, 'Target margin or markup (%)'), '40'); await wait(120);
  assert.equal(card(w, 'Markup and margin on the cost alone').querySelector('.su-main strong').textContent, '2,000.00'); // 1,200 ÷ 0.6
  assert.throws(() => labelled(w, 'Selling price (if known)'), /no field/); // only when the price is known
  put(w, labelled(w, 'I know'), 'price'); await wait(120);
  put(w, labelled(w, 'Selling price (if known)'), '2,400'); await wait(120);
  assert.match(card(w, 'Markup and margin on the cost alone').textContent, /Margin \(profit ÷ price\)50\.00%/); // 1,200 profit on 2,400
  put(w, labelled(w, 'Cost per item'), 'abc'); await wait(120);
  assert.match(card(w, 'Markup and margin on the cost alone').querySelector('.su-problem').textContent, /valid number/);
  w.close();
});

test('a QR code is drawn as a picture; the Wi-Fi boxes show only for Wi-Fi, and the password is not kept', async () => {
  const w = await boot('#/codes/qr');
  const img = $(w, '.su-result img.su-svg');
  assert.ok(img); assert.match(img.getAttribute('src'), /^data:image\/svg\+xml;charset=utf-8,%3Csvg/); assert.equal(img.getAttribute('alt'), 'QR code');
  assert.ok(button(w, /^Download qr-code\.svg$/));
  assert.ok(labelled(w, 'Link')); assert.throws(() => labelled(w, 'Wi-Fi network name (SSID)'), /no field/);
  put(w, labelled(w, 'What goes in the code'), 'wifi'); await wait(120);
  put(w, labelled(w, 'Wi-Fi network name (SSID)'), 'Shop'); put(w, labelled(w, 'Wi-Fi password'), 'secret12'); await wait(120);
  assert.match($(w, '.su-result').textContent, /WIFI:T:WPA;S:Shop/);
  assert.equal(JSON.stringify(stored(w)).includes('secret12'), false);
  await goTo(w, '#/brand/details');
  assert.equal(labelled(w, 'Accent colour').type, 'color');
  assert.ok(card(w, 'Business card').querySelector('img.su-svg'));
  w.close();
});

test('a question in the search box opens its tool with the figures filled in', async () => {
  const w = await boot(), s = $(w, '.su-search');
  put(w, s, 'markup 25% on 800'); assert.equal($(w, '.su-answer strong').textContent, 'Sell at 1,000.00');
  key(w, s, 'Enter'); await wait(120);
  assert.equal(w.location.hash, '#/prices/price'); assert.equal(labelled(w, 'Cost per item').value, '800');
  assert.equal(card(w, 'Markup and margin on the cost alone').querySelector('.su-main strong').textContent, '1,000.00');
  put(w, s, 'volumetric 50x40x30 8 kg'); assert.equal($(w, '.su-answer strong').textContent, '12 kg');
  key(w, s, 'Enter'); await wait(120);
  assert.equal(w.location.hash, '#/shipping/volume'); assert.match($(w, '.su-main strong').textContent, /^12 kg/);
  put(w, s, 'challan'); key(w, s, 'Enter'); await wait(20); assert.equal(w.location.hash, '#/stock/challan');
  put(w, s, 'zzzz'); assert.match($(w, '.su-none').textContent, /Nothing found/);
  put(w, s, '<img src=x onerror=alert(1)>'); assert.equal($(w, '.su-found img'), null);
  w.close();
});

test('damaged storage does no harm', async () => {
  for (const me of [5, [], { company: 7, tax: ['x'], currency: { a: 1 } }, { constructor: 'x' }, null]) {
    const w = await boot('#/bills/invoice', { me }); await goTo(w, '#/brand/details'); await goTo(w, '#/'); assert.deepEqual(w.problems, [], JSON.stringify(me)); w.close();
  }
});

test('the page allows no outside code and loads each app once', () => {
  assert.match(HTML, /http-equiv="Content-Security-Policy" content="[^"]*script-src 'self'/);
  const src = [...HTML.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(src).size, src.length); assert.ok(src.every(s => !/^(https?:)?\/\//.test(s)));
  assert.equal(src.filter(s => s.startsWith('../../apps/')).length, 45);
});
