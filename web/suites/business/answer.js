// Instant answers for the Business Desk: "markup 25% on 800", "cost 800 price 1000", "volumetric 50x40x30 8 kg",
// "loan 50 lakh 16% 3 years", "roas 50000 200000", "conversion 250 of 10000", "qr https://example.com", "barcode SKU-1".
// Each answer comes from the tested compute of the single app that does it.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/suite-core.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteAnswer = factory(root.SuiteCore, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (Core, app) {
  'use strict';
  /** The app's result for its own defaults with `v` over them. */
  const run = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
  const item = (r, re) => { const i = r.items.find(x => re.test(x.label)); return i ? String(i.value) : ''; };
  const say = (title, value, extra, path, params) => ({ kind: 'text', title, value, extra: extra || '', go: path ? { path, params } : null });
  /** An amount as typed: 5000, 5,000, Rs 5000, 50k, 2.5 lakh, 1 crore. */
  const AMOUNT = '(?:rs\\.?\\s*)?(\\d[\\d,]*(?:\\.\\d+)?(?:\\s*(?:k|thousand|lakhs?|lacs?|crores?|cr|million|mn))?)';
  const amount = typed => String(Core.readAmount(typed.trim()));
  const PCT = '(\\d+(?:\\.\\d+)?)\\s*%';

  // Each rule: a pattern over the whole text (case ignored) and what to answer. The first that matches answers.
  const RULES = [
    // markup 25% on 800; margin 30% on cost 1200; 800 with 25% markup
    [new RegExp(`^(?:(markup|margin)\\s+(?:of\\s+)?${PCT}\\s+(?:on|of|over)\\s+(?:cost\\s+(?:of\\s+)?)?${AMOUNT}|(?:cost\\s+)?${AMOUNT}\\s+(?:with|at|plus|\\+)\\s+${PCT}\\s+(markup|margin))$`, 'i'), m => {
      const kind = (m[1] || m[6]).toLowerCase(), pct = m[2] || m[5], cost = amount(m[3] || m[4]);
      const r = run('markup-calculator', { mode: 'pct', cost, pct, kind });
      return say(`${pct}% ${kind} on ${m[3] || m[4]}`, 'Sell at ' + item(r, /^Selling price/), `Profit ${item(r, /^Profit/)} · markup ${item(r, /^Markup/)} · margin ${item(r, /^Margin/)}`, 'prices/price', { cost, pct, basis: kind, mode: 'pct' });
    }],
    // cost 800 price 1000; bought at 800 sold at 1000; margin 800 1000
    [new RegExp(`^(?:(?:cost|bought(?:\\s+(?:at|for))?)\\s+${AMOUNT}\\s+(?:price|sold(?:\\s+(?:at|for))?|sell(?:ing)?(?:\\s+price)?(?:\\s+(?:at|for))?)\\s+${AMOUNT}|(?:margin|markup|profit)\\s+(?:on\\s+)?(?:cost\\s+)?${AMOUNT}\\s+(?:price\\s+|to\\s+|and\\s+)?${AMOUNT})$`, 'i'), m => {
      const cost = amount(m[1] || m[3]), price = amount(m[2] || m[4]);
      const r = run('markup-calculator', { mode: 'price', cost, price });
      return say(`Cost ${m[1] || m[3]}, price ${m[2] || m[4]}`, 'Margin ' + item(r, /^Margin/), `Markup ${item(r, /^Markup/)} · profit ${item(r, /^Profit/)}`, 'prices/price', { cost, mode: 'price', price });
    }],
    // volumetric 50x40x30; volumetric weight 20 x 15 x 10 in 3 kg
    [/^(?:vol(?:umetric)?|dim(?:ensional)?|chargeable)(?:\s+weight)?\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*[x×*]\s*(\d+(?:\.\d+)?)\s*[x×*]\s*(\d+(?:\.\d+)?)\s*(cm|in(?:ch(?:es)?)?|")?(?:\s+(?:and\s+|weighs?\s+)?(\d+(?:\.\d+)?)\s*kgs?)?$/i, m => {
      const unit = m[4] && !/^cm$/i.test(m[4]) ? 'in' : 'cm', box = { name: 'Box', l: m[1], w: m[2], h: m[3], kg: m[5] || '', qty: '1' };
      const r = run('volumetric-weight-calculator', { boxes: [Object.assign({}, box, { kg: m[5] || '0.001' })], unit }); // without a weight, only the size counts
      return say(`${m[1]} × ${m[2]} × ${m[3]} ${unit}`, item(r, /^Volumetric weight/), m[5] ? `Charged ${item(r, /^Chargeable/)} (actual ${m[5]} kg)` : 'At 5,000 cm³ a kg. Add the weight, like 8 kg, to see what is charged.', 'shipping/volume', { boxes: JSON.stringify([box]), unit });
    }],
    // loan 50 lakh 16% 3 years; business loan 2 crore at 14% for 5 years
    [new RegExp(`^(?:business\\s+)?(?:loan|finance)\\s+(?:of\\s+)?${AMOUNT}\\s+(?:at\\s+)?${PCT}\\s+(?:for\\s+)?(\\d+(?:\\.\\d+)?)\\s*(?:years?|yrs?|y)$`, 'i'), m => {
      const v = { amount: amount(m[1]), rate: m[2], years: m[3] }, r = run('loan-amortization-for-business', v);
      return say(`Loan ${m[1]} at ${m[2]}% for ${m[3]} years`, item(r, /installment$/i) + ' a month', 'Total interest ' + item(r, /^Total interest/), 'money/loan', v);
    }],
    // roas 50000 200000; roas spend 50k revenue 2 lakh
    [new RegExp(`^(?:roas|roi|ad\\s+(?:roas|roi|spend))\\s+(?:spend\\s+)?${AMOUNT}\\s+(?:revenue\\s+|sales\\s+|to\\s+)?${AMOUNT}$`, 'i'), m => {
      const ad = { name: 'Ads', spend: amount(m[1]), revenue: amount(m[2]), orders: '' }, r = run('ad-spend-roi-roas', { ads: [ad] });
      return say(`Spend ${m[1]}, revenue ${m[2]}`, 'ROAS ' + item(r, /^ROAS/), `ROI ${item(r, /^ROI/)} · break-even ROAS ${item(r, /^Break-even/)} at 40% margin`, 'marketing/ads', { ads: JSON.stringify([ad]) });
    }],
    // conversion 250 of 10000; 250 sales from 10000 visitors
    [new RegExp(`^(?:conversion(?:\\s+rate)?\\s+${AMOUNT}\\s+(?:of|from|out\\s+of|in|/)\\s+${AMOUNT}(?:\\s+visitors?)?|${AMOUNT}\\s+(?:sales|orders)\\s+(?:of|from|out\\s+of|in)\\s+${AMOUNT}\\s+visit(?:or)?s)$`, 'i'), m => {
      const v = { sales: amount(m[1] || m[3]), visitors: amount(m[2] || m[4]) }, r = run('conversion-rate-calculator', Object.assign({ steps: [], revenue: '', target: '' }, v));
      return say(`${m[1] || m[3]} sales from ${m[2] || m[4]} visitors`, item(r, /^Conversion rate/), item(r, /^Visitors per sale/) + ' visitors per sale', 'marketing/funnel', v);
    }],
    // qr https://example.com; qr code for 0300-1234567
    [/^qr(?:\s+code)?\s+(?:for\s+)?(.+)$/i, m => {
      const content = m[1].trim(), kind = /^(?:https?:\/\/|www\.)/i.test(content) ? 'url' : /^\+?[\d\s()-]{7,}$/.test(content) ? 'phone' : 'text';
      const r = run('qr-code-generator', { kind, content });
      return say('QR code for ' + content, item(r, /^QR code/), item(r, /^Contains/), 'codes/qr', { kind, content });
    }],
    [/^bar\s?code\s+(?:for\s+)?(.+)$/i, m => {
      const t = m[1].trim(), r = run('barcode-generator', { text: t });
      return say('Barcode for ' + t, item(r, /^Barcode/), item(r, /^Printed size/), 'codes/barcode', { text: t });
    }],
    // business names chai, fresh; names for tiffin service
    [/^(?:business\s+)?names?\s+(?:ideas?\s+)?(?:for|with|from)\s+(.+)$|^business\s+names?\s+(.+)$/i, m => {
      const typed = (m[1] || m[2]).trim(), keywords = /,/.test(typed) ? typed : typed.split(/\s+(?:and\s+|&\s+)?/).join(', '), r = run('business-name-generator', { keywords }), seed = (/^\d+/.exec(item(r, /^Seed/)) || [''])[0];
      return say('Names from ' + typed, item(r, /^Name ideas/).split(', ').slice(0, 6).join(', '), 'Open for the whole list', 'plan/names', { keywords, seed });
    }]
  ];

  /** { kind, title, value, extra, go } or null, as shown under the search box. go: the page that shows it in full. */
  function answer(typed) {
    const s = String(typed).trim().replace(/[?]+$/, '');
    if (!s || s.length > 200) return null;
    for (const [re, make] of RULES) {
      const m = re.exec(s);
      if (!m) continue;
      try { const a = make(m); if (a) return a; } catch (e) { if (e.name !== 'InputError') throw e; return { kind: 'problem', title: e.message }; }
    }
    return null;
  }
  return { answer };
});
