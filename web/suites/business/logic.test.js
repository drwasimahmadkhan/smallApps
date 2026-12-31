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
/** The single app's own result for its defaults with `v` over them, to compare with the suite. */
const alone = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
const item = (r, label) => { const i = r.items.find(x => (label instanceof RegExp ? label.test(x.label) : x.label === label)); assert.ok(i, `no ${label} in ${r.items.map(x => x.label)}`); return i.value; };
const refuses = (fn, re) => assert.throws(fn, e => e.name === 'InputError' && re.test(e.message));

test('every Business app is here, once, and in no other suite', () => {
  const here = Core.appsOf(T.tools), others = new Set(['money', 'health', 'text-writing', 'calculator-converter'].flatMap(id => { const o = require(`../${id}/tools.js`); return Core.appsOf(o.tools, o.meta.apps); }));
  const all = require('../../../catalog/ideas.json').ideas.filter(i => i.platform === 'web' && i.category === 'Business').map(i => i.slug);
  assert.equal(all.length, 45); assert.equal(here.length, 45);
  assert.deepEqual(all.filter(s => !here.includes(s)), []);
  assert.deepEqual(here.filter(s => others.has(s)), []);
  assert.equal(T.tools.length, 13);
});

test('every option of every app can still be set: each input is asked for or comes from a shared box', () => {
  for (const p of parts) {
    assert.equal(p.part.fix, undefined, p.name); assert.equal(p.part.hide, undefined, p.name);
    const me = facts(), asked = new Set(Core.ownInputs(p.part, p.tab, app, me).map(i => i.id));
    const given = Object.keys(p.part.from ? p.part.from(Core.defaults(Core.sharedInputs(p.tab, app), me), {}, me) : {});
    for (const i of app(p.part.app).spec.inputs) assert.ok(asked.has(i.id) || given.includes(i.id), `${p.name}: ${i.id}`);
  }
});

test('every part gives an answer for the example, the same as its single app where nothing is shared', () => {
  for (const p of parts) assert.ok(run(p.name).items.length > 0, p.name);
  // The examples typed once are the apps' own figures, so the sums match the single apps.
  for (const [name, slug] of [['bills/invoice/invoice-generator', 'invoice-generator'], ['bills/quote/quotation-maker', 'quotation-maker'], ['stock/po/purchase-order-generator', 'purchase-order-generator'],
    ['money/loan/loan-amortization-for-business', 'loan-amortization-for-business'], ['staff/payroll/payroll-calculator', 'payroll-calculator'], ['customers/keep/customer-lifetime-value', 'customer-lifetime-value']]) {
    assert.deepEqual(run(name).items.filter(i => !/^Due date|^Valid until|^Deliver by/.test(i.label)), alone(slug).items.filter(i => !/^Due date|^Valid until|^Deliver by/.test(i.label)), name);
  }
});

test('sums worked out by hand', () => {
  // 20 × 350 + 5 × 1,200 = 13,000; 18% tax 2,340; due 15,340.
  const inv = run('bills/invoice/invoice-generator');
  assert.equal(item(inv, 'Total due'), 'Rs 15,340.00'); assert.equal(item(inv, 'Sales tax'), 'Rs 2,340.00');
  // Cost 800 + 200 packing, 25% margin: 1,000 ÷ 0.75 = 1,333.33, with 18% tax 1,573.33, rounded up to 10: 1,580.
  assert.equal(item(run('prices/price/pricing-calculator'), 'Selling price with tax'), '1,580.00');
  // 25% markup on 800 alone: 1,000; margin 200 ÷ 1,000 = 20%.
  const mk = run('prices/price/markup-calculator', { basis: 'markup' });
  assert.equal(item(mk, 'Selling price'), '1,000.00'); assert.equal(item(mk, /^Margin/), '20.00%');
  // Cost 800, sold at 1,000: markup 25%, margin 20%.
  const known = run('prices/price/markup-calculator', null, { mode: 'price', price: '1,000' });
  assert.equal(item(known, /^Markup/), '25.00%'); assert.equal(item(known, /^Margin/), '20.00%');
  // 50 × 40 × 30 cm ÷ 5,000 = 12 kg, more than the 8 kg it weighs.
  const box = run('shipping/volume/volumetric-weight-calculator', null, { boxes: [{ name: 'A', l: '50', w: '40', h: '30', kg: '8', qty: '1' }] });
  assert.equal(item(box, 'Volumetric weight'), '12 kg'); assert.match(item(box, 'Chargeable weight'), /^12 kg/);
  // 50 lakh at 16% for 3 years: 5,000,000 × r ÷ (1 − (1 + r)^−36), r = 0.16 ÷ 12, is 175,785.17.
  assert.equal(item(run('money/loan/loan-amortization-for-business'), 'Monthly installment'), '175,785.17');
  // 250 sales from 10,000 visitors: 2.5%.
  assert.equal(item(run('marketing/funnel/conversion-rate-calculator', null, { visitors: '10,000', sales: '250', steps: [] }), 'Conversion rate'), '2.50%');
});

