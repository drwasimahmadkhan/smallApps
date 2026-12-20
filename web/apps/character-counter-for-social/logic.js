(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'character-counter-for-social', name: 'Character Counter for Social', tagline: 'Limits for X, Instagram, LinkedIn captions',
    features: ['Counts the way X does: links as 23, emoji and CJK as 2, Urdu and Latin letters as 1', 'Checks X, Instagram, LinkedIn, Facebook, Threads, Bluesky and YouTube limits at once',
      'Hashtag and @mention counts against Instagram\'s 30 and 20', 'Your own limit for anything else'] };

  // Published limits. They change from time to time; use "Your own limit" if a platform has moved.
  const PLATFORMS = [
    { id: 'x', name: 'X (Twitter) post', limit: 280, count: 'x' },
    { id: 'xpremium', name: 'X post with Premium', limit: 25000, count: 'x' },
    { id: 'ig', name: 'Instagram caption', limit: 2200, count: 'utf16', note: 'Only the first line or two show before "more"' },
    { id: 'igbio', name: 'Instagram bio', limit: 150, count: 'utf16' },
    { id: 'li', name: 'LinkedIn post', limit: 3000, count: 'utf16', note: 'The first 2-3 lines show before "…more"' },
    { id: 'licomment', name: 'LinkedIn comment', limit: 1250, count: 'utf16' },
    { id: 'liheadline', name: 'LinkedIn headline', limit: 220, count: 'utf16' },
    { id: 'fb', name: 'Facebook post', limit: 63206, count: 'utf16' },
    { id: 'threads', name: 'Threads post', limit: 500, count: 'utf16' },
    { id: 'bsky', name: 'Bluesky post', limit: 300, count: 'grapheme' },
    { id: 'yttitle', name: 'YouTube title', limit: 100, count: 'utf16' },
    { id: 'ytdesc', name: 'YouTube description', limit: 5000, count: 'utf16' }
  ];
  const IG_TAGS = 30, IG_MENTIONS = 20;

  const EMOJI = /\p{RI}\p{RI}|[#*0-9]️?⃣|\p{Extended_Pictographic}(?:️|\p{EMod})?(?:[\u{E0020}-\u{E007E}]+\u{E007F})?(?:‍\p{Extended_Pictographic}(?:️|\p{EMod})?)*/gu;
  const URL = /\bhttps?:\/\/[^\s<>"]+|(?<![@\w.-])www\.[^\s<>"]+|(?<![@\w.-])(?:[a-z0-9-]+\.)+(?:com|org|net|pk|io|co|edu|gov|info|me|ly|app|dev|uk|in|ae)\b(?:\/[^\s<>"]*)?/gi;
  // twitter-text v3: these code point ranges weigh 1, everything else 2.
  const LIGHT = [[0, 4351], [8192, 8205], [8208, 8223], [8242, 8247]];
  const light = cp => LIGHT.some(([a, b]) => cp >= a && cp <= b);

  function graphemes(s) {
    if (typeof Intl !== 'undefined' && Intl.Segmenter) return [...new Intl.Segmenter('en', { granularity: 'grapheme' }).segment(s)].length;
    return Array.from(s).length;
  }

  function links(s) { return (s.match(URL) || []).map(u => u.replace(/[.,!?;:'")\]]+$/, '')); }

  /** X's weighted length: each link 23, each emoji 2, other characters 1 or 2 by code point. */
  function xLength(text) {
    let s = String(text).normalize('NFC');
    let w = 0;
    s = s.replace(URL, m => { const u = m.replace(/[.,!?;:'")\]]+$/, ''); w += 23; return m.slice(u.length); }); // trailing punctuation is not part of the link
    s = s.replace(EMOJI, m => { const cps = Array.from(m); w += cps.length === 1 && light(cps[0].codePointAt(0)) ? 1 : 2; return ''; });
    for (const ch of s) w += light(ch.codePointAt(0)) ? 1 : 2;
    return w;
  }

  function stats(text) {
    const t = String(text || '');
    return {
      utf16: t.length, grapheme: graphemes(t), x: xLength(t),
      words: (t.match(/[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu) || []).length,
      hashtags: (t.match(/(?:^|[^\p{L}\p{N}_&#])#[\p{L}\p{N}_]*\p{L}[\p{L}\p{N}_]*/gu) || []).length,
      mentions: (t.match(/(?:^|[^\p{L}\p{N}_@.])@[A-Za-z0-9_][A-Za-z0-9_.]*/gu) || []).length,
      links: links(t).length, emoji: (t.match(EMOJI) || []).length,
      lines: t ? t.split(/\r?\n/).length : 0
    };
  }

  function check(text, customLimit) {
    if (String(text || '').length > 200000) L.fail('The text is too long to check (over 200,000 characters).');
    const st = stats(text);
    const rows = PLATFORMS.map(p => ({ ...p, used: st[p.count] }));
    const lim = String(customLimit === undefined ? '' : customLimit).trim();
    if (lim) {
      if (!/^\d+$/.test(lim.replace(/,/g, ''))) L.fail('Enter your own limit as a whole number, like 160.');
      const n = L.num(lim, 'Your own limit', { integer: true, min: 1, max: 1000000 });
      rows.push({ id: 'custom', name: 'Your own limit', limit: n, count: 'grapheme', used: st.grapheme });
    }
    rows.forEach(r => { r.left = r.limit - r.used; });
    return { st, rows };
  }

  const COUNT_NAME = { x: 'X weighting', utf16: 'emoji count as 2', grapheme: 'emoji count as 1' };

  const spec = {
    inputs: [
      { id: 'text', label: 'Your post or caption', type: 'textarea', rows: 7, value: 'Eid sale is live! 🎉 Up to 40% off on all kurtas till Sunday.\nOrder on WhatsApp or visit https://example.pk/eid-sale\n\n#EidSale #Lahore #ShopLocal @ourstore', wide: true, spellcheck: true },
      { id: 'platform', label: 'Main platform', type: 'select', value: 'x', options: PLATFORMS.map(p => ({ value: p.id, label: `${p.name} (${L.fmt(p.limit, 0)})` })).concat([{ value: 'custom', label: 'Your own limit' }]) },
      { id: 'limit', label: 'Your own limit (optional, e.g. 160 for an SMS)', type: 'number', value: '' }
    ],
    compute(v) {
      const { st, rows } = check(v.text, v.limit);
      const main = rows.find(r => r.id === v.platform);
      if (!main) L.fail(v.platform === 'custom' ? 'Enter your own limit to use it as the main platform.' : 'Choose a platform.');
      const status = r => r.left >= 0 ? `${L.fmt(r.left, 0)} left` : `${L.fmt(-r.left, 0)} over`;
      const items = [
        { label: main.name, value: `${L.fmt(main.used, 0)} / ${L.fmt(main.limit, 0)}: ${status(main)}` },
        { label: 'Characters (as you see them)', value: L.fmt(st.grapheme, 0) }, { label: 'X counts it as', value: L.fmt(st.x, 0) },
        { label: 'Words', value: String(st.words) }, { label: 'Hashtags', value: String(st.hashtags) + (st.hashtags > IG_TAGS ? ` (Instagram allows ${IG_TAGS})` : '') },
        { label: '@mentions', value: String(st.mentions) + (st.mentions > IG_MENTIONS ? ` (Instagram allows ${IG_MENTIONS})` : '') },
        { label: 'Links', value: String(st.links) + (st.links ? ' (23 each on X; not clickable in Instagram captions)' : '') },
        { label: 'Emoji', value: String(st.emoji) }, { label: 'Lines', value: String(st.lines) }];
      return {
        items,
        table: { columns: ['Platform', 'Limit', 'Used', 'Left', 'Fits?', 'Counted with'], rows: rows.map(r => [r.name, L.fmt(r.limit, 0), L.fmt(r.used, 0), L.fmt(r.left, 0), r.left >= 0 ? 'yes' : 'no, cut ' + L.fmt(-r.left, 0), COUNT_NAME[r.count] + (r.note ? '. ' + r.note : '')]) },
        bars: rows.filter(r => r.limit <= 5000).map(r => ({ label: r.name, value: Math.min(r.used / r.limit, 1.5) * 100, display: Math.round(r.used / r.limit * 100) + '% used' })),
        note: 'Limits are the ones each platform publishes and can change; set your own limit if one has moved. X weighs characters by its published rules (links 23, emoji and Chinese/Japanese/Korean 2, Urdu and Latin 1). Other sites are checked with emoji counted as 2, the strictest common way, so if it fits here it fits there.'
      };
    }
  };
  return { meta, spec, stats, xLength, check, PLATFORMS };
});
