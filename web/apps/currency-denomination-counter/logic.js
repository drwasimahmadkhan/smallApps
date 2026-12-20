(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'currency-denomination-counter',
    name: 'Currency Denomination Counter',
    tagline: 'Count cash by note and coin to a grand total',
    features: ['Every Pakistani rupee note and coin, including the Rs 75 note', 'Grand total in figures and in words (lakh and crore)',
      'Separate note and coin counts', 'Checks the count against the amount you expected (cash drawer, deposit slip)']
  };

  const DENOMS = [
    { id: 'n5000', label: 'Rs 5,000 notes', value: 5000, kind: 'note' },
    { id: 'n1000', label: 'Rs 1,000 notes', value: 1000, kind: 'note' },
    { id: 'n500', label: 'Rs 500 notes', value: 500, kind: 'note' },
    { id: 'n100', label: 'Rs 100 notes', value: 100, kind: 'note' },
    { id: 'n75', label: 'Rs 75 notes (commemorative)', value: 75, kind: 'note' },
    { id: 'n50', label: 'Rs 50 notes', value: 50, kind: 'note' },
    { id: 'n20', label: 'Rs 20 notes', value: 20, kind: 'note' },
    { id: 'n10', label: 'Rs 10 notes', value: 10, kind: 'note' },
    { id: 'c10', label: 'Rs 10 coins', value: 10, kind: 'coin' },
    { id: 'c5', label: 'Rs 5 coins', value: 5, kind: 'coin' },
    { id: 'c2', label: 'Rs 2 coins', value: 2, kind: 'coin' },
    { id: 'c1', label: 'Rs 1 coins', value: 1, kind: 'coin' }
  ];

  const ONES = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen'];
  const TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety'];

  function below100(n) { return n < 20 ? ONES[n] : TENS[Math.floor(n / 10)] + (n % 10 ? '-' + ONES[n % 10] : ''); }

  /** Whole number in words using the South Asian system (thousand, lakh, crore). */
  function inWords(n) {
    if (!Number.isSafeInteger(n) || n < 0) L.fail('The total is too large to write in words.');
    if (n === 0) return 'zero';
    const parts = [];
    const crore = Math.floor(n / 1e7);
    let rest = n % 1e7;
    if (crore) parts.push(inWords(crore) + ' crore');
    const lakh = Math.floor(rest / 1e5); rest %= 1e5;
    if (lakh) parts.push(below100(lakh) + ' lakh');
    const thousand = Math.floor(rest / 1000); rest %= 1000;
    if (thousand) parts.push(below100(thousand) + ' thousand');
    const hundred = Math.floor(rest / 100); rest %= 100;
    if (hundred) parts.push(ONES[hundred] + ' hundred');
    if (rest) parts.push(below100(rest));
    return parts.join(' ');
  }

  /** Blank means none; anything else must be a whole number of pieces. */
  function pieces(x, label) {
    if (String(x === undefined || x === null ? '' : x).trim() === '') return 0;
    return L.num(x, label, { integer: true, min: 0, max: 10000000 });
  }

  function count(v) {
    const rows = DENOMS.map(d => { const n = pieces(v[d.id], d.label); return { ...d, count: n, amount: n * d.value }; });
    const total = L.sum(rows.map(r => r.amount));
    return { rows, total, notes: L.sum(rows.filter(r => r.kind === 'note').map(r => r.count)), coins: L.sum(rows.filter(r => r.kind === 'coin').map(r => r.count)),
      noteAmount: L.sum(rows.filter(r => r.kind === 'note').map(r => r.amount)), coinAmount: L.sum(rows.filter(r => r.kind === 'coin').map(r => r.amount)) };
  }

  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);

  const spec = {
    inputs: DENOMS.map(d => ({ id: d.id, label: d.label, type: 'number', value: { n5000: '2', n1000: '13', n500: '7', n100: '25', n50: '4', n20: '10', n10: '6', c10: '12', c5: '9', c2: '3', c1: '4' }[d.id] || '' }))
      .concat([{ id: 'expected', label: 'Amount you expected (optional, Rs)', type: 'number', value: '' }]),
    compute(v) {
      const r = count(v);
      const items = [
        { label: 'Grand total', value: 'Rs ' + L.fmt(r.total, 0), highlight: true },
        { label: 'In words', value: cap(inWords(r.total)) + ' rupees only' },
        { label: 'Notes', value: `${L.fmt(r.notes, 0)} notes = Rs ${L.fmt(r.noteAmount, 0)}` },
        { label: 'Coins', value: `${L.fmt(r.coins, 0)} coins = Rs ${L.fmt(r.coinAmount, 0)}` }
      ];
      if (String(v.expected === undefined || v.expected === null ? '' : v.expected).trim() !== '') {
        const exp = L.num(v.expected, 'Expected amount', { min: 0, max: 1e12 });
        const d = r.total - exp;
        items.splice(1, 0, { label: 'Against expected Rs ' + L.fmtSmart(exp, 2), value: Math.abs(d) < 0.005 ? 'Matches exactly' : d < 0 ? `Short by Rs ${L.fmtSmart(-d, 2)}` : `Over by Rs ${L.fmtSmart(d, 2)}` });
      }
      const used = r.rows.filter(x => x.count > 0);
      return {
        items,
        table: { caption: 'Count by denomination', columns: ['Denomination', 'Pieces', 'Amount (Rs)'],
          rows: (used.length ? used : r.rows).map(x => [x.label, L.fmt(x.count, 0), L.fmt(x.amount, 0)]).concat([['Total', L.fmt(r.notes + r.coins, 0), L.fmt(r.total, 0)]]) },
        note: 'Leave a box empty for none. Pieces must be whole numbers.'
      };
    }
  };
  return { meta, spec, inWords, count, DENOMS };
});
