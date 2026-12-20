(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'tenant-rent-tracker', name: 'Tenant Rent Tracker', tagline: 'Rent paid and due per tenant',
    features: ['Several tenants, each with their own rent and start month', 'Yearly rent increase applied on each tenancy anniversary', 'Log every payment, in any amount', 'Rent due, paid, arrears or advance per tenant up to any month']
  };

  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  function month(s, label) {
    const m = /^(\d{4})-(\d{2})$/.exec(String(s || '').trim());
    if (!m || +m[2] < 1 || +m[2] > 12) L.fail(`Enter ${label} as YYYY-MM, for example 2026-01.`);
    if (+m[1] < 1950 || +m[1] > 2200) L.fail(`${L.sentence(label)} must be between the years 1950 and 2200.`);
    return +m[1] * 12 + (+m[2] - 1);
  }
  const mName = k => `${L.MONTHS[k % 12].slice(0, 3)} ${Math.floor(k / 12)}`;
  const rs = n => 'Rs ' + L.fmt(n, 0);

  /** Rent due from the start month up to and including month `upTo` (both as year*12+month). The rent rises by pct each full year, rounded to whole rupees. */
  function rentDue(rent, pct, start, upTo) {
    const months = upTo - start + 1;
    let total = 0, r = rent;
    for (let k = 0; k < months; k++) {
      if (k > 0 && k % 12 === 0) r = Math.round(r * (1 + pct / 100));
      total += r;
    }
    return { months: Math.max(0, months), total, now: r };
  }

  const spec = {
    inputs: [
      { id: 'tenants', label: 'Tenants', type: 'rows', rowName: 'tenant', columns: [
        { id: 'name', label: 'Tenant / unit', placeholder: 'Flat 1 - Kashif' },
        { id: 'rent', label: 'Monthly rent (Rs)', type: 'number' },
        { id: 'start', label: 'First month of rent (YYYY-MM)', placeholder: '2026-01' },
        { id: 'rise', label: 'Yearly increase %', type: 'number', value: '10' }],
        value: [
          { name: 'Flat 1 - Kashif', rent: '35000', start: '2025-07', rise: '10' },
          { name: 'Flat 2 - Naila', rent: '28000', start: '2026-03', rise: '10' },
          { name: 'Shop - Rehman Traders', rent: '60000', start: '2026-10', rise: '0' }] },
      { id: 'payments', label: 'Payments received', type: 'rows', rowName: 'payment', columns: [
        { id: 'tenant', label: 'Tenant / unit', placeholder: 'Flat 1 - Kashif' },
        { id: 'date', label: 'Date (YYYY-MM-DD)', placeholder: '2026-01-05' },
        { id: 'amount', label: 'Amount (Rs)', type: 'number' }],
        value: [
          { tenant: 'Flat 1 - Kashif', date: '2025-07-05', amount: '210000' },
          { tenant: 'Flat 1 - Kashif', date: '2026-01-05', amount: '210000' },
          { tenant: 'Flat 1 - Kashif', date: '2026-07-05', amount: '192500' },
          { tenant: 'Flat 2 - Naila', date: '2026-03-02', amount: '56000' },
          { tenant: 'Flat 2 - Naila', date: '2026-05-03', amount: '84000' },
          { tenant: 'Flat 2 - Naila', date: '2026-08-01', amount: '84000' },
          { tenant: 'Flat 2 - Naila', date: '2026-11-02', amount: '56000' },
          { tenant: 'Shop - Rehman Traders', date: '2026-10-01', amount: '120000' },
          { tenant: 'Shop - Rehman Traders', date: '2026-12-01', amount: '120000' }] },
      { id: 'asOf', label: 'Count rent due up to and including (YYYY-MM)', type: 'text', value: () => L.todayISO().slice(0, 7) }
    ],
    compute(v) {
      const upTo = month(v.asOf, 'the month to count up to');
      const endOfMonth = new Date(Date.UTC(Math.floor(upTo / 12), upTo % 12 + 1, 0));
      const rows = (v.tenants || []).filter(r => ['name', 'rent', 'start'].some(k => !blank(r[k])));
      if (!rows.length) L.fail('Add at least one tenant with a monthly rent and first month.');
      if (rows.length > 200) L.fail('Enter at most 200 tenants.');
      const byName = new Map();
      const tenants = rows.map((r, i) => {
        const name = String(r.name || '').trim();
        if (!name) L.fail(`Tenant row ${i + 1} needs a name.`);
        if (byName.has(name.toLowerCase())) L.fail(`Two tenants are called "${name}". Give each one its own name, like "Flat 1 - Ali".`);
        const t = { name, rent: L.num(r.rent, `the rent for ${name}`, { positive: true, max: 1e9 }), start: month(r.start, `the first month for ${name}`),
          rise: L.num(blank(r.rise) ? '0' : r.rise, `the yearly increase for ${name}`, { min: 0, max: 100 }), paid: 0, later: 0 };
        byName.set(name.toLowerCase(), t);
        return t;
      });
      const pays = (v.payments || []).filter(p => ['tenant', 'date', 'amount'].some(k => !blank(p[k])));
      if (pays.length > 10000) L.fail('Enter at most 10,000 payments.');
      pays.forEach((p, i) => {
        const n = i + 1, t = byName.get(String(p.tenant || '').trim().toLowerCase());
        if (!t) L.fail(`Payment row ${n}: "${String(p.tenant || '').trim()}" is not in the tenants list.`);
        const d = L.parseDate(p.date, `the date on payment row ${n}`, { minYear: 1950, maxYear: 2200 });
        const amt = L.num(p.amount, `the amount on payment row ${n}`, { positive: true, max: 1e10 });
        if (d > endOfMonth) t.later += amt; else t.paid += amt;
      });
      let due = 0, advance = 0, collected = 0, expected = 0, later = 0;
      const owing = [], table = [], bars = [];
      for (const t of tenants) {
        const r = rentDue(t.rent, t.rise, t.start, upTo);
        const bal = r.total - t.paid;
        expected += r.total; collected += t.paid; later += t.later;
        let status;
        if (r.months === 0) status = `Starts ${mName(t.start)}` + (t.paid ? `, ${rs(t.paid)} paid ahead` : '');
        else if (Math.abs(bal) < 0.5) status = 'Paid up';
        else if (bal > 0) { status = `Owes ${rs(bal)} (${L.fmt(bal / r.now, 1)} month${Math.abs(bal / r.now - 1) < 0.05 ? '' : 's'})`; owing.push(t.name); }
        else status = `${rs(-bal)} paid in advance`;
        if (bal > 0) due += bal; else advance -= bal;
        table.push([t.name, rs(r.months ? r.now : t.rent), String(r.months), rs(r.total), rs(t.paid), status]);
        bars.push({ label: t.name, value: Math.max(0, bal), display: bal > 0 ? rs(bal) : 'nothing due' });
      }
      const items = [
        { label: `Rent owed up to ${mName(upTo)}`, value: rs(due) },
        { label: 'Tenants who owe', value: owing.length ? owing.join(', ') : 'Nobody' },
        { label: 'Rent paid in advance', value: rs(advance) },
        { label: 'Collected so far', value: `${rs(collected)} of ${rs(expected)} due` }
      ];
      if (later) items.push({ label: `Payments dated after ${mName(upTo)} (not counted)`, value: rs(later) });
      return { items, bars, table: { caption: `Each tenant up to ${mName(upTo)}`, columns: ['Tenant', 'Rent now', 'Months', 'Rent due', 'Paid', 'Status'], rows: table },
        note: 'Rent is counted as due for every month from the first month up to and including the month you choose. The yearly increase is added on each anniversary of the first month and rounded to whole rupees.' };
    }
  };
  return { meta, spec, rentDue };
});
