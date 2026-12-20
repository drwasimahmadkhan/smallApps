(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'hashtag-generator', name: 'Hashtag Generator', tagline: 'Hashtags from keywords for posts',
    features: ['Turns phrases like "street food Lahore" into #StreetFoodLahore', 'CamelCase (easier to read and for screen readers), lowercase or as typed',
      'Optional single-word tags from each phrase', 'Removes duplicates and symbols, skips number-only tags, and caps the count (Instagram allows 30)'] };

  const SKIP_SINGLE = new Set(['the', 'and', 'for', 'with', 'from', 'our', 'your', 'you', 'are', 'this', 'that', 'its', 'was', 'not', 'but', 'all', 'new', 'has', 'have']);

  /** Words of one keyword phrase: apostrophes dropped (mom's -> moms), any other symbol splits words. */
  function wordsOf(phrase) {
    return String(phrase).replace(/^\s*#+/, '').replace(/['’`]/g, '').split(/[^\p{L}\p{M}\p{N}_]+/u).filter(Boolean);
  }

  function tagOf(words, style) {
    if (style === 'lower') return words.join('').toLowerCase();
    if (style === 'camel') return words.map(w => w.charAt(0).toUpperCase() + w.slice(1)).join('');
    return words.join('');
  }

  function generate(text, style, max, singles) {
    if (!Object.hasOwn({ camel: 1, lower: 1, typed: 1 }, style)) L.fail('Choose a hashtag style.');
    const phrases = String(text).split(/[,\n;]+/).map(s => s.trim()).filter(Boolean);
    const seen = new Set(), tags = [], skipped = [];
    const add = (words, from, kind) => {
      const body = tagOf(words, style);
      if (!body) return;
      if (/^[\p{N}_]+$/u.test(body)) { if (kind === 'phrase') skipped.push([from, 'only numbers or underscores, which do not work as a hashtag']); return; }
      const k = body.toLowerCase();
      if (seen.has(k)) { if (kind === 'phrase') skipped.push([from, 'duplicate']); return; }
      seen.add(k);
      tags.push({ tag: '#' + body, from, kind });
    };
    for (const p of phrases) {
      const w = wordsOf(p);
      if (!w.length) { skipped.push([p, 'no letters or numbers']); continue; }
      add(w, p, 'phrase');
    }
    if (singles) for (const p of phrases) for (const w of wordsOf(p)) {
      if (wordsOf(p).length > 1 && w.length >= 3 && !SKIP_SINGLE.has(w.toLowerCase())) add([w], p, 'word');
    }
    const kept = tags.slice(0, max);
    for (const t of tags.slice(max)) skipped.push([t.tag, `over the limit of ${max}`]);
    return { kept, skipped, phrases: phrases.length };
  }

  const spec = {
    inputs: [
      { id: 'keywords', label: 'Keywords or phrases (comma or new line between them)', type: 'textarea', rows: 5, wide: true,
        value: 'street food, Lahore food\nbiryani, desi khana, food lover\nweekend vibes' },
      { id: 'style', label: 'Style', type: 'select', value: 'camel', options: [{ value: 'camel', label: 'CamelCase (#StreetFood)' }, { value: 'lower', label: 'lowercase (#streetfood)' }, { value: 'typed', label: 'As typed (spaces removed)' }] },
      { id: 'max', label: 'Most hashtags to give', type: 'number', value: '15', help: 'Instagram allows up to 30 per post; many people use 3 to 15. On X and LinkedIn, 1 to 3 is usual.' },
      { id: 'singles', label: 'Also add one-word tags from each phrase', type: 'checkbox', value: false }
    ],
    compute(v) {
      const text = String(v.keywords || '');
      if (text.length > 20000) L.fail('Use at most 20,000 characters of keywords.');
      const max = L.num(v.max, 'Most hashtags', { integer: true, min: 1, max: 100 });
      const r = generate(text, v.style || 'camel', max, !!v.singles);
      if (!r.kept.length) L.fail(r.phrases ? 'None of the keywords made a usable hashtag. Use words with letters, e.g. "street food".' : 'Type some keywords, like: street food, Lahore');
      const block = r.kept.map(t => t.tag).join(' ');
      return {
        items: [
          { label: 'Hashtags', value: String(r.kept.length) },
          { label: 'Characters (with spaces)', value: String(Array.from(block).length) },
          { label: 'Skipped', value: r.skipped.length ? r.skipped.map(s => `${s[0]} (${s[1]})`).join('; ') : 'none' }
        ],
        text: block, filename: 'hashtags.txt',
        table: { columns: ['Hashtag', 'From', 'Length'], rows: r.kept.map(t => [t.tag, t.kind === 'word' ? `word in "${t.from}"` : t.from, Array.from(t.tag).length]) },
        note: max > 30 ? 'Instagram rejects posts with more than 30 hashtags.' : ''
      };
    }
  };
  return { meta, spec, generate, wordsOf };
});
