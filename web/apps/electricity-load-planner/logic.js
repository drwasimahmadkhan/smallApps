(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'electricity-load-planner', name: 'Electricity Load Planner', tagline: 'Plan appliance use within a load limit',
    features: ['Works for a sanctioned load, a UPS or inverter, a solar system or a generator', 'Must-run appliances first, then the rest in your order of priority', 'Groups the rest into turns that each stay under the limit', 'Start-up surge check for motors such as ACs, pumps and fridges', 'Current in amps at your voltage']
  };

  const KIND = { plain: 1, motor: 3 };
  const NEED = { must: 'Must run', want: 'If load allows' };
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  const kw = w => L.fmt(w / 1000, 2) + ' kW';

  const spec = {
    inputs: [
      { id: 'list', label: 'Appliances (in order of priority)', type: 'rows', rowName: 'appliance', columns: [
        { id: 'name', label: 'Appliance', placeholder: 'Fan' },
        { id: 'watts', label: 'Watts each', type: 'number' },
        { id: 'qty', label: 'How many', type: 'number', value: '1' },
        { id: 'kind', label: 'Type', type: 'select', value: 'plain', options: [{ value: 'plain', label: 'Ordinary' }, { value: 'motor', label: 'Motor / compressor' }] },
        { id: 'need', label: 'Need', type: 'select', value: 'want', options: [{ value: 'must', label: 'Must run' }, { value: 'want', label: 'If load allows' }] }],
        value: [
          { name: 'Refrigerator', watts: '200', qty: '1', kind: 'motor', need: 'must' },
          { name: 'Ceiling fan', watts: '80', qty: '4', kind: 'plain', need: 'must' },
          { name: 'LED light', watts: '12', qty: '10', kind: 'plain', need: 'must' },
          { name: 'Water pump', watts: '750', qty: '1', kind: 'motor', need: 'want' },
          { name: 'AC 1.5 ton (non-inverter)', watts: '1800', qty: '1', kind: 'motor', need: 'want' },
          { name: 'Iron', watts: '1000', qty: '1', kind: 'plain', need: 'want' },
          { name: 'Washing machine', watts: '500', qty: '1', kind: 'motor', need: 'want' },
          { name: 'Microwave', watts: '1200', qty: '1', kind: 'plain', need: 'want' }] },
      { id: 'limit', label: 'Load limit (kW): sanctioned load, inverter or generator size', type: 'number', value: '5' },
      { id: 'margin', label: 'Keep this much spare (%)', type: 'number', value: '10' },
      { id: 'volts', label: 'Supply voltage (V)', type: 'number', value: '230' }
    ],
    compute(v) {
      const limit = L.num(v.limit, 'the load limit', { positive: true, max: 1000 }) * 1000;
      const margin = L.num(blank(v.margin) ? '0' : v.margin, 'the spare margin', { min: 0, max: 50 });
      const volts = L.num(blank(v.volts) ? '230' : v.volts, 'the supply voltage', { min: 100, max: 480 });
      const usable = limit * (1 - margin / 100);
      const rows = (v.list || []).filter(r => !blank(r.name) || !blank(r.watts));
      if (!rows.length) L.fail('Add at least one appliance with its watts.');
      if (rows.length > 200) L.fail('Enter at most 200 appliances.');
      const all = rows.map((r, i) => {
        const name = String(r.name || '').trim() || `Appliance ${i + 1}`;
        const watts = L.num(r.watts, `watts for ${name}`, { positive: true, max: 100000 });
        const qty = L.num(blank(r.qty) ? '1' : r.qty, `how many ${name}`, { min: 1, max: 1000, integer: true });
        const surge = L.choice(KIND, blank(r.kind) ? 'plain' : String(r.kind), `type for ${name}`);
        const need = L.choice(NEED, blank(r.need) ? 'want' : String(r.need), `need for ${name}`);
        return { name, watts, qty, load: watts * qty, surge, must: need === NEED.must, order: i, slot: 0 };
      });
      const must = all.filter(a => a.must), want = all.filter(a => !a.must);
      const mustLoad = L.sum(must.map(a => a.load)), total = L.sum(all.map(a => a.load));
      must.forEach(a => { a.slot = 1; });
      const slots = [mustLoad];
      // Turn 1: the rest in priority order while they fit.
      for (const a of want) if (slots[0] + a.load <= usable + 1e-9) { slots[0] += a.load; a.slot = 1; }
      // Later turns: what is left, biggest first, into the first turn with room (alongside the must-run items).
      const room = usable - mustLoad;
      const left = want.filter(a => !a.slot).sort((a, b) => b.load - a.load || a.order - b.order);
      const tooBig = [];
      for (const a of left) {
        if (a.load > room + 1e-9) { tooBig.push(a); continue; }
        let k = 1;
        while (k < slots.length && slots[k] + a.load > usable + 1e-9) k++;
        if (k === slots.length) slots.push(mustLoad);
        slots[k] += a.load; a.slot = k + 1;
      }
      const inSlot = k => all.filter(a => a.slot === k);
      const peak = k => { const motors = inSlot(k).filter(a => a.surge > 1); return slots[k - 1] + (motors.length ? Math.max(...motors.map(a => (a.surge - 1) * a.watts)) : 0); };
      const amps = w => L.fmt(w / volts, 1) + ' A';
      const items = [
        { label: 'Everything on at once', value: `${kw(total)} (${amps(total)}) against a ${kw(limit)} limit` + (total <= usable ? ': fits' : '') },
        { label: 'Usable after your spare margin', value: kw(usable) }
      ];
      if (mustLoad > usable) items.push({ label: 'Must-run appliances alone', value: `${kw(mustLoad)}: over the usable load by ${kw(mustLoad - usable)}. Move some to "If load allows".` });
      else {
        items.push({ label: 'Turn 1: run together', value: `${inSlot(1).map(a => a.name).join(', ')} = ${kw(slots[0])}, ${kw(usable - slots[0])} spare` });
        for (let k = 2; k <= slots.length; k++) items.push({ label: `Turn ${k}: switch off the turn ${k - 1} extras first`, value: `${inSlot(k).filter(a => !a.must).map(a => a.name).join(', ')} (with the must-run items) = ${kw(slots[k - 1])}` });
        if (tooBig.length) items.push({ label: 'Too big to run with the must-run items', value: tooBig.map(a => `${a.name} (${kw(a.load)})`).join(', ') });
      }
      const worst = Math.max(...slots.map((s, i) => peak(i + 1)));
      if (worst > limit) items.push({ label: 'Start-up peak', value: `up to ${kw(worst)} for a moment when the largest motor starts. An inverter or generator needs this surge rating; start big motors first, one at a time.` });
      return {
        items,
        bars: slots.map((s, i) => ({ label: `Turn ${i + 1}`, value: L.round(s / 1000, 2), max: limit / 1000, display: kw(s) })),
        table: { caption: 'Appliances', columns: ['Appliance', 'Watts each', 'How many', 'Load (W)', 'Need', 'Turn'],
          rows: all.map(a => [a.name, L.fmtSmart(a.watts, 1), String(a.qty), L.fmtSmart(a.load, 1), a.must ? 'Must run' : 'If load allows', a.must ? (slots.length > 1 ? 'Every turn' : '1') : a.slot ? String(a.slot) : 'Too big']) },
        note: 'Watts are on each appliance\u2019s label. Motors (AC compressors, pumps, fridges, washing machines) can draw about 3 times their running watts for a moment when they start. Amps assume a power factor of 1, so real current for motors is a little higher.'
      };
    }
  };
  return { meta, spec };
});