test('business details typed once start every document, and each can still be changed on its own', () => {
  const more = { company: 'Bilal Electric', address: 'Mall Road, Murree', phone: '0333-1112223', ntn: '', person: 'Bilal Ahmed', title: 'Manager', email: 'bilal@example.com' };
  for (const name of ['bills/invoice/invoice-generator', 'bills/quote/quotation-maker', 'bills/receipt/receipt-generator', 'stock/po/purchase-order-generator', 'stock/challan/delivery-note-generator'])
    assert.match(run(name, null, null, more).text, /^Bilal Electric\nMall Road, Murree\nPhone 0333-1112223\n\n/, name);
  assert.match(run('bills/invoice/invoice-generator').text, /^Al-Noor Traders\nShop 12, Hall Road, Lahore\nPhone 0300-1234567\nNTN 1234567-8\n/);
  assert.match(run('staff/slip/salary-slip-generator', null, null, more).text, /^Bilal Electric\nMall Road, Murree\n\nSALARY SLIP/);
  assert.match(run('prices/list/price-list-maker', null, null, more).text, /^BILAL ELECTRIC\n/);
  assert.match(run('team/job/job-description-generator', null, null, more).text, /bilal@example\.com/);
  assert.match(run('bills/invoice/invoice-generator', null, { seller: 'Other Shop\nKarachi' }, more).text, /^Other Shop\nKarachi\n\n/);
  // The card, letterhead and signature come from the same boxes.
  assert.match(run('brand/details/business-card-maker', null, null, more).text, /Bilal Ahmed[\s\S]*Manager[\s\S]*Bilal Electric/);
  assert.match(run('brand/details/email-signature-generator', null, null, more).text, /Bilal Ahmed[\s\S]*bilal@example\.com/);
  const head = run('brand/details/letterhead-maker', null, null, more).text;
  assert.match(head, /Bilal Electric/); assert.match(head, /Bilal Ahmed/); assert.doesNotMatch(head, /NTN/); // no number typed: none printed, not the app's example
  // Empty details leave the box empty, and the app says what is missing.
  refuses(() => run('bills/invoice/invoice-generator', null, null, { company: '', address: '', phone: '', ntn: '' }), /business name/i);
});

test('the tax rate and currency are typed once', () => {
  const more = { tax: '0', currency: '$' };
  assert.equal(item(run('bills/invoice/invoice-generator', null, null, more), 'Total due'), '$ 13,000.00');
  assert.equal(item(run('stock/po/purchase-order-generator', null, null, more), 'PO total'), '$ 56,140.00');
  // 1,000 ÷ 0.75 = 1,333.33 with no tax, rounded up to 10.
  assert.equal(item(run('prices/price/pricing-calculator', null, null, more), 'Selling price with tax'), '1,340.00');
  assert.match(item(run('money/pl/profit-and-loss-statement', null, null, more), 'Net profit'), /^\$ 228,000\.00/);
});

test('one cost and one target feed both the selling price and the markup', () => {
  const s = { cost: '1,200', basis: 'margin', pct: '40' };
  assert.equal(item(run('prices/price/markup-calculator', s), 'Selling price'), '2,000.00');           // 1,200 ÷ 0.6
  assert.equal(item(run('prices/price/pricing-calculator', s, { extra: '0', tax: '0', round: '0' }), 'Selling price with tax'), '2,000.00');
});

test('fields that do not matter are hidden, and never change the answer', () => {
  const qr = find('codes/qr/qr-code-generator').part;
  assert.equal(Core.shown(qr, 'ssid', { kind: 'url' }), false); assert.equal(Core.shown(qr, 'content', { kind: 'wifi' }), false);
  assert.equal(Core.shown(qr, 'password', { kind: 'wifi', security: 'nopass' }), false);
  const wifi = run('codes/qr/qr-code-generator', null, { kind: 'wifi', content: 'https://ignored.example', ssid: 'Shop', password: 'secret12' });
  assert.equal(item(wifi, 'Contains'), 'WIFI:T:WPA;S:Shop;P:••••••;;');
  assert.deepEqual(run('bills/receipt/receipt-generator', null, { method: 'cash', reference: 'CHQ-9' }), run('bills/receipt/receipt-generator', null, { method: 'cash', reference: '' }));
  assert.equal(Core.shown(find('prices/price/markup-calculator').part, 'price', { mode: 'pct' }), false);
});

