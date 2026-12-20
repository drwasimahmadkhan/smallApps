(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'currency-cash-planner', name: 'Currency Cash Planner', tagline: 'Cash to carry per currency',
    features: ['Cash per day and one-off costs for each currency of the trip', 'Safety margin added, then rounded up to notes you can actually get',
      'Rupees needed to buy each currency at your exchange rate', 'Checks the total against the cash limit for leaving Pakistan (enter the current figure)'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const rs = n => 'Rs ' + L.fmtLakh(n, 0);

  /** Cash to carry for one currency: (daily × days + once) plus buffer, rounded up to whole notes. */
  function carry(daily, days, once, bufferPct, note) {
    const need = daily * days + once;
    const withBuffer = need * (1 + bufferPct / 100);
    const notes = Math.ceil(L.round(withBuffer / note, 6));
    return { need, withBuffer, amount: notes * note };
  }

  const spec = {
    inputs: [
      { id: 'cur', label: 'Currencies', type: 'rows', rowName: 'currency', columns: [
        { id: 'code', label: 'Currency', placeholder: 'AED' }, { id: 'rate', label: 'Rs for 1 unit', type: 'number', placeholder: '76.50' },
        { id: 'daily', label: 'Cash per day', type: 'number', placeholder: '150' }, { id: 'days', label: 'Days', type: 'number', placeholder: '5' },
        { id: 'once', label: 'One-off cash (taxi, fees)', type: 'number', value: '0' }, { id: 'note', label: 'Round up to (smallest note)', type: 'number', value: '10' }],
        value: [{ code: 'AED', rate: '76.50', daily: '150', days: '5', once: '200', note: '10' }, { code: 'USD', rate: '280', daily: '60', days: '4', once: '0', note: '20' }] },
      { id: 'buffer', label: 'Safety margin (%)', type: 'number', value: '10' },
      { id: 'usd', label: 'Rs per US dollar (for the limit check)', type: 'number', value: '280' },
      { id: 'limit', label: 'Cash limit when leaving Pakistan (US$, per trip)', type: 'number', value: '5000', help: 'Example figure only: check the current State Bank of Pakistan rule before you travel. Blank = skip the check.' }
    ],
    compute(v) {
      const buffer = L.num(v.buffer, 'Safety margin', { min: 0, max: 200 });
      const usd = L.num(v.usd, 'Rs per US dollar', { positive: true, max: 1e5 });
      const limit = blank(v.limit) ? null : L.num(v.limit, 'Cash limit', { positive: true, max: 1e9 });
      const rows = (v.cur || []).filter(r => ['code', 'rate', 'daily', 'days'].some(k => !blank(r[k])));
      if (!rows.length) L.fail('Add at least one currency.');
      if (rows.length > 20) L.fail('Use at most 20 currencies.');
      const seen = new Set();
      const plan = rows.map((r, i) => {
        const code = String(r.code || '').trim().toUpperCase();
        const who = code || `Currency ${i + 1}`;
        if (!/^[A-Z]{3}$/.test(code)) L.fail(`${who}: enter a 3-letter currency code like AED, USD, SAR or GBP.`);
        if (seen.has(code)) L.fail(`${code} is listed twice. Put all its days on one line.`);
        seen.add(code);
        const rate = L.num(r.rate, `the rupee rate for ${code}`, { positive: true, max: 1e6 });
        const daily = L.num(r.daily, `cash per day in ${code}`, { min: 0, max: 1e9 });
        const days = L.num(r.days, `days in ${code}`, { integer: true, min: 0, max: 366 });
        const once = blank(r.once) ? 0 : L.num(r.once, `one-off cash in ${code}`, { min: 0, max: 1e9 });
        const note = blank(r.note) ? 1 : L.num(r.note, `the smallest note for ${code}`, { positive: true, max: 1e6 });
        const c = carry(daily, days, once, buffer, note);
        return Object.assign({ code, rate, note }, c, { pkr: Math.round(c.amount * rate) }); // whole rupees, so the lines add up to the total
      });
      const totalPkr = L.sum(plan.map(p => p.pkr));
      if (totalPkr > 1e12) L.fail('The total is too large to be cash for a trip. Please check the amounts.');
      const inUsd = totalPkr / usd;
      const items = [{ label: 'Rupees to change in all', value: rs(totalPkr), highlight: true }];
      for (const p of plan) items.push({ label: `Carry in ${p.code}`, value: `${p.code} ${L.fmt(p.amount, p.amount % 1 ? 2 : 0)} (${rs(p.pkr)})` });
      items.push({ label: 'Worth in US dollars', value: 'US$ ' + L.fmt(inUsd, 2) });
      if (limit !== null) {
        items.push({ label: 'Against the cash limit', value: inUsd > limit ? `OVER by US$ ${L.fmt(inUsd - limit, 2)}: carry less cash and use a card for the rest` : `within the US$ ${L.fmt(limit, 0)} limit (US$ ${L.fmt(limit - inUsd, 2)} to spare)` });
      }
      return {
        items,
        table: { caption: `Cash per currency (with a ${L.fmtSmart(buffer)}% margin)`, columns: ['Currency', 'Planned spend', 'With margin', 'Carry (whole notes)', 'Rupees'],
          rows: plan.map(p => [p.code, L.fmt(p.need, 2), L.fmt(p.withBuffer, 2), L.fmt(p.amount, 2), L.fmtLakh(p.pkr, 0)]) },
        note: 'Use the selling rate your money changer quotes today; rates and the State Bank cash limit change. Rupees are rounded to whole rupees.'
      };
    }
  };
  return { meta, spec, carry };
});
