(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'list-randomizer',
    name: 'List Randomizer',
    tagline: 'Shuffle a list of names or items',
    features: ['Fisher–Yates shuffle: every item is equally likely to land in any place', 'Pick winners from the top of the shuffled list',
      'Split the list into teams or groups whose sizes differ by at most one',
      'Shows the seed it used, so anyone can repeat the same draw to check it']
  };
  const MAX_ITEMS = 10000;

  // L.num also reads 0x/0b/0o forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  function parseItems(text, dedupe) {
    let items = String(text === undefined || text === null ? '' : text).split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    let removed = 0;
    if (dedupe) {
      const seen = new Set();
      const kept = items.filter(s => { const k = s.toLowerCase(); if (seen.has(k)) return false; seen.add(k); return true; });
      removed = items.length - kept.length; items = kept;
    }
    return { items, removed };
  }

  /** Deal the shuffled list round-robin into k groups, so sizes differ by at most one. */
  function groups(list, k) {
    const g = Array.from({ length: k }, () => []);
    list.forEach((x, i) => g[i % k].push(x));
    return g;
  }

  function newSeed() { return Math.floor(L.rng()() * 4294967296); }

  const spec = {
    button: 'Shuffle',
    inputs: [
      { id: 'items', label: 'Names or items (one per line)', type: 'textarea', value: 'Ayesha\nBilal\nFatima\nHamza\nSana\nUsman\nZainab', wide: true },
      { id: 'pick', label: 'Pick this many winners (blank for none)', type: 'number', value: '' },
      { id: 'groups', label: 'Split into this many groups (blank for none)', type: 'number', value: '' },
      { id: 'seed', label: 'Seed (blank for a new random draw)', type: 'number', value: '', help: 'Type the seed of an earlier draw to get exactly the same result again.' },
      { id: 'dedupe', label: 'Remove repeated names (ignoring capitals)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const { items, removed } = parseItems(v.items, !!v.dedupe);
      if (items.length < 2) L.fail('Add at least two names or items, one per line.');
      if (items.length > MAX_ITEMS) L.fail('Use at most 10,000 items.');
      const pick = blank(v.pick) ? 0 : num(v.pick, 'Winners', { integer: true, min: 0, max: items.length });
      const k = blank(v.groups) ? 0 : num(v.groups, 'Groups', { integer: true, min: 0, max: items.length });
      if (k === 1) L.fail('Groups must be at least 2 (or leave it blank).');
      const seed = blank(v.seed) ? newSeed() : num(v.seed, 'Seed', { integer: true, min: 0, max: 4294967295 });
      const order = L.shuffle(items, L.rng(seed));
      const items_ = [
        { label: 'Items shuffled', value: String(items.length) + (removed ? ` (${removed} repeat${removed === 1 ? '' : 's'} removed)` : '') },
        { label: 'Seed used', value: String(seed) },
        { label: 'First in the new order', value: order[0] }
      ];
      if (pick) items_.splice(0, 0, { label: pick === 1 ? 'Winner' : `Winners (${pick})`, value: order.slice(0, pick).join(', ') });
      let table, text = order.map((x, i) => `${i + 1}. ${x}`).join('\n');
      if (k) {
        const g = groups(order, k);
        items_.push({ label: 'Group sizes', value: g.map(x => x.length).join(', ') });
        table = { columns: ['Group', 'Size', 'Members'], rows: g.map((x, i) => [`Group ${i + 1}`, x.length, x.join(', ')]) };
        text += '\n\n' + g.map((x, i) => `Group ${i + 1}: ${x.join(', ')}`).join('\n');
      } else {
        table = { columns: ['Position', 'Item'], rows: order.map((x, i) => [i + 1, x]) };
      }
      return { items: items_, text, filename: 'shuffled.txt', table, note: 'Press Shuffle for a new draw. The shuffle runs in your browser with a seeded random generator; it is fair for draws and teams but is not meant for lotteries with money at stake.' };
    }
  };
  return { meta, spec, parseItems, groups };
});
