(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'home-inventory', name: 'Home Inventory', tagline: 'List valuables for insurance',
    features: ['Every valuable with room, category, quantity and replacement value', 'Totals by room or by category', 'Checks your sum insured and single-item limit', 'Flags items with no receipt or serial number', 'Download the list as a CSV for your insurer']
  };

  const CATS = { electronics: 'Electronics', appliances: 'Appliances', furniture: 'Furniture', jewellery: 'Jewellery & gold', clothing: 'Clothing', kitchen: 'Kitchenware', tools: 'Tools', other: 'Other' };
  const PROOF = { yes: 'Yes', no: 'No' };

  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  const rs = n => 'Rs ' + L.fmt(n, 0);

  const spec = {
    inputs: [
      { id: 'items', label: 'Valuables', type: 'rows', rowName: 'item', columns: [
        { id: 'name', label: 'Item', placeholder: 'LED TV 55"' },
        { id: 'room', label: 'Room', placeholder: 'Lounge' },
        { id: 'cat', label: 'Category', type: 'select', value: 'electronics', options: Object.keys(CATS).map(k => ({ value: k, label: CATS[k] })) },
        { id: 'qty', label: 'Qty', type: 'number', value: '1' },
        { id: 'value', label: 'Value each (Rs, cost to replace)', type: 'number' },
        { id: 'proof', label: 'Receipt or serial kept', type: 'select', value: 'no', options: [{ value: 'yes', label: 'Yes' }, { value: 'no', label: 'No' }] },
        { id: 'serial', label: 'Serial / model / notes', placeholder: 'SN 12345' }],
        value: [
          { name: 'LED TV 55"', room: 'Lounge', cat: 'electronics', qty: '1', value: '180000', proof: 'yes', serial: 'Model 55Q60' },
          { name: 'Refrigerator', room: 'Kitchen', cat: 'appliances', qty: '1', value: '220000', proof: 'yes', serial: '' },
          { name: 'Gold jewellery set', room: 'Bedroom', cat: 'jewellery', qty: '1', value: '650000', proof: 'yes', serial: '2 tola, jeweller receipt' },
          { name: 'Laptop', room: 'Study', cat: 'electronics', qty: '1', value: '250000', proof: 'no', serial: '' },
          { name: 'Sofa set', room: 'Lounge', cat: 'furniture', qty: '1', value: '150000', proof: 'no', serial: '' },
          { name: 'Split AC 1.5 ton', room: 'Bedroom', cat: 'appliances', qty: '2', value: '170000', proof: 'yes', serial: '' }] },
      { id: 'insured', label: 'Sum insured for contents (Rs, optional)', type: 'number', value: '1500000' },
      { id: 'limit', label: 'Single-item limit in your policy (Rs, optional)', type: 'number', value: '300000' },
      { id: 'group', label: 'Total by', type: 'select', value: 'room', options: [{ value: 'room', label: 'Room' }, { value: 'cat', label: 'Category' }] }
    ],
    compute(v) {
      const rows = (v.items || []).filter(r => ['name', 'room', 'value', 'serial'].some(k => !blank(r[k])));
      if (!rows.length) L.fail('Add at least one item with its value.');
      if (rows.length > 2000) L.fail('Enter at most 2,000 items.');
      const list = rows.map((r, i) => {
        const name = String(r.name || '').trim() || `Item ${i + 1}`;
        const qty = L.num(blank(r.qty) ? '1' : r.qty, `quantity of ${name}`, { min: 1, max: 10000, integer: true });
        const each = L.num(r.value, `value of ${name}`, { min: 0, max: 1e10 });
        return { name, room: String(r.room || '').trim() || 'Unassigned', cat: L.choice(CATS, blank(r.cat) ? 'other' : String(r.cat), `category for ${name}`),
          qty, each, total: qty * each, proof: L.choice(PROOF, blank(r.proof) ? 'no' : String(r.proof), `receipt choice for ${name}`), serial: String(r.serial || '').trim() };
      });
      const insured = blank(v.insured) ? null : L.num(v.insured, 'the sum insured', { min: 0, max: 1e12 });
      const limit = blank(v.limit) ? null : L.num(v.limit, 'the single-item limit', { positive: true, max: 1e12 });
      const by = L.choice({ room: 'room', cat: 'cat' }, String(v.group || 'room'), 'way to total');
      const total = L.sum(list.map(x => x.total));
      const groups = new Map();
      list.forEach(x => groups.set(x[by], (groups.get(x[by]) || 0) + x.total));
      const g = [...groups].sort((a, b) => b[1] - a[1]);
      const pieces = L.sum(list.map(x => x.qty));
      const items = [
        { label: 'Total replacement value', value: rs(total) },
        { label: 'Items listed', value: `${list.length} line${list.length === 1 ? '' : 's'}, ${pieces} piece${pieces === 1 ? '' : 's'}` },
        { label: by === 'cat' ? 'Most valuable category' : 'Most valuable room', value: `${g[0][0]}: ${rs(g[0][1])}` }
      ];
      let note = 'Use today\u2019s cost to replace each item, not what you paid years ago. Keep photos and receipts somewhere other than the house.';
      if (insured !== null) {
        if (total === 0) items.push({ label: 'Cover', value: 'Nothing valued yet' });
        else if (insured >= total) items.push({ label: 'Cover', value: `Enough: ${rs(insured - total)} more than your list` });
        else {
          const share = insured / total * 100;
          items.push({ label: 'Under-insured by', value: `${rs(total - insured)} (cover is ${L.fmt(share, 1)}% of your list)` });
          note = `Many policies apply an "average" rule when cover is too low: they would pay only about ${L.fmt(share, 1)}% of each claim. ` + note;
        }
      }
      if (limit !== null) {
        const over = list.filter(x => x.each > limit);
        items.push({ label: 'Above the single-item limit', value: over.length ? over.map(x => `${x.name} (${rs(x.each)})`).join(', ') + ' \u2014 ask your insurer to list these by name' : 'None' });
      }
      const noProof = list.filter(x => x.proof === 'No');
      items.push({ label: 'No receipt or serial kept', value: noProof.length ? noProof.map(x => x.name).join(', ') : 'None' });
      const sorted = list.slice().sort((a, b) => a.room.localeCompare(b.room) || b.total - a.total);
      return {
        items, note,
        bars: g.map(([k, n]) => ({ label: k, value: n, display: L.fmt(n, 0) })),
        table: { caption: 'Inventory (download as CSV for your insurer)', columns: ['Item', 'Room', 'Category', 'Qty', 'Value each', 'Total', 'Receipt/serial', 'Notes'],
          rows: sorted.map(x => [x.name, x.room, x.cat, String(x.qty), L.fmt(x.each, 0), L.fmt(x.total, 0), x.proof, x.serial]) }
      };
    }
  };
  return { meta, spec };
});
