(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'currency-converter-offline-rates', name: 'Currency Converter (offline rates)', tagline: 'Convert between currencies with editable rates',
    features: ['Works with no internet: you type or paste the rates', 'Convert between any two listed currencies through your base currency', 'Bank or exchange margin taken off the result', 'The amount in every listed currency at once']
  };

  const NUM_RE = /^[-+]?(\d[\d,]*\.?\d*|\.\d+)$/;
  function dec(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !NUM_RE.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, opts);
  }

  function code(text, label) {
    const c = String(text || '').trim().toUpperCase();
    if (!/^[A-Z]{3}$/.test(c)) L.fail(`${label} must be a 3-letter currency code such as USD or PKR.`);
    return c;
  }

  /**
   * Rates text: one line per currency, "USD = 280" meaning 1 USD = 280 units of the base currency.
   * Also accepts "1 USD = 280 PKR", "USD: 280" and "USD 280". Returns a Map code -> value in base.
   */
  function parseRates(text, base) {
    const map = new Map([[base, 1]]);
    L.lines(text).forEach((raw, i) => {
      const line = raw.replace(/#.*$/, '').trim();
      if (!line) return;
      const m = /^(?:1\s+)?([A-Za-z]{3})\s*(?:=|:|\s)\s*([^\s]+)(?:\s+([A-Za-z]{3}))?$/.exec(line);
      if (!m) L.fail(`Rates line ${i + 1}: write it as  USD = 280  (1 USD in ${base}).`);
      const c = m[1].toUpperCase();
      if (m[3] && m[3].toUpperCase() !== base) L.fail(`Rates line ${i + 1}: every rate must be in ${base}, the base currency.`);
      const rate = dec(m[2], `the ${c} rate`, { positive: true, max: 1e9 });
      if (c === base) { if (rate !== 1) L.fail(`Rates line ${i + 1}: ${base} is the base currency, so its rate is 1.`); return; }
      if (map.has(c)) L.fail(`Rates line ${i + 1}: ${c} is listed twice.`);
      map.set(c, rate);
    });
    return map;
  }

  /** amount of `from` in `to`, before and after a margin (percent kept by the bank). */
  function convert(amount, from, to, rates, marginPct) {
    const rate = rates.get(from) / rates.get(to);
    const gross = amount * rate;
    return { rate, gross, margin: gross * marginPct / 100, net: gross * (1 - marginPct / 100) };
  }

  function fmtRate(x) { return L.fmtSmart(x, x < 0.01 ? 10 : x < 1 ? 6 : 4); }

  const spec = {
    inputs: [
      { id: 'amount', label: 'Amount', type: 'number', value: '100' },
      { id: 'from', label: 'From (currency code)', type: 'text', value: 'USD' },
      { id: 'to', label: 'To (currency code)', type: 'text', value: 'PKR' },
      { id: 'base', label: 'Base currency of your rates', type: 'text', value: 'PKR' },
      { id: 'rates', label: 'Rates: 1 unit = how much base currency (one per line)', type: 'textarea', rows: 8, value: 'USD = 280\nEUR = 305\nGBP = 355\nSAR = 74.6\nAED = 76.2\nCNY = 39', help: 'Example rates only, not today\'s. Copy current rates from your bank or the open market before you rely on the result.' },
      { id: 'margin', label: 'Bank or exchange margin (%)', type: 'number', value: '0', help: 'Percent the bank keeps. 0 for the plain rate.' }
    ],
    compute(v) {
      const amount = dec(v.amount, 'Amount', { min: 0, max: 1e13 });
      const base = code(v.base, 'Base currency');
      const from = code(v.from, 'From');
      const to = code(v.to, 'To');
      const rates = parseRates(v.rates, base);
      for (const c of [from, to]) if (!rates.has(c)) L.fail(`${c} is not in your rates. Add a line like  ${c} = 1.23  (1 ${c} in ${base}).`);
      const margin = dec(v.margin === '' ? '0' : v.margin, 'Margin', { min: 0, max: 50 });
      const r = convert(amount, from, to, rates, margin);
      const items = [
        { label: `${L.fmt(amount)} ${from} in ${to}`, value: `${L.fmt(margin ? r.net : r.gross)} ${to}` },
        { label: 'Rate used', value: `1 ${from} = ${fmtRate(r.rate)} ${to}` },
        { label: 'Inverse rate', value: `1 ${to} = ${fmtRate(1 / r.rate)} ${from}` }
      ];
      if (margin) items.splice(1, 0, { label: `Before the ${L.fmtSmart(margin, 2)}% margin`, value: `${L.fmt(r.gross)} ${to} (margin ${L.fmt(r.margin)} ${to})` });
      return {
        items,
        table: {
          caption: `${L.fmt(amount)} ${from} in every listed currency (no margin)`,
          columns: ['Currency', 'Amount', `1 ${from} =`],
          rows: [...rates.keys()].sort().map(c => [c, L.fmt(convert(amount, from, c, rates, 0).gross), fmtRate(rates.get(from) / rates.get(c))])
        },
        note: 'Rates are only what you enter. Cross rates (for example USD to EUR) go through the base currency, so real cross rates may differ slightly.'
      };
    }
  };
  return { meta, spec, parseRates, convert };
});
