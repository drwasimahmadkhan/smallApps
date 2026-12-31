// Instant answers for the Money suite: "loan 10 lakh 12% 5 years", "zakat on 10 lakh", "tax on 2 lakh salary".
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), require('../../shared/suite-core.js'), require('../../shared/suite-math.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteAnswer = factory(root.SmallLib, root.SuiteCore, root.SuiteMath, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, Core, M, app) {
  'use strict';
  const SIZE = 'thousand|hazaa?r|lakhs?|lacs?|crores?|cr|million|mn|arab|billion|bn|k';
  const AMOUNT = new RegExp(`(?:rs\\.?|pkr)?\\s*((?:\\d[\\d,]*(?:\\.\\d+)?\\s*(?:${SIZE})\\b\\s*(?:and\\s+)?)+(?:\\d[\\d,]*)?|\\d[\\d,]*(?:\\.\\d+)?)`, 'i');
  const RATE = /(\d+(?:\.\d+)?)\s*(?:%|percent\b|per\s?cent\b)/i, TIME = /(\d+(?:\.\d+)?)\s*(years?|yrs?|saal|months?|mahin[ae]y?|mo|y|m)\b/i;
  const group = n => L.fmtSmart(n, 2), money = n => 'Rs ' + group(n);
  const fields = (slug, more) => Object.assign(Core.defaults(app(slug).spec.inputs), more);
  const value = (r, label) => { const i = r.items.find(x => label.test(x.label)); return i ? i.value.replace(/\.00$/, '') : ''; };

  /** Takes the rate, the time and then the amount out of a sentence: { rate, months, amount, rest }; what is missing is null. */
  function read(text) {
    let s = ' ' + text + ' ', rate = null, months = null, amount = null, m = RATE.exec(s);
    if (m) { rate = Number(m[1]); s = s.replace(m[0], ' '); }
    m = TIME.exec(s);
    if (m) { months = Math.round(Number(m[1]) * (/^m/i.test(m[2]) ? 1 : 12)); s = s.replace(m[0], ' '); }
    m = AMOUNT.exec(s);
    if (m) { const n = Number(String(Core.readAmount(m[1].trim())).replace(/,/g, '')); if (Number.isFinite(n)) { amount = n; s = s.replace(m[0], ' '); } }
    return { rate, months, amount, rest: s.toLowerCase().trim() };
  }
  const inAYear = months => (months % 12 ? `${months} months` : `${months / 12} year${months === 12 ? '' : 's'}`);
  const extra = (...parts) => parts.filter(Boolean).join(' · ');
  const say = (title, value, more, path, params) => ({ kind: 'money', title, value, extra: more, go: { path, params } });

  function loan(q) {
    const years = q.months % 12 === 0, v = { amount: String(q.amount), rate: String(q.rate), tenure: String(years ? q.months / 12 : q.months), unit: years ? 'years' : 'months' };
    const r = app('loan-emi-calculator').spec.compute(fields('loan-emi-calculator', v));
    return say(`${money(q.amount)} at ${q.rate}% for ${inAYear(q.months)}`, `Rs ${value(r, /^Monthly inst/)} a month`, extra(`Interest in all: Rs ${value(r, /^Total interest/)}`, 'reducing balance'), 'loan/loan', v);
  }
  function zakat(q, me) {
    const r = app('zakat-calculator').spec.compute(fields('zakat-calculator', { cash: String(q.amount), business: '0', receivables: '0', investments: '0', gold: '0', silver: '0', debts: '0', silverRate: me.silverRate || '4,700', silverRateUnit: 'tola', standard: 'silver' }));
    const nisab = `Nisab: Rs ${value(r, /^Nisab/)}, at Rs ${me.silverRate || '4,700'} a tola of silver`;
    return value(r, /^Above/) === 'Yes' ? say(`Zakat on ${money(q.amount)}`, `Rs ${value(r, /^Zakat/)}`, extra('2.5%, once held for a lunar year', nisab), 'wealth/own') : say(`Zakat on ${money(q.amount)}`, 'None due', extra('Below the nisab', nisab), 'wealth/own');
  }
  function tax(q, me, text) {
    const yearly = /year|annual|saal|p\.?a\b/i.test(text), v = { salary: String(yearly ? q.amount / 12 : q.amount) };
    const r = app('income-tax-estimator-pakistan').spec.compute(fields('income-tax-estimator-pakistan', { salary: String(q.amount), period: yearly ? 'year' : 'month', bonus: '0', surcharge: '0', slabs: me.slabs || app('income-tax-estimator-pakistan').EXAMPLE_SLABS }));
    return say(`Income tax on a salary of ${money(q.amount)} a ${yearly ? 'year' : 'month'}`, `${value(r, /^Tax per month/)} a month`, extra(`${value(r, /^Tax for the year/)} a year`, `${value(r, /take-home/)} a month left after tax`), 'salary/tax', v);
  }
  function save(q) {
    const date = L.addMonths(L.parseDate(L.todayISO(), 'today'), q.months).toISOString().slice(0, 10), v = { goal: String(q.amount), saved: '0', date, rate: String(q.rate || 0) };
    const r = app('savings-goal-tracker').spec.compute(v);
    return say(`Save ${money(q.amount)} in ${inAYear(q.months)}`, `Rs ${value(r, /^Save every/)} a month`, q.rate ? `With a return of ${q.rate}% a year` : '', 'goals/goal', v);
  }
  function grow(q) {
    const v = { principal: String(q.amount), deposit: '0', rate: String(q.rate), years: String(q.months / 12) };
    const r = app('compound-interest-calculator').spec.compute(fields('compound-interest-calculator', v));
    return say(`${money(q.amount)} at ${q.rate}% for ${inAYear(q.months)}`, `Rs ${value(r, /^Final/)}`, extra(`Growth: Rs ${value(r, /^Interest/)}`, 'added monthly'), 'grow/plan', v);
  }
  function currency(text, me) {
    const m = /^(.+?)\s*\b([a-z]{3})\s+(?:to|in|into)\s+([a-z]{3})$/i.exec(text), n = m && Number(String(Core.readAmount(m[1].trim())).replace(/,/g, ''));
    if (!m || !Number.isFinite(n)) return null;
    const rates = me.rates || app('currency-converter-offline-rates').spec.inputs.find(i => i.id === 'rates').value, v = { amount: String(n), from: m[2].toUpperCase(), to: m[3].toUpperCase() };
    const known = new RegExp(`^\\s*(PKR|${rates.split('\n').map(l => l.split(/[=:\s]/)[0].trim()).filter(c => /^[A-Z]{3}$/i.test(c)).join('|')})\\s*$`, 'i');
    if (!known.test(v.from) || !known.test(v.to)) return null;
    const r = app('currency-converter-offline-rates').spec.compute(fields('currency-converter-offline-rates', Object.assign({ rates, margin: '0' }, v)));
    return say(`${group(n)} ${v.from}`, r.items[0].value, `At the rate kept here (${r.items[1].value}). Check today's rate.`, 'share/currency', v);
  }

  /** { kind, title, value, extra, go } or null, as shown under the search box. `me` holds what the person entered once. */
  function answer(text, me) {
    const s = String(text).trim().replace(/[?]+$/, ''), mine = me || {};
    if (!s || s.length > 200 || !/\d/.test(s)) return null;
    try {
      const change = currency(s, mine);
      if (change) return change;
      const q = read(s);
      if (q.amount !== null) {
        const w = q.rest;
        if (/\bzakat\b/.test(w)) return zakat(q, mine);
        if (/\b(loan|emi|qarz|financ\w*|mortgage|inst\w*)\b/.test(w)) return q.rate !== null && q.months ? loan(q) : null;
        if (/\b(tax|salary|tankhwah?)\b/.test(w) && !/\b(sales|gst|vat)\b/.test(w)) return tax(q, mine, s);
        if (/\b(save|saving|goal|jama)\b/.test(w)) return q.months ? save(q) : null;
        if (q.rate !== null && q.months >= 12 && q.months % 12 === 0 && /^(at|for|in|after|grows?|invest\w*|deposit|on|\s)*$/.test(w)) return grow(q);
        // A bare amount: "1.5 crore" in digits, 1500000 in words.
        if (w === '' && q.rate === null && q.months === null && !M.looksLikeMath(s)) {
          const words = Core.inWords(q.amount), typed = /[a-z]{2}/i.test(s.replace(/^(rs\.?|pkr)/i, '')) || /k$/i.test(s);
          return typed ? { kind: 'money', title: s, value: money(q.amount), extra: words && words !== s.toLowerCase() ? words : '', go: null } : words ? { kind: 'money', title: money(q.amount), value: words, extra: '', go: null } : null;
        }
      }
      // Sums may hold amounts in words: 15% of 2 lakh.
      const sum = s.replace(new RegExp(`\\d[\\d,]*(?:\\.\\d+)?\\s*(?:${SIZE})\\b`, 'gi'), x => String(Core.readAmount(x)));
      if (M.looksLikeMath(sum)) { const n = M.evaluate(sum); return { kind: 'math', title: s, value: M.show(n), extra: Core.inWords(n), go: null }; }
    } catch (e) { if (e.name !== 'InputError') throw e; }
    return null;
  }
  return { answer, read };
});
