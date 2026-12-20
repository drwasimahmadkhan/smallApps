(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'restaurant-menu-maker', name: 'Restaurant Menu Maker', tagline: 'Printable menus with prices',
    features: ['Sections in the order you type them; a blank section keeps the one above', 'Dotted lines lead each dish to its price, lined up to the width you choose',
      'Two prices per dish for half and full, or small and large', 'Prices with lakh grouping; cheapest, dearest and average price shown', 'Print, copy or download the menu as text'] };

  const SORTS = { entered: 'As entered', low: 'Cheapest first in each section', az: 'A to Z in each section' };
  const str = x => String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');
  const priceText = n => (Number.isInteger(n) ? L.fmtLakh(n, 0) : L.fmtLakh(n, 2));

  function wrap(text, width) {
    const out = [];
    let line = '';
    for (let w of text.split(' ').filter(Boolean)) {
      while (w.length > width) { if (line) { out.push(line); line = ''; } out.push(w.slice(0, width)); w = w.slice(width); }
      if (!w) continue;
      if (!line) line = w; else if (line.length + 1 + w.length <= width) line += ' ' + w; else { out.push(line); line = w; }
    }
    if (line) out.push(line);
    return out;
  }

  /** "Name ...... price" exactly `width` wide; a long name wraps and the last line carries the dots (at least 3). */
  function leader(name, price, width) {
    const room = width - price.length - 5; // a space, 3 dots, a space at least
    const lines = wrap(name, room);
    const last = lines.pop();
    return lines.concat([last + ' ' + '.'.repeat(width - last.length - price.length - 2) + ' ' + price]);
  }

  const center = (s, width) => (s.length >= width ? s : ' '.repeat(Math.floor((width - s.length) / 2)) + s);

  function parseItems(rows) {
    const out = [];
    let section = 'Menu';
    (Array.isArray(rows) ? rows : []).forEach((r, i) => {
      const sec = str(r.section), name = str(r.item), p1 = str(r.price), p2 = str(r.price2), desc = str(r.desc);
      if (!name && !p1 && !p2 && !desc) { if (sec) section = sec; return; }
      if (sec) section = sec;
      if (!name) L.fail(`Row ${i + 1}: write the dish name.`);
      if (name.length > 60) L.fail(`Row ${i + 1}: keep the dish name under 60 characters.`);
      if (desc.length > 120) L.fail(`Row ${i + 1} (${name}): keep the description under 120 characters.`);
      if (section.length > 40) L.fail(`Row ${i + 1}: keep the section name under 40 characters.`);
      if (!p1) L.fail(`${name}: give it a price.`);
      const price = L.num(p1, `the price of ${name}`, { min: 0, max: 1e6 });
      const price2 = p2 ? L.num(p2, `the second price of ${name}`, { min: 0, max: 1e6 }) : null;
      [price, price2].forEach(p => { if (p !== null && Math.round(p * 100) !== p * 100) L.fail(`${name}: prices may have at most 2 decimal places.`); });
      out.push({ section, name, price, price2, desc, order: out.length });
    });
    if (!out.length) L.fail('Add at least one dish with its price.');
    if (out.length > 200) L.fail('Use at most 200 dishes on one menu.');
    return out;
  }

  function build(v) {
    const title = str(v.title);
    if (!title) L.fail('Write the restaurant name.');
    if (title.length > 60) L.fail('Keep the restaurant name under 60 characters.');
    const width = L.num(str(v.width) || '48', 'Line width', { integer: true, min: 30, max: 100 });
    L.choice(SORTS, v.sort, 'order');
    const cur = str(v.currency).slice(0, 10);
    const l1 = str(v.label1).slice(0, 12), l2 = str(v.label2).slice(0, 12);
    const items = parseItems(v.items);
    const sections = [];
    for (const it of items) { let s = sections.find(x => x.name === it.section); if (!s) sections.push(s = { name: it.section, items: [] }); s.items.push(it); }
    for (const s of sections) {
      if (v.sort === 'low') s.items.sort((a, b) => a.price - b.price || a.order - b.order);
      else if (v.sort === 'az') s.items.sort((a, b) => a.name.localeCompare(b.name) || a.order - b.order);
    }
    const lines = [center(title.toUpperCase(), width)];
    if (str(v.subtitle)) for (const w of wrap(str(v.subtitle).slice(0, 200), width)) lines.push(center(w, width));
    if (cur) lines.push(center(`Prices in ${cur}`, width));
    for (const s of sections) {
      lines.push('', s.name.toUpperCase());
      const two = s.items.some(it => it.price2 !== null);
      if (two && (l1 || l2)) lines.push(`${l1 || 'Price 1'} / ${l2 || 'Price 2'}`.padStart(width));
      else lines.push('-'.repeat(Math.min(width, s.name.length)));
      for (const it of s.items) {
        const p = priceText(it.price) + (it.price2 !== null ? ' / ' + priceText(it.price2) : '');
        lines.push(...leader(it.name, p, width));
        if (it.desc) for (const w of wrap(it.desc, width - 2)) lines.push('  ' + w);
      }
    }
    const note = str(v.note).slice(0, 200);
    if (note) lines.push('', ...wrap(note, width).map(w => center(w, width)));
    return { lines, items, sections, cur };
  }

  const spec = {
    inputs: [
      { id: 'title', label: 'Restaurant name', type: 'text', value: 'Lahori Darbar' },
      { id: 'subtitle', label: 'Address and phone (optional)', type: 'text', value: 'Main Boulevard, Gulberg · 0300-1234567', wide: true },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'label1', label: 'First price heading (for two-price dishes)', type: 'text', value: 'Half' },
      { id: 'label2', label: 'Second price heading', type: 'text', value: 'Full' },
      { id: 'width', label: 'Line width (characters, 30 to 100)', type: 'number', value: '48' },
      { id: 'sort', label: 'Order within each section', type: 'select', value: 'entered', options: Object.keys(SORTS).map(k => ({ value: k, label: SORTS[k] })) },
      { id: 'note', label: 'Note at the bottom (optional)', type: 'text', value: 'Prices include sales tax.', wide: true },
      { id: 'items', label: 'Dishes', type: 'rows', rowName: 'dish', columns: [
        { id: 'section', label: 'Section (blank = same as above)', placeholder: 'BBQ' }, { id: 'item', label: 'Dish', placeholder: 'Chicken Tikka' },
        { id: 'price', label: 'Price', type: 'number' }, { id: 'price2', label: 'Second price (optional)', type: 'number' }, { id: 'desc', label: 'Description (optional)' }],
        value: [
          { section: 'Karahi', item: 'Chicken Karahi', price: '1,100', price2: '2,000', desc: 'Tomatoes, green chillies, fresh ginger' },
          { section: '', item: 'Mutton Karahi', price: '1,900', price2: '3,600', desc: '' },
          { section: 'BBQ', item: 'Chicken Tikka', price: '650', price2: '', desc: 'Leg piece with mint chutney' },
          { section: '', item: 'Seekh Kabab (4 pieces)', price: '700', price2: '', desc: '' },
          { section: 'Breads and drinks', item: 'Roghni Naan', price: '80', price2: '', desc: '' },
          { section: '', item: 'Mint Margarita', price: '350', price2: '', desc: '' }] }
    ],
    compute(v) {
      const m = build(v);
      const prices = m.items.map(i => i.price);
      const lo = m.items.reduce((a, i) => (i.price < a.price ? i : a)), hi = m.items.reduce((a, i) => (i.price > a.price ? i : a));
      const c = m.cur ? m.cur + ' ' : '';
      return {
        items: [
          { label: 'Dishes', value: `${m.items.length} in ${m.sections.length} section${m.sections.length === 1 ? '' : 's'}` },
          { label: 'Cheapest (first price)', value: `${lo.name}, ${c}${priceText(lo.price)}` },
          { label: 'Dearest (first price)', value: `${hi.name}, ${c}${priceText(hi.price)}` },
          { label: 'Average price (first price)', value: c + L.fmtLakh(L.sum(prices) / prices.length, 0) }
        ],
        text: m.lines.join('\n'), filename: 'menu.txt',
        table: { caption: 'Dishes', columns: ['Section', 'Dish', 'Price', 'Second price', 'Description'], rows: [].concat(...m.sections.map(s => s.items)).map(i => [i.section, i.name, priceText(i.price), i.price2 === null ? '' : priceText(i.price2), i.desc]) },
        note: 'Print uses a fixed-width font so the dots line up. Check prices before printing: the app does not know your current rates.'
      };
    }
  };
  return { meta, spec, leader, build, parseItems };
});
