(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'business-name-generator', name: 'Business Name Generator', tagline: 'Name ideas from keywords',
    features: ['Joins, blends and extends your own keywords into brandable names', 'Modern endings (Hub, Lab, ly) or classic local ones (Traders, Enterprises, & Sons)',
      'Limit the length so names fit a signboard, logo or web address', 'A web-address idea for each name (lowercase, no spaces) to check with a registrar',
      'Every list has a seed: type it in again to get the same list back'] };

  const MAX_SEED = 4294967295;
  // Modern, short endings and beginnings for brandable names.
  const MODERN_SUFFIX = ['Hub', 'Lab', 'Works', 'ly', 'ify', 'Co', 'Point', 'Spot', 'Box', 'Nest'];
  const MODERN_PREFIX = ['Go', 'My', 'The', 'Smart', 'Urban'];
  // Classic shop and firm names common on Pakistani signboards.
  const CLASSIC = ['Traders', 'Enterprises', '& Sons', 'Brothers', 'House', 'Store', 'Mart', 'Corporation'];
  const STYLES = { all: 'All styles', modern: 'Modern (Hub, Lab, ly)', classic: 'Classic (Traders, & Sons)', blend: 'Blends of two keywords' };

  const cap = w => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();

  /** Keywords: letters only (English alphabet), 2-20 letters each, 1-6 of them, repeats removed. */
  function parseKeywords(text) {
    const raw = String(text === undefined || text === null ? '' : text).split(/[,\n]+/).map(s => s.trim()).filter(Boolean);
    if (!raw.length) L.fail('Type at least one keyword, like chai or tailor.');
    const out = [];
    for (const k of raw) {
      if (!/^[A-Za-z]+$/.test(k)) L.fail(`"${k.slice(0, 30)}" is not a single word of English letters. Use words like chai, cloth or fresh (no digits, spaces or symbols).`);
      if (k.length < 2 || k.length > 20) L.fail(`"${k.slice(0, 30)}" should be 2 to 20 letters long.`);
      if (!out.some(o => o.toLowerCase() === k.toLowerCase())) out.push(cap(k));
    }
    if (out.length > 6) L.fail('Use at most 6 keywords: the best names come from a few strong words.');
    return out;
  }

  const VOWEL = /[aeiou]/;
  /**
   * Blend two words into one. When the end of a matches the start of b (2+ letters)
   * they share those letters: Smart + Artisan = Smartisan. Otherwise a's start meets
   * b's end where a vowel meets a consonant (never two vowels or a consonant pile-up),
   * aiming for one letter longer than the longer word; ties keep more of a, then of b.
   * Chai + Fresh = Cha + resh = Charesh. Words too short to cut are halved.
   */
  function blend(a, b) {
    const x = a.toLowerCase(), y = b.toLowerCase();
    for (let k = Math.min(x.length, y.length) - 1; k >= 2; k--) {
      if (x.endsWith(y.slice(0, k))) return cap(x + y.slice(k));
    }
    const target = Math.max(x.length, y.length) + 1;
    let best = null;
    for (let i = 2; i < x.length; i++) {
      for (let j = 1; j <= y.length - 2; j++) {
        if (VOWEL.test(x[i - 1]) === VOWEL.test(y[j])) continue;
        const score = Math.abs(i + y.length - j - target);
        if (!best || score < best.score || (score === best.score && i > best.i)) best = { score, i, j };
      }
    }
    if (best) return cap(x.slice(0, best.i) + y.slice(best.j));
    return cap(x.slice(0, Math.ceil(x.length / 2)) + y.slice(Math.floor(y.length / 2)));
  }

  /** Every candidate name for the keywords and style, in a fixed order, without repeats. */
  function candidates(words, style) {
    const out = [], seen = new Set();
    const add = (name, pattern) => { const key = name.toLowerCase().replace(/[^a-z]/g, ''); if (!seen.has(key)) { seen.add(key); out.push({ name, pattern }); } };
    const modern = style === 'all' || style === 'modern', classic = style === 'all' || style === 'classic', blends = style === 'all' || style === 'blend';
    for (const w of words) {
      if (modern) {
        // A doubled letter at the join is written once: Chai + ify = Chaify.
        for (const s of MODERN_SUFFIX) add(w.slice(-1).toLowerCase() === s[0].toLowerCase() ? w + s.slice(1) : w + s, 'keyword + ending');
        for (const p of MODERN_PREFIX) if (p !== w) add(p + w, 'beginning + keyword');
      }
      if (classic) for (const c of CLASSIC) add(w + ' ' + c, 'classic');
    }
    for (const a of words) for (const b of words) {
      if (a === b) continue;
      add(a + b, 'two keywords');
      if (blends) add(blend(a, b), 'blend');
    }
    return out;
  }

  function parseSeed(s) {
    const t = String(s === undefined || s === null ? '' : s).trim();
    if (!t) return null;
    if (!/^\d+$/.test(t)) L.fail('The seed must be a whole number (or leave it empty for a fresh list).');
    return L.num(t, 'Seed', { integer: true, min: 0, max: MAX_SEED });
  }

  /** Web-address idea: lowercase letters only ("&" becomes "and"). Availability is not checked. */
  function webIdea(name) { return name.toLowerCase().replace(/&/g, 'and').replace(/[^a-z]/g, ''); }

  function generate(v) {
    const words = parseKeywords(v.keywords);
    L.choice(STYLES, v.style, 'style');
    const count = L.num(String(v.count === undefined ? '' : v.count).trim() || '12', 'How many ideas', { integer: true, min: 1, max: 50 });
    const maxLen = L.num(String(v.maxLen === undefined ? '' : v.maxLen).trim() || '20', 'Longest name', { integer: true, min: 4, max: 40 });
    const all = candidates(words, v.style);
    const fit = all.filter(c => c.name.length <= maxLen);
    if (!fit.length) L.fail(`No idea is ${maxLen} characters or shorter. Allow longer names or use shorter keywords.`);
    let seed = parseSeed(v.seed);
    const fresh = seed === null;
    if (fresh) seed = Math.floor(L.rng()() * MAX_SEED) + 1;
    const picked = L.shuffle(fit, L.rng(seed)).slice(0, count);
    return { words, all, fit, picked, seed, fresh, count, maxLen };
  }

  const spec = {
    inputs: [
      { id: 'keywords', label: 'Keywords (comma separated, up to 6)', type: 'text', value: 'chai, fresh, smart', wide: true, help: 'Words about what you sell or how it feels, like tailor, spice, quick or green.' },
      { id: 'style', label: 'Style', type: 'select', value: 'all', options: Object.keys(STYLES).map(k => ({ value: k, label: STYLES[k] })) },
      { id: 'count', label: 'How many ideas (1 to 50)', type: 'number', value: '12' },
      { id: 'maxLen', label: 'Longest name (characters)', type: 'number', value: '20' },
      { id: 'seed', label: 'Seed (empty = new list; type a seed to get a list back)', type: 'text', value: '', placeholder: 'e.g. 12345' }
    ],
    button: 'Generate names',
    compute(v) {
      const g = generate(v);
      const shortest = g.picked.reduce((a, c) => (c.name.length < a.name.length ? c : a), g.picked[0]);
      return {
        items: [
          { label: 'Name ideas', value: g.picked.map(c => c.name).join(', ') },
          { label: 'Ideas that fit your length limit', value: `${g.fit.length} of ${g.all.length}` + (g.fit.length < g.count ? ` (showing all ${g.fit.length})` : '') },
          { label: 'Shortest idea', value: `${shortest.name} (${shortest.name.length} characters)` },
          { label: 'Seed for this list', value: String(g.seed) + (g.fresh ? ' (type it in the seed box to get this list back)' : ' (same seed, same list)') }
        ],
        table: { caption: 'Name ideas', columns: ['Name', 'How it was made', 'Characters', 'Web address idea'],
          rows: g.picked.map(c => [c.name, c.pattern, c.name.length, webIdea(c.name) + '.pk / .com']) },
        note: 'Availability is not checked. Before you print anything, search the name on the SECP company name check (for a company) or with your trade body, and check the web address with a domain registrar.'
      };
    }
  };
  return { meta, spec, parseKeywords, blend, candidates, webIdea, generate };
});
