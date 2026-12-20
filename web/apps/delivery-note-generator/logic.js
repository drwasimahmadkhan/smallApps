(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'delivery-note-generator', name: 'Delivery Note Generator', tagline: 'Delivery challans with items',
    features: ['Challan number, date, PO or invoice reference', 'Vehicle number and driver details', 'Items with unit, quantity ordered, sent before and sent now', 'Shows what is still pending on part deliveries', 'Receiver signature block; print or save as PDF'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();
  function block(s, label, maxLines) {
    const out = String(s === undefined || s === null ? '' : s).split(/\r?\n/).map(clean).filter(Boolean);
    if (out.length > maxLines) L.fail(`Use at most ${maxLines} lines for ${label}.`);
    for (const l of out) if (l.length > 90) L.fail(`A line in ${label} is too long (over 90 characters).`);
    return out;
  }
  function milli(x, label) {
    const n = L.num(x, label, { positive: true, max: 1e6 });
    if (Math.abs(n * 1000 - Math.round(n * 1000)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 3 decimal places.`);
    return Math.round(n * 1000);
  }
  const qtyText = m => L.fmtSmart(m / 1000, 3);
  const pad = (s, n) => (s.length >= n ? s : s + ' '.repeat(n - s.length));
  const padL = (s, n) => (s.length >= n ? s : ' '.repeat(n - s.length) + s);
  function wrap(s, w) {
    const out = []; let line = '';
    for (const word of s.split(' ')) {
      if (line && line.length + 1 + word.length > w) { out.push(line); line = ''; }
      let wd = word;
      while (wd.length > w) { out.push(wd.slice(0, w)); wd = wd.slice(w); }
      line = line ? line + ' ' + wd : wd;
    }
    out.push(line);
    return out;
  }
  const nice = d => `${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`;

  function challan(v) {
    const from = block(v.from, 'the From box', 6);
    if (!from.length) L.fail('Enter your company name (and address) at the top.');
    const to = block(v.to, 'the Deliver to box', 6);
    if (!to.length) L.fail('Enter who the goods are delivered to.');
    const number = clean(v.number);
    if (!number) L.fail('Enter a challan number, for example DC-001.');
    const date = L.parseDate(v.date, 'Challan date', { minYear: 2000, maxYear: 2100 });
    const ref = clean(v.ref), vehicle = clean(v.vehicle), driver = clean(v.driver);
    for (const [s, label] of [[number, 'challan number'], [ref, 'reference'], [vehicle, 'vehicle number'], [driver, 'driver details']]) if (s.length > 50) L.fail(`The ${label} is too long (over 50 characters).`);
    const rows = (v.items || []).filter(r => !['desc', 'unit', 'ordered', 'before', 'now'].every(k => blank(r[k])));
    if (!rows.length) L.fail('Add at least one item being delivered.');
    if (rows.length > 100) L.fail('Use at most 100 items on one challan.');
    const lines = rows.map((r, i) => {
      const desc = clean(r.desc);
      if (!desc) L.fail(`Item ${i + 1}: enter a description.`);
      if (desc.length > 120) L.fail(`Item ${i + 1}: the description is too long (over 120 characters).`);
      const unit = clean(r.unit) || 'pcs';
      if (unit.length > 10) L.fail(`Item ${i + 1}: keep the unit short, like pcs, bags or kg.`);
      const now = milli(r.now, `item ${i + 1} quantity sent now`);
      const before = blank(r.before) || Number(r.before) === 0 ? 0 : milli(r.before, `item ${i + 1} sent before`);
      const ordered = blank(r.ordered) ? null : milli(r.ordered, `item ${i + 1} quantity ordered`);
      if (ordered === null && before) L.fail(`Item ${i + 1}: enter the quantity ordered when part was sent before.`);
      const pending = ordered === null ? 0 : ordered - before - now;
      if (pending < 0) L.fail(`Item ${i + 1}: ${qtyText(before + now)} ${unit} sent in total is more than the ${qtyText(ordered)} ordered.`);
      return { desc, unit, now, before, ordered, pending };
    });
    const remarks = block(v.remarks, 'the remarks', 6);
    return { from, to, number, date, ref, vehicle, driver, lines, remarks };
  }

  /** "60 bags, 1.5 ton" — quantities added up per unit, in the order the units first appear. */
  function byUnit(lines, key) {
    const m = new Map();
    for (const l of lines) if (l[key]) m.set(l.unit, (m.get(l.unit) || 0) + l[key]);
    return [...m].map(([u, q]) => `${qtyText(q)} ${u}`).join(', ');
  }

  function render(c) {
    const W = 70, out = [];
    out.push(...c.from, '', padL('DELIVERY CHALLAN', W), padL('Challan no: ' + c.number, W), padL('Date: ' + nice(c.date), W), '');
    out.push('Deliver to:', ...c.to.map(l => '  ' + l), '');
    if (c.ref) out.push('Against PO / invoice: ' + c.ref);
    if (c.vehicle) out.push('Vehicle: ' + c.vehicle);
    if (c.driver) out.push('Driver: ' + c.driver);
    out.push('', pad('#', 4) + pad('Description', 30) + pad('Unit', 8) + padL('Ordered', 9) + padL('Sent now', 10) + padL('Pending', 9), '-'.repeat(W));
    c.lines.forEach((l, i) => {
      const d = wrap(l.desc, 29);
      out.push(pad(String(i + 1), 4) + pad(d[0], 30) + pad(l.unit, 8) + padL(l.ordered === null ? '-' : qtyText(l.ordered), 9) + padL(qtyText(l.now), 10) + padL(l.ordered === null ? '-' : qtyText(l.pending), 9));
      for (const extra of d.slice(1)) out.push('    ' + extra);
    });
    out.push('-'.repeat(W), 'Total sent now: ' + byUnit(c.lines, 'now'));
    if (c.remarks.length) out.push('', 'Remarks:', ...c.remarks.map(t => '- ' + t));
    out.push('', 'Received the above goods in good order and condition.', '', '',
      pad('______________________', 36) + '______________________', pad('Dispatched by', 36) + 'Received by (name, signature, stamp)');
    return out.join('\n');
  }

  const spec = {
    inputs: [
      { id: 'from', label: 'From (your company, address, phone)', type: 'textarea', rows: 3, value: 'Pak Building Materials\nRing Road, Peshawar\nPhone 091-5551234' },
      { id: 'to', label: 'Deliver to (name and site address)', type: 'textarea', rows: 3, value: 'Zaman Builders\nSite: Hayatabad Phase 6, Peshawar' },
      { id: 'number', label: 'Challan number', type: 'text', value: 'DC-001' },
      { id: 'date', label: 'Date', type: 'date', value: () => L.todayISO() },
      { id: 'ref', label: 'PO or invoice reference (optional)', type: 'text', value: 'PO-2291' },
      { id: 'vehicle', label: 'Vehicle number (optional)', type: 'text', value: 'PRB 4512' },
      { id: 'driver', label: 'Driver name and phone (optional)', type: 'text', value: 'Gul Khan, 0345-1122334' },
      { id: 'items', label: 'Items', type: 'rows', rowName: 'item', wide: true, columns: [
        { id: 'desc', label: 'Description', placeholder: 'Cement bag 50 kg' }, { id: 'unit', label: 'Unit', placeholder: 'bags' },
        { id: 'ordered', label: 'Ordered (optional)', type: 'number' }, { id: 'before', label: 'Sent before', type: 'number' }, { id: 'now', label: 'Sent now', type: 'number' }],
        value: [{ desc: 'Cement bag 50 kg', unit: 'bags', ordered: '200', before: '100', now: '60' }, { desc: 'Steel bar 12 mm', unit: 'ton', ordered: '1.5', before: '', now: '1.5' }] },
      { id: 'remarks', label: 'Remarks (optional)', type: 'textarea', rows: 2, value: '' }
    ],
    compute(v) {
      const c = challan(v);
      const pending = c.lines.filter(l => l.pending > 0);
      return {
        items: [{ label: 'Sent on this challan', value: byUnit(c.lines, 'now'), highlight: true },
          { label: 'Lines', value: String(c.lines.length) },
          { label: 'Still pending', value: pending.length ? pending.map(l => `${l.desc}: ${qtyText(l.pending)} ${l.unit}`).join('; ') : 'Nothing; all ordered items are delivered' },
          { label: 'Date', value: L.longDate(c.date) }],
        text: render(c), filename: 'challan-' + c.number.replace(/[^\w-]+/g, '_') + '.txt',
        note: 'Print two copies: one stays with the customer, the signed one comes back to you.'
      };
    }
  };
  return { meta, spec, challan, render };
});
