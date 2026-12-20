(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'inventory-tracker', name: 'Inventory Tracker', tagline: 'Stock levels with reorder alerts',
    features: ['Stock on hand, reorder level and order-up-to level per item', 'Flags items that are out of stock or at or below their reorder level', 'Suggested order quantity and its cost', 'Days of stock left from average daily use', 'Stock value; your list stays saved in this browser'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();
  const SHOW = { all: 'All items', alerts: 'Only items to reorder' };
  const SORT = { status: 'Most urgent first', name: 'Name (A to Z)', value: 'Stock value (highest first)' };
  const RANK = { 'Out of stock': 0, Reorder: 1, OK: 2 };

  function qty(x, label) {
    const n = L.num(x, label, { min: 0, max: 1e9 });
    if (Math.abs(n * 1000 - Math.round(n * 1000)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 3 decimal places.`);
    return n;
  }

  /** Status and suggested order for each item. */
  function check(rowsIn) {
    const rows = (rowsIn || []).filter(r => !['item', 'onHand', 'reorder', 'upTo', 'cost', 'daily'].every(k => blank(r[k])));
    if (!rows.length) L.fail('Add at least one item.');
    if (rows.length > 500) L.fail('Use at most 500 items.');
    const seen = new Set();
    return rows.map((r, i) => {
      const n = `line ${i + 1}`;
      const item = clean(r.item);
      if (!item) L.fail(`Line ${i + 1}: enter the item name.`);
      if (item.length > 60) L.fail(`Line ${i + 1}: keep the item name under 60 characters.`);
      if (seen.has(item.toLowerCase())) L.fail(`"${item}" is listed twice. Keep one line per item.`);
      seen.add(item.toLowerCase());
      const onHand = qty(r.onHand, `${n} stock on hand`);
      const reorder = qty(r.reorder, `${n} reorder level`);
      const upTo = blank(r.upTo) ? reorder : qty(r.upTo, `${n} order up to`);
      if (upTo < reorder) L.fail(`Line ${i + 1}: "order up to" must be at least the reorder level.`);
      const cost = blank(r.cost) ? 0 : L.num(r.cost, `${n} unit cost`, { min: 0, max: 1e9 });
      const daily = blank(r.daily) ? null : L.num(r.daily, `${n} daily use`, { min: 0, max: 1e7 });
      const status = onHand === 0 ? 'Out of stock' : onHand <= reorder ? 'Reorder' : 'OK';
      const order = status === 'OK' ? 0 : Math.max(0, L.round(upTo - onHand, 3));
      return { item, onHand, reorder, upTo, cost, daily, status, order,
        value: Math.round(onHand * cost * 100), orderCost: Math.round(order * cost * 100),
        daysLeft: daily ? onHand / daily : null };
    });
  }

  const spec = {
    inputs: [
      { id: 'items', label: 'Stock list', type: 'rows', rowName: 'item', wide: true, columns: [
        { id: 'item', label: 'Item', placeholder: 'Rice 25 kg bag' }, { id: 'onHand', label: 'In stock', type: 'number' },
        { id: 'reorder', label: 'Reorder at', type: 'number' }, { id: 'upTo', label: 'Order up to', type: 'number' },
        { id: 'cost', label: 'Unit cost', type: 'number' }, { id: 'daily', label: 'Daily use (optional)', type: 'number' }],
        value: [
          { item: 'Rice 25 kg bag', onHand: '4', reorder: '5', upTo: '20', cost: '7,500', daily: '0.5' },
          { item: 'Cooking oil 5 L', onHand: '0', reorder: '3', upTo: '12', cost: '2,900', daily: '' },
          { item: 'Sugar 1 kg', onHand: '40', reorder: '20', upTo: '60', cost: '150', daily: '4' }] },
      { id: 'show', label: 'Show', type: 'select', value: 'all', options: Object.keys(SHOW).map(k => ({ value: k, label: SHOW[k] })) },
      { id: 'sort', label: 'Sort by', type: 'select', value: 'status', options: Object.keys(SORT).map(k => ({ value: k, label: SORT[k] })) },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' }
    ],
    compute(v) {
      L.choice(SHOW, v.show, 'list to show'); L.choice(SORT, v.sort, 'sort order');
      const list = check(v.items);
      const cur = clean(v.currency).slice(0, 6);
      const m = p => (cur ? cur + ' ' : '') + L.fmt(p / 100);
      const alerts = list.filter(x => x.status !== 'OK');
      const out = list.filter(x => x.status === 'Out of stock');
      const sorted = (v.show === 'alerts' ? alerts : list).slice().sort(
        v.sort === 'name' ? (a, b) => a.item.localeCompare(b.item)
          : v.sort === 'value' ? (a, b) => b.value - a.value
          : (a, b) => RANK[a.status] - RANK[b.status] || (a.daysLeft === null ? Infinity : a.daysLeft) - (b.daysLeft === null ? Infinity : b.daysLeft) || a.item.localeCompare(b.item));
      const q = n => L.fmtSmart(n, 3);
      return {
        items: [{ label: 'Items to reorder', value: alerts.length ? `${alerts.length} of ${list.length}: ${alerts.map(x => x.item).join(', ')}` : `None of ${list.length}` , highlight: true },
          { label: 'Out of stock', value: out.length ? `${out.length}: ${out.map(x => x.item).join(', ')}` : 'None' },
          { label: 'Cost of suggested orders', value: m(alerts.reduce((a, x) => a + x.orderCost, 0)) },
          { label: 'Stock value on hand', value: m(list.reduce((a, x) => a + x.value, 0)) }],
        table: { caption: alerts.length ? 'Order the suggested quantity to bring each flagged item back to its order-up-to level.' : 'Everything is above its reorder level.',
          columns: ['Item', 'In stock', 'Reorder at', 'Status', 'Order', 'Days left', 'Value'],
          rows: sorted.length ? sorted.map(x => [x.item, q(x.onHand), q(x.reorder), x.status, x.order ? q(x.order) : '—', x.daysLeft === null ? '—' : L.fmt(x.daysLeft, 1), L.fmt(x.value / 100)])
            : [['Nothing to reorder', '', '', '', '', '', '']] },
        note: 'An item is flagged when its stock is at or below the reorder level. Days left = stock ÷ daily use.'
      };
    }
  };
  return { meta, spec, check };
});
