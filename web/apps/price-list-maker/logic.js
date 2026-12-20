(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'price-list-maker', name: 'Price List Maker', tagline: 'Shop price lists to print',
    features: ['Items with category and unit (kg, dozen, piece)', 'Type the price, or let it be worked out from cost plus your markup', 'Prices rounded up to the nearest 1, 5, 10, 50 or 100', 'Grouped by category with dotted lines, ready to print', 'Your cost and markup never appear on the page, so the printout can go on the wall'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();
  const ROUND = { 1: 'Nearest 1', 5: 'Nearest 5', 10: 'Nearest 10', 50: 'Nearest 50', 100: 'Nearest 100', 0: 'Do not round (keep paisa)' };
  const SORT = { name: 'Name (A to Z)', low: 'Price (low to high)', high: 'Price (high to low)', typed: 'The order typed' };

  function paisa(x, label) {
    const n = L.num(x, label, { min: 0, max: 1e9 });
    if (Math.abs(n * 100 - Math.round(n * 100)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 2 decimal places.`);
    return Math.round(n * 100);
  }

  /** Price in paisa: the typed price, or cost + markup rounded UP to the chosen step (all in whole paisa, so 100 + 10% is exactly 110). */
  function priceOf(costP, markup, step) {
    const raw = Math.round(costP * (100 + markup) / 100);
    const s = step * 100;
    return s ? Math.ceil(raw / s) * s : raw;
  }

  function build(v) {
    const markup = blank(v.markup) ? 0 : L.num(v.markup, 'Markup on cost (%)', { min: 0, max: 1000 });
    L.choice(ROUND, v.round, 'rounding');
    L.choice(SORT, v.sort, 'sort order');
    const step = Number(v.round);
    const rows = (v.items || []).filter(r => !['item', 'cat', 'unit', 'cost', 'price'].every(k => blank(r[k])));
    if (!rows.length) L.fail('Add at least one item.');
    if (rows.length > 500) L.fail('Use at most 500 items.');
    const seen = new Set();
    const list = rows.map((r, i) => {
      const item = clean(r.item);
      if (!item) L.fail(`Line ${i + 1}: enter the item name.`);
      if (item.length > 50) L.fail(`Line ${i + 1}: keep the item name under 50 characters.`);
      const unit = clean(r.unit), cat = clean(r.cat) || 'Other items';
      if (unit.length > 12 || cat.length > 30) L.fail(`Line ${i + 1}: keep the unit under 12 and the category under 30 characters.`);
      const key = (cat + '|' + item + '|' + unit).toLowerCase();
      if (seen.has(key)) L.fail(`"${item}" is listed twice in ${cat}.`);
      seen.add(key);
      const cost = blank(r.cost) ? null : paisa(r.cost, `line ${i + 1} cost`);
      let price;
      if (!blank(r.price)) price = paisa(r.price, `line ${i + 1} price`);
      else if (cost !== null) price = priceOf(cost, markup, step);
      else L.fail(`Line ${i + 1}: enter a price, or a cost so the price can be worked out.`);
      if (price === 0) L.fail(`Line ${i + 1}: the price is 0. Enter a price or a cost above 0.`);
      return { i, item, unit, cat, cost, price, fromCost: blank(r.price) };
    });
    const cmp = { name: (a, b) => a.item.localeCompare(b.item), low: (a, b) => a.price - b.price || a.item.localeCompare(b.item), high: (a, b) => b.price - a.price || a.item.localeCompare(b.item), typed: (a, b) => a.i - b.i }[v.sort];
    const cats = [...new Set(list.map(x => x.cat))];
    return { markup, list, groups: cats.map(c => [c, list.filter(x => x.cat === c).sort(cmp)]) };
  }

  function render(b, shop, date, cur) {
    const W = 56, out = [];
    if (shop) out.push(shop.toUpperCase());
    out.push('PRICE LIST' + (date ? ' (from ' + `${date.getUTCDate()} ${L.MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}` + ')' : ''), '');
    for (const [cat, items] of b.groups) {
      out.push(cat, '-'.repeat(cat.length));
      for (const x of items) {
        const left = x.item + (x.unit ? ' (per ' + x.unit + ')' : '') + ' ';
        const right = ' ' + (cur ? cur + ' ' : '') + L.fmt(x.price / 100, x.price % 100 ? 2 : 0);
        out.push(left + '.'.repeat(Math.max(2, W - left.length - right.length)) + right);
      }
      out.push('');
    }
    out.push('Prices may change without notice.');
    return out.join('\n');
  }

  const spec = {
    inputs: [
      { id: 'shop', label: 'Shop name', type: 'text', value: 'Madni Karyana Store' },
      { id: 'date', label: 'Prices valid from (optional)', type: 'date', value: () => L.todayISO() },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'items', label: 'Items', type: 'rows', rowName: 'item', wide: true, columns: [
        { id: 'item', label: 'Item', placeholder: 'Basmati rice' }, { id: 'cat', label: 'Category', placeholder: 'Grocery' }, { id: 'unit', label: 'Unit', placeholder: 'kg' },
        { id: 'cost', label: 'Your cost (optional)', type: 'number' }, { id: 'price', label: 'Sale price (blank = cost + markup)', type: 'number' }],
        value: [
          { item: 'Basmati rice', cat: 'Grocery', unit: 'kg', cost: '320', price: '' }, { item: 'Sugar', cat: 'Grocery', unit: 'kg', cost: '145', price: '' },
          { item: 'Daal chana', cat: 'Grocery', unit: 'kg', cost: '260', price: '' }, { item: 'Cooking oil 5 L', cat: 'Oil and ghee', unit: 'tin', cost: '2,700', price: '2,950' }] },
      { id: 'markup', label: 'Markup on cost (%)', type: 'number', value: '20', help: 'Costs and markup are never shown in the result, so the printed list is safe to put up in the shop.' },
      { id: 'round', label: 'Round worked-out prices up to', type: 'select', value: '5', options: ['1', '5', '10', '50', '100', '0'].map(k => ({ value: k, label: ROUND[k] })) },
      { id: 'sort', label: 'Sort items in each category by', type: 'select', value: 'name', options: Object.keys(SORT).map(k => ({ value: k, label: SORT[k] })) }
    ],
    compute(v) {
      const b = build(v);
      const shop = clean(v.shop);
      if (shop.length > 50) L.fail('Keep the shop name under 50 characters.');
      const date = blank(v.date) ? null : L.parseDate(v.date, 'Prices valid from', { minYear: 2000, maxYear: 2100 });
      const cur = clean(v.currency);
      if (cur.length > 6) L.fail('Keep the currency short, like Rs.');
      const m = p => (cur ? cur + ' ' : '') + L.fmt(p / 100);
      const sorted = b.list.slice().sort((x, y) => x.price - y.price);
      return {
        items: [{ label: 'Items on the list', value: `${b.list.length} in ${b.groups.length} categor${b.groups.length === 1 ? 'y' : 'ies'}`, highlight: true },
          { label: 'Prices worked out from your cost', value: String(b.list.filter(x => x.fromCost).length) },
          { label: 'Cheapest and dearest', value: `${sorted[0].item} ${m(sorted[0].price)}; ${sorted[sorted.length - 1].item} ${m(sorted[sorted.length - 1].price)}` }],
        text: render(b, shop, date, cur), filename: 'price-list.txt'
      };
    }
  };
  return { meta, spec, build, priceOf };
});
