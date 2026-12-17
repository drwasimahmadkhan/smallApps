(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'travel-packing-weight', name: 'Travel Packing Weight', tagline: 'Check luggage within limits',
    features: ['List what goes in each bag in g, kg or lb', 'Adds the weight of the empty suitcase, which people often forget',
      'Checked limit per bag or as a combined total, cabin bag and personal item limits', 'Shows spare or excess weight per bag and suggests what to move to a bag with room'] };

  const BAGS = { checked1: 'Checked bag 1', checked2: 'Checked bag 2', cabin: 'Cabin bag', personal: 'Personal item' };
  const UNIT = { kg: 1, g: 0.001, lb: 0.45359237 };
  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const kg = n => L.fmt(n, 1) + ' kg';
  const LB = 2.20462262;

  function readItems(rows) {
    if (rows.length > 300) L.fail('Keep the list to 300 items or fewer.');
    const out = [];
    rows.forEach((r, i) => {
      if (['item', 'weight', 'qty'].every(k => !str(r[k]))) return;
      const name = str(r.item) || `Item ${i + 1}`;
      const unit = L.choice(UNIT, r.unit === undefined || r.unit === '' ? 'kg' : r.unit, `unit for ${name}`);
      const w = L.num(r.weight, `${name} weight`, { min: 0, max: 100000 }) * unit;
      if (w <= 0) L.fail(`${name}: the weight must be more than zero.`);
      if (w > 100) L.fail(`${name}: ${L.fmt(w, 1)} kg for one piece is more than any bag allows; check the unit.`);
      const qty = str(r.qty) ? L.num(r.qty, `${name} quantity`, { integer: true, min: 1, max: 100 }) : 1;
      const bag = r.bag === undefined || r.bag === '' ? 'checked1' : r.bag;
      L.choice(BAGS, bag, `bag for ${name}`);
      out.push({ name, each: w, qty, total: w * qty, bag });
    });
    return out;
  }

  /** The lightest way to clear `over` kg by moving whole pieces of one item into a bag with `spare` kg. */
  function suggestMove(items, over, spare) {
    let best = null;
    for (const it of items) {
      const k = Math.ceil(over / it.each - 1e-9);
      if (k <= it.qty && k * it.each <= spare + 1e-9 && (!best || k * it.each < best.k * best.it.each)) best = { it, k };
    }
    return best;
  }

  const spec = {
    inputs: [
      { id: 'items', label: 'What you are packing', type: 'rows', rowName: 'item', wide: true, columns: [
        { id: 'item', label: 'Item', placeholder: 'Clothes' },
        { id: 'weight', label: 'Weight of one', type: 'number' },
        { id: 'unit', label: 'Unit', type: 'select', value: 'kg', options: ['kg', 'g', 'lb'] },
        { id: 'qty', label: 'How many', type: 'number', value: '1' },
        { id: 'bag', label: 'Bag', type: 'select', value: 'checked1', options: Object.keys(BAGS).map(k => ({ value: k, label: BAGS[k] })) }],
        value: [
          { item: 'Clothes', weight: '6', unit: 'kg', qty: '1', bag: 'checked1' },
          { item: 'Shoes (pair)', weight: '1.2', unit: 'kg', qty: '2', bag: 'checked1' },
          { item: 'Dry fruit gifts', weight: '6', unit: 'kg', qty: '1', bag: 'checked1' },
          { item: 'Toiletries', weight: '1.5', unit: 'kg', qty: '1', bag: 'checked1' },
          { item: 'Books', weight: '800', unit: 'g', qty: '4', bag: 'checked1' },
          { item: 'Gifts', weight: '700', unit: 'g', qty: '1', bag: 'checked1' },
          { item: 'Laptop', weight: '2', unit: 'kg', qty: '1', bag: 'cabin' },
          { item: 'Camera', weight: '900', unit: 'g', qty: '1', bag: 'cabin' },
          { item: 'Snacks', weight: '1', unit: 'kg', qty: '1', bag: 'cabin' }] },
      { id: 'checkedLimit', label: 'Checked baggage limit (kg)', type: 'number', value: '23', help: 'From your ticket; 23 kg per bag and 30 kg in total are common examples.' },
      { id: 'mode', label: 'Checked limit applies', type: 'select', value: 'perBag', options: [{ value: 'perBag', label: 'To each bag' }, { value: 'total', label: 'To all checked bags together' }] },
      { id: 'bagsAllowed', label: 'Checked bags allowed', type: 'number', value: '1' },
      { id: 'cabinLimit', label: 'Cabin bag limit (kg)', type: 'number', value: '7' },
      { id: 'personalLimit', label: 'Personal item limit (kg, blank if none)', type: 'number', value: '' },
      { id: 'checkedEmpty', label: 'Empty suitcase weight (kg)', type: 'number', value: '4' },
      { id: 'cabinEmpty', label: 'Empty cabin bag weight (kg)', type: 'number', value: '2' }
    ],
    compute(v) {
      const mode = v.mode || 'perBag';
      L.choice({ perBag: 1, total: 1 }, mode, 'way the checked limit applies');
      const checkedLimit = L.num(v.checkedLimit, 'checked baggage limit', { min: 1, max: 100 });
      const bagsAllowed = L.num(v.bagsAllowed, 'checked bags allowed', { integer: true, min: 0, max: 2 });
      const cabinLimit = L.num(v.cabinLimit, 'cabin bag limit', { min: 1, max: 30 });
      const personalLimit = str(v.personalLimit) ? L.num(v.personalLimit, 'personal item limit', { min: 0.5, max: 30 }) : null;
      const checkedEmpty = L.num(v.checkedEmpty, 'empty suitcase weight', { min: 0, max: 15 });
      const cabinEmpty = L.num(v.cabinEmpty, 'empty cabin bag weight', { min: 0, max: 10 });
      const items = readItems(Array.isArray(v.items) ? v.items : []);
      if (!items.length) L.fail('Add at least one item with its weight.');
      const bags = Object.keys(BAGS).map(id => {
        const inside = items.filter(i => i.bag === id);
        const empty = id === 'cabin' ? cabinEmpty : id === 'personal' ? 0 : checkedEmpty;
        const used = inside.length > 0;
        const weight = used ? L.sum(inside.map(i => i.total)) + empty : 0;
        const limit = id === 'cabin' ? cabinLimit : id === 'personal' ? personalLimit : mode === 'perBag' ? checkedLimit : null;
        return { id, name: BAGS[id], inside, used, weight, limit };
      }).filter(b => b.used);
      const checked = bags.filter(b => b.id.startsWith('checked'));
      const problems = [];
      if (checked.length > bagsAllowed) problems.push(`You are packing ${checked.length} checked bag${checked.length === 1 ? '' : 's'} but the ticket allows ${bagsAllowed}: an extra bag is usually charged.`);
      const combined = L.sum(checked.map(b => b.weight));
      const items_ = bags.map(b => {
        if (b.limit === null) return { label: b.name, value: `${kg(b.weight)} (${L.fmt(b.weight * LB, 1)} lb)${b.id === 'personal' ? ', no limit set' : ''}` };
        const spare = b.limit - b.weight;
        return { label: b.name, value: `${kg(b.weight)} of ${kg(b.limit)}: ${spare >= -1e-9 ? kg(Math.max(0, spare)) + ' spare' : kg(-spare) + ' OVER'}`, highlight: spare < -1e-9 };
      });
      if (mode === 'total' && checked.length) {
        const spare = checkedLimit - combined;
        items_.push({ label: 'All checked bags together', value: `${kg(combined)} of ${kg(checkedLimit)}: ${spare >= -1e-9 ? kg(Math.max(0, spare)) + ' spare' : kg(-spare) + ' OVER'}`, highlight: spare < -1e-9 });
        if (spare < -1e-9) problems.push(`Checked bags are ${kg(-spare)} over the combined limit.`);
      }
      const roomIn = b => (b.limit === null ? (mode === 'total' && b.id.startsWith('checked') ? checkedLimit - combined : 0) : b.limit - b.weight);
      for (const b of bags) {
        if (b.limit === null || b.weight <= b.limit + 1e-9) continue;
        const over = b.weight - b.limit;
        const targets = bags.filter(t => t !== b && roomIn(t) > 1e-9).sort((x, y) => roomIn(y) - roomIn(x));
        let tip = null;
        for (const t of targets) { const s = suggestMove(b.inside, over, roomIn(t)); if (s) { tip = `move ${s.k} x ${s.it.name} (${kg(s.k * s.it.each)}) to the ${t.name.toLowerCase()}`; break; } }
        problems.push(`${b.name} is ${kg(over)} over: ${tip || 'take out or wear about ' + kg(over) + ' (no other bag has room for it)'}.`);
      }
      const total = L.sum(bags.map(b => b.weight));
      items_.unshift({ label: 'Verdict', value: problems.length ? 'Not within the limits: see the note below' : 'Everything is within the limits', highlight: true });
      items_.push({ label: 'Everything you carry', value: `${kg(total)} (${L.fmt(total * LB, 1)} lb)` });
      return {
        items: items_,
        bars: bags.filter(b => b.limit !== null).map(b => ({ label: b.name, value: b.limit - b.weight, display: (b.limit - b.weight >= 0 ? kg(b.limit - b.weight) + ' spare' : kg(b.weight - b.limit) + ' over') })),
        table: { caption: 'Heaviest first', columns: ['Item', 'Bag', 'Each', 'How many', 'Total'],
          rows: items.slice().sort((a, b) => b.total - a.total).map(i => [i.name, BAGS[i.bag], kg(i.each), String(i.qty), kg(i.total)]) },
        note: (problems.length ? problems.join(' ') + ' ' : '') + 'Bag weights include the empty suitcase.' + (mode === 'total' ? ' Even with a combined allowance, one bag usually may not pass 32 kg.' : '') + ' Airline scales differ a little, so leave about 0.5 kg spare. Liquids over 100 ml, power banks and lighters have their own cabin and hold rules.'
      };
    }
  };
  return { meta, spec, readItems, suggestMove };
});