test('a QR code, a barcode and a business card are also shown as a picture to download', () => {
  for (const name of ['codes/qr/qr-code-generator', 'codes/barcode/barcode-generator', 'brand/details/business-card-maker']) {
    const r = run(name);
    assert.match(r.svg, /^<svg /, name); assert.equal(r.svgDownload, true, name); assert.match(r.svgFilename, /\.svg$/, name);
  }
  assert.equal(run('codes/qr/qr-code-generator', null, { output: 'blocks' }).svgDownload, false); // the text box holds blocks: the picture is only a preview
});

test('bad input is answered with a friendly message', () => {
  refuses(() => run('prices/price/pricing-calculator', { cost: 'abc' }), /valid number for Cost per item/);
  refuses(() => run('codes/qr/qr-code-generator', null, { kind: 'url', content: '' }), /Type the link/);
  refuses(() => run('shipping/volume/volumetric-weight-calculator', null, { boxes: [{ name: 'A', l: '50', w: '40', h: '30', kg: '', qty: '1' }] }), /actual weight/);
  refuses(() => run('bills/invoice/invoice-generator', null, { items: [] }), /at least one item/);
});

test('the search box answers short requests from the apps themselves', () => {
  const a = q => A.answer(q);
  assert.equal(a('markup 25% on 800').value, 'Sell at 1,000.00'); assert.equal(a('800 with 25% markup').value, 'Sell at 1,000.00');
  assert.equal(a('margin 30% on cost 1200').value, 'Sell at 1,714.29');                      // 1,200 ÷ 0.7
  assert.equal(a('cost 800 price 1000').value, 'Margin 20.00%'); assert.equal(a('bought at 800 sold at 1000').extra, 'Markup 25.00% · profit 200.00');
  assert.equal(a('volumetric 50x40x30 8 kg').value, '12 kg'); assert.match(a('volumetric 50x40x30').extra, /Add the weight/);
  assert.equal(a('loan 50 lakh 16% 3 years').value, '175,785.17 a month');
  assert.equal(a('roas 50000 200000').value, 'ROAS 4.00x'); assert.equal(a('roas spend 50k revenue 2 lakh').value, 'ROAS 4.00x');
  assert.equal(a('conversion 250 of 10000').value, '2.50%'); assert.equal(a('250 sales from 10000 visitors').value, '2.50%');
  assert.equal(a('qr https://example.com').extra, 'https://example.com'); assert.equal(a('qr code for 0300-1234567').go.params.kind, 'phone');
  assert.match(a('barcode SKU-1').value, /^Code 128/);
  assert.equal(a('names for tiffin service').go.params.keywords, 'tiffin, service');
  assert.equal(a('markup 25% on abc'), null);
  assert.equal(a('qr '), null);
  for (const q of ['', 'invoice', 'stock', 'x'.repeat(201)]) assert.equal(a(q), null, q);
  // Every page an answer opens is a real tab, and every value it fills is a field there.
  for (const q of T.EXAMPLES.concat('cost 800 price 1000', 'conversion 250 of 10000', 'barcode SKU-1', 'business names chai, fresh')) {
    const { path, params } = a(q).go, [id, tab] = path.split('/'), t = T.tools.find(x => x.id === id).tabs.find(x => x.id === tab), me = facts();
    const ids = Core.sharedInputs(t, app).map(i => i.id).concat(...t.parts.map(p => Core.ownInputs(p, t, app, me).map(i => i.id)));
    for (const k of Object.keys(params)) assert.ok(ids.includes(k), `${q}: ${k}`);
  }
});

test('tools are found by what people call them', () => {
  const first = q => Core.search(T.tools, q)[0].path;
  assert.equal(first('invoice'), 'bills'); assert.equal(first('receipt'), 'bills/receipt'); assert.equal(first('challan'), 'stock/challan'); assert.equal(first('payslip'), 'staff/slip');
  assert.equal(first('crm'), 'customers/contacts'); assert.equal(first('emi'), 'money/loan'); assert.equal(first('visiting card'), 'brand');
  assert.equal(first('swot'), 'plan/swot'); assert.equal(first('menu'), 'restaurant/menu'); assert.equal(first('inventory'), 'stock/stock'); assert.equal(first('courier'), 'shipping/courier'); assert.equal(first('qr'), 'codes');
});
