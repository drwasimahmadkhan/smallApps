(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'name-picker', name: 'Name Picker', tagline: 'Pick random winners from a list',
    features: ['Pick one or many winners; nobody wins twice', 'Extra entries: write "Ali * 3" to give Ali three tickets', 'Repeated names counted once, or as extra entries',
      'Fair draw using your browser\'s secure random numbers', 'Every draw shows a seed: type it in again to repeat and check the same draw'] };

  const MAX_SEED = 4294967295;

  /** One line per person; "Name * 3" gives three tickets. */
  function parseEntries(text, repeatsOnce) {
    const people = new Map();
    String(text || '').split(/\r?\n/).forEach((raw, i) => {
      const line = raw.trim().replace(/\s+/g, ' ');
      if (!line) return;
      const m = /^(.*?)\s*\*\s*(\S+)$/.exec(line);
      let name = line, tickets = 1;
      if (m) {
        if (!/^\d+$/.test(m[2])) L.fail(`Line ${i + 1}: after * write how many entries, like "Ali * 3".`);
        name = m[1].trim();
        tickets = L.num(m[2], `Line ${i + 1} entries`, { integer: true, min: 1, max: 1000 });
      }
      if (!name) L.fail(`Line ${i + 1} has entries but no name.`);
      if (name.length > 100) L.fail(`Line ${i + 1}: the name is too long (over 100 characters).`);
      const key = name.toLowerCase();
      const cur = people.get(key);
      if (cur) { if (!repeatsOnce) cur.tickets += tickets; else cur.tickets = Math.max(cur.tickets, tickets); cur.repeats++; }
      else people.set(key, { name, tickets, repeats: 0 });
    });
    const list = [...people.values()];
    if (!list.length) L.fail('Type or paste the names, one per line.');
    if (list.length > 20000) L.fail('Use at most 20,000 names.');
    return list;
  }

  function parseSeed(s) {
    const t = String(s === undefined || s === null ? '' : s).trim();
    if (!t) return null;
    if (!/^\d+$/.test(t)) L.fail('The seed must be a whole number (or leave it empty for a fresh random draw).');
    return L.num(t, 'Seed', { integer: true, min: 0, max: MAX_SEED });
  }

  /** Weighted draw without replacement: each pick chooses a ticket at random, then all of that person's tickets leave the hat. */
  function draw(people, count, seed) {
    const rand = L.rng(seed);
    const pool = people.map(p => Object.assign({}, p));
    const out = [];
    for (let k = 0; k < count; k++) {
      const total = pool.reduce((a, p) => a + p.tickets, 0);
      let r = Math.floor(rand() * total);
      let idx = 0;
      while (r >= pool[idx].tickets) { r -= pool[idx].tickets; idx++; }
      out.push(pool[idx]);
      pool.splice(idx, 1);
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'names', label: 'Names (one per line; "Name * 3" for extra entries)', type: 'textarea', rows: 9, value: 'Ayesha\nBilal\nFatima * 2\nHamza\nIqra\nUsman\nZainab', wide: true },
      { id: 'count', label: 'How many winners', type: 'number', value: '1' },
      { id: 'repeatsOnce', label: 'A name typed twice counts once', type: 'checkbox', value: true },
      { id: 'seed', label: 'Seed (empty = new random draw; type a seed to repeat a draw)', type: 'text', value: '', placeholder: 'e.g. 2814736512' }
    ],
    button: 'Pick winners',
    compute(v) {
      const people = parseEntries(v.names, v.repeatsOnce !== false);
      const cRaw = String(v.count === undefined ? '' : v.count).trim() || '1';
      if (!/^\d+$/.test(cRaw)) L.fail('Enter how many winners as a whole number.');
      const count = L.num(cRaw, 'How many winners', { integer: true, min: 1, max: 1000 });
      if (count > people.length) L.fail(`You asked for ${count} winners but there are only ${people.length} different names.`);
      let seed = parseSeed(v.seed);
      const fresh = seed === null;
      if (fresh) seed = Math.floor(L.rng()() * MAX_SEED) + 1;
      const winners = draw(people, count, seed);
      const total = people.reduce((a, p) => a + p.tickets, 0);
      const repeats = people.reduce((a, p) => a + p.repeats, 0);
      const items = [{ label: count === 1 ? 'Winner' : 'Winners', value: winners.map(w => w.name).join(', ') },
        { label: 'People in the draw', value: `${people.length} (${total} entries)` },
        { label: 'Seed for this draw', value: String(seed) + (fresh ? ' (type it in the seed box to repeat this draw)' : ' (same seed, same result)') }];
      if (repeats) items.push({ label: 'Repeated names', value: `${repeats} ${v.repeatsOnce !== false ? 'ignored' : 'added as extra entries'}` });
      return {
        items,
        text: winners.map((w, i) => `${i + 1}. ${w.name}`).join('\n'),
        table: { caption: 'Winners in the order drawn', columns: ['Place', 'Name', 'Entries', 'Chance to be drawn first'], rows: winners.map((w, i) => [i + 1, w.name, w.tickets, L.pct(w.tickets / total * 100, 1)]) },
        note: 'Press "Pick winners" for a new draw. With an empty seed, each draw uses your browser\'s secure random numbers; the seed shown lets anyone repeat the same draw to check it.'
      };
    }
  };
  return { meta, spec, parseEntries, draw, parseSeed };
});
