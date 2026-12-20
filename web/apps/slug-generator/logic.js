(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'slug-generator', name: 'Slug Generator', tagline: 'Turn titles into clean URL slugs',
    features: ['Many titles at once, one per line', 'Accents become plain letters (Café → cafe, Straße → strasse)', 'Cut to a length at a word boundary', 'Optional Unicode slugs for Urdu and other scripts', 'Duplicate slugs numbered -2, -3'] };
  // Letters that Unicode decomposition does not turn into plain ASCII.
  const SPECIAL = { 'ß': 'ss', 'ẞ': 'SS', 'æ': 'ae', 'Æ': 'AE', 'œ': 'oe', 'Œ': 'OE', 'ø': 'o', 'Ø': 'O', 'đ': 'd', 'Đ': 'D', 'ð': 'd', 'Ð': 'D', 'ł': 'l', 'Ł': 'L', 'þ': 'th', 'Þ': 'TH', 'ı': 'i', 'ħ': 'h', 'Ħ': 'H' };
  const STOP = new Set(['a', 'an', 'the', 'and', 'or', 'but', 'of', 'in', 'on', 'at', 'to', 'for', 'with', 'by', 'from', 'is', 'are', 'was', 'were', 'be', 'as', 'it', 'its', 'this', 'that']);

  /** L.num, but refuses 0x/0b/0o forms and other non-decimal text. */
  function plainNum(s, label, o) {
    if (!/^[-+]?(\d+\.?\d*|\.\d+)$/.test(String(s).trim().replace(/,/g, ''))) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, o);
  }

  /** One slug. o: { sep, maxLength, unicode, lower, stopWords } */
  function slugify(title, o) {
    const sep = o.sep === '_' ? '_' : '-';
    let s = String(title).normalize('NFC')
      .replace(/['’‘ʼ`]/g, '')         // don't -> dont, not don-t
      .replace(/(\d),(?=\d{3}\b)/g, '$1')                  // 10,000 -> 10000
      .replace(/&/g, ' and ').replace(/@/g, ' at ').replace(/\+/g, ' plus ');
    if (o.unicode) {
      s = s.replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ');
    } else {
      s = s.replace(/[ßẞæÆœŒøØđĐðÐłŁþÞıħĦ]/g, c => SPECIAL[c]).normalize('NFKD').replace(/\p{M}/gu, '')
        .replace(/[^A-Za-z0-9]+/g, ' ');
    }
    if (o.lower) s = s.toLowerCase();
    let words = s.split(' ').filter(Boolean);
    if (o.stopWords) {
      const kept = words.filter(w => !STOP.has(w.toLowerCase()));
      if (kept.length) words = kept; // never strip a title down to nothing
    }
    let slug = words.join(sep);
    const max = o.maxLength || 0;
    if (max > 0 && [...slug].length > max) {
      const chars = [...slug];
      let cut = chars.slice(0, max).join('');
      if (chars[max] !== sep) {                         // we are inside a word: go back to the last whole word
        const k = cut.lastIndexOf(sep);
        if (k > 0) cut = cut.slice(0, k);
      }
      slug = cut.replace(new RegExp('\\' + sep + '+$'), '');
    }
    return slug;
  }

  /** Slugs for every non-blank line, numbering repeats if asked. */
  function slugifyAll(text, o) {
    const titles = L.lines(text).map(t => t.trim()).filter(Boolean);
    const seen = new Map();
    return titles.map(t => {
      let slug = slugify(t, o);
      if (slug && o.unique) {
        const key = slug.toLowerCase();
        const n = (seen.get(key) || 0) + 1;
        seen.set(key, n);
        if (n > 1) {
          const suffix = (o.sep === '_' ? '_' : '-') + n;
          const room = o.maxLength > 0 ? o.maxLength - suffix.length : Infinity;
          let base = slug;
          if ([...base].length > room) base = [...base].slice(0, Math.max(1, room)).join('').replace(/[-_]+$/, '');
          slug = base + suffix;
          seen.set(slug.toLowerCase(), 1);
        }
      }
      return { title: t, slug };
    });
  }

  const spec = {
    inputs: [
      { id: 'titles', label: 'Titles (one per line)', type: 'textarea', value: 'How to Calculate Zakat on Gold & Silver\nCafé Déjà Vu: 10 Best Recipes!\nDon\'t Miss Karachi\'s Food Street\nHow to Calculate Zakat on Gold & Silver', wide: true },
      { id: 'sep', label: 'Separator', type: 'select', value: '-', options: [{ value: '-', label: 'Hyphen (recommended)' }, { value: '_', label: 'Underscore' }] },
      { id: 'maxLength', label: 'Maximum length (0 = no limit)', type: 'number', value: '60' },
      { id: 'charset', label: 'Characters', type: 'select', value: 'ascii', options: [{ value: 'ascii', label: 'Plain English letters and digits' }, { value: 'unicode', label: 'Keep Unicode letters (Urdu, Arabic…)' }] },
      { id: 'lower', label: 'Lower case', type: 'checkbox', value: true },
      { id: 'stopWords', label: 'Drop small words (a, the, of, and…)', type: 'checkbox', value: false },
      { id: 'unique', label: 'Number repeated slugs (-2, -3…)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text = String(v.titles === undefined ? '' : v.titles);
      if (!text.trim()) L.fail('Type at least one title.');
      if (text.length > 1000000) L.fail('That is too much text (over 1,000,000 characters).');
      const maxRaw = String(v.maxLength === undefined ? '' : v.maxLength).trim();
      const maxLength = maxRaw === '' ? 0 : plainNum(maxRaw, 'Maximum length', { min: 0, max: 500, integer: true });
      if (maxLength > 0 && maxLength < 3) L.fail('Maximum length must be 0 (no limit) or at least 3.');
      if (v.charset !== 'ascii' && v.charset !== 'unicode') L.fail('Choose which characters to keep.');
      const o = { sep: v.sep, maxLength, unicode: v.charset === 'unicode', lower: !!v.lower, stopWords: !!v.stopWords, unique: !!v.unique };
      const rows = slugifyAll(text, o);
      const empty = rows.filter(r => !r.slug).length;
      const longest = rows.reduce((m, r) => Math.max(m, [...r.slug].length), 0);
      return {
        items: [{ label: 'Slugs', value: String(rows.length) }, { label: 'Longest slug', value: longest + ' characters' },
          { label: 'Titles with no usable letters', value: empty ? `${empty} (try "Keep Unicode letters")` : '0' }],
        text: rows.map(r => r.slug).join('\n'), filename: 'slugs.txt',
        table: { columns: ['Title', 'Slug', 'Length'], rows: rows.map(r => [r.title, r.slug || '(empty)', [...r.slug].length]) }
      };
    }
  };
  return { meta, spec, slugify, slugifyAll };
});
