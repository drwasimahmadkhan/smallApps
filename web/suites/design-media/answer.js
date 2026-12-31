// Instant answers for the Design Studio: "#777 on white", "instagram story size", "1920x1080", "palette #1e88e5",
// "rgb(30, 136, 229)", "icon heart", "ascii hello". Each answer comes from the tested compute (or export) of the single app that does it.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), require('../../shared/suite-core.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteAnswer = factory(root.SmallLib, root.SuiteCore, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, Core, app) {
  'use strict';
  /** The app's result for its own defaults with `v` over them. */
  const run = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
  const say = (title, value, extra, path, params) => ({ kind: 'text', title, value, extra: extra || '', go: path ? { path, params } : null });

  // ---------- colours ----------
  const NAMED = { white: '#ffffff', black: '#000000' };
  const HEX = '#[0-9a-f]{6}|#[0-9a-f]{3}|white|black', BARE = '#?[0-9a-f]{6}|#?[0-9a-f]{3}|white|black';
  /** "#777", "777" or "white" as "#777777". */
  const colour = s => { const t = s.toLowerCase(); return NAMED[t] || L.toHex(L.parseHexColor(t)); };
  const SCHEMES = { complementary: 'complementary', complement: 'complementary', analogous: 'analogous', triadic: 'triadic', triad: 'triadic', split: 'split', 'split complementary': 'split', square: 'square', tetradic: 'square', mono: 'mono', monochrome: 'mono', monochromatic: 'mono', shades: 'mono' };
  const SCHEME = Object.keys(SCHEMES).sort((a, b) => b.length - a.length).map(w => w.replace(' ', '\\s+')).join('|');
  /** "#1e88e5 · rgb(30, 136, 229) · hsl(208, 79%, 51%)" from the palette app, as its parts. */
  const describe = hex => run('color-palette-generator', { base: hex }).items[0].value.split(/\s+·\s+/);
  function contrast(fg, bg) {
    const a = colour(fg), b = colour(bg), r = run('contrast-checker', { fg: a, bg: b });
    return say(`Text ${a} on ${b}`, r.items[0].value, r.items[1].value, 'colour/contrast', { fg: a, bg: b });
  }

  // ---------- social media sizes ----------
  const SAME = { ig: 'instagram', insta: 'instagram', fb: 'facebook', twitter: 'x', tweet: 'post', yt: 'youtube', li: 'linkedin', wa: 'whatsapp', tt: 'tiktok', dp: 'profile', avatar: 'profile',
    pfp: 'profile', reel: 'story', reels: 'story', stories: 'story', thumb: 'thumbnail', og: 'open', posts: 'post', photo: 'photo', pin: 'pin' };
  const FILLER = new Set(['size', 'sizes', 'dimension', 'dimensions', 'image', 'picture', 'pic', 'px', 'pixels', 'for', 'the', 'of', 'a', 'an', 'in', 'what', 'is', 'best', 'ideal']);
  function socialSize(text) {
    const S = app('social-media-image-sizes'), words = text.toLowerCase().split(/[^a-z0-9]+/).filter(w => w && !FILLER.has(w)).map(w => SAME[w] || w);
    if (!words.length) return null;
    const hay = s => (s[1] + ' ' + s[2]).toLowerCase(), all = S.SIZES.filter(s => words.every(w => new RegExp('(^|[^a-z0-9])' + w).test(hay(s))));
    if (!all.length || !all.some(s => words.some(w => new RegExp('(^|[^a-z0-9])' + w).test(s[1].toLowerCase())))) return null; // a platform has to be named
    const s = all[0], more = all.length - 1;
    return say(`${s[1]}: ${s[2]}`, `${L.fmt(s[3], 0)} × ${L.fmt(s[4], 0)} px`, [S.ratioText(s[3], s[4]), s[5].replace(/\.$/, ''), more ? `${more} more for ${words.join(' ')}: open the sizes to see them` : ''].filter(Boolean).join('. '),
      'crop/social', { target: s[0] });
  }

  // Each rule: a pattern over the whole text (case ignored) and what to answer. The first that matches answers.
  const RULES = [
    // #777 on white, contrast 777 fff, #000 vs #ffd700
    [new RegExp(`^(?:(?:colou?r\\s+)?contrast\\s+(?:of\\s+|ratio\\s+)?(${BARE})\\s+(?:on\\s+|vs\\.?\\s+|versus\\s+|against\\s+|and\\s+|over\\s+|/\\s*)?(${BARE})|(${HEX})\\s+(?:on|vs\\.?|versus|against|over)\\s+(${HEX})(?:\\s+contrast)?)$`, 'i'),
      m => contrast(m[1] || m[3], m[2] || m[4])],
    // palette #1e88e5, palette #1e88e5 analogous, #1e88e5 triadic palette
    [new RegExp(`^(?:(?:colou?r\\s+)?(?:palette|scheme)\\s+(?:for\\s+|of\\s+)?(${BARE})(?:\\s+(${SCHEME}))?|(${HEX})\\s+(${SCHEME})(?:\\s+(?:palette|scheme))?)$`, 'i'), m => {
      const base = colour(m[1] || m[3]), harmony = SCHEMES[(m[2] || m[4] || 'triadic').toLowerCase().replace(/\s+/g, ' ')], r = run('color-palette-generator', { base, harmony });
      const name = app('color-palette-generator').spec.inputs.find(i => i.id === 'harmony').options.find(o => o.value === harmony).label.replace(/\s*[(,].*$/, '');
      return say(`${name} palette for ${base}`, r.items.map(i => i.value.split(/\s+·\s+/)[0]).join(' '), '', 'colour/palette', { base, harmony });
    }],
    // #1e88e5, hex 1e88e5
    [/^(?:hex\s+)?(#[0-9a-f]{6}|#[0-9a-f]{3})$|^hex\s+([0-9a-f]{6}|[0-9a-f]{3})$/i, m => {
      const base = colour(m[1] || m[2]), [, rgb, hsl] = describe(base);
      return say(base, rgb, hsl, 'colour/palette', { base });
    }],
    // rgb(30, 136, 229), rgb 30 136 229
    [/^rgb\s*\(?\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})\s*\)?$/i, m => {
      const c = [m[1], m[2], m[3]].map(Number);
      if (c.some(n => n > 255)) L.fail('Each number in rgb() is from 0 to 255.');
      const base = L.toHex(c), [, , hsl] = describe(base);
      return say(`rgb(${c.join(', ')})`, base, hsl, 'colour/palette', { base });
    }],
    // placeholder 1200x628
    [/^(?:placeholder|dummy)(?:\s+image)?\s+(\d{1,5})\s*[x×*]\s*(\d{1,5})(?:\s*px)?$/i, m => {
      const r = run('placeholder-image-generator', { width: m[1], height: m[2] });
      return say('Placeholder image', `${L.fmt(Number(m[1]), 0)} × ${L.fmt(Number(m[2]), 0)} px`, r.items.map(i => `${i.label}: ${i.value}`).slice(1, 3).join(' · '), 'backgrounds/placeholder', { width: m[1], height: m[2] });
    }],
    // 1920x1080, 1080 x 1350 ratio
    [/^(?:(?:aspect\s+)?ratio\s+(?:of\s+)?)?(\d{1,5})\s*[x×*]\s*(\d{1,5})(?:\s*(?:px|pixels))?(?:\s+(?:aspect\s+)?ratio)?$/i, m => {
      const w = Number(m[1]), h = Number(m[2]);
      if (!w || !h) L.fail('Both sides need to be at least 1 pixel.');
      const shape = w === h ? 'square' : w > h ? 'landscape' : 'portrait';
      return say(`${L.fmt(w, 0)} × ${L.fmt(h, 0)} pixels`, app('social-media-image-sizes').ratioText(w, h), `${shape}, ${L.fmt(w * h / 1e6, 2)} megapixels`, null);
    }],
    // instagram story size, youtube thumbnail dimensions, size of a facebook cover
    [/^(?:(?:size|sizes|dimensions?)\s+(?:of|for)\s+(.+)|(.+?)\s+(?:size|sizes|dimensions?)(?:\s+in\s+(?:px|pixels))?)$/i, m => socialSize(m[1] || m[2])],
    // icon heart, heart icon, icons for home
    [/^(?:icons?\s+(?:for\s+|of\s+)?(.+)|(.+?)\s+icons?)$/i, m => {
      const q = (m[1] || m[2]).trim();
      let r; try { r = run('icon-search-open-icons', { query: q }); } catch (e) { if (e.name === 'InputError') return null; throw e; } // "website icon" is not a search
      return say(`Icons for ${q}`, r.items[1].value, 'First: ' + r.items[0].value.replace(/\s*\(.*\)$/, ''), 'icons/find', { query: q });
    }],
    // ascii hello, hello in ascii art
    [/^(?:ascii(?:\s+art)?\s+(?:for\s+|of\s+)?(.+)|(.+?)\s+in\s+ascii(?:\s+art)?)$/i, m => {
      const t = (m[1] || m[2]).trim(), r = run('ascii-art-generator', { text: t });
      return say(`“${t}” in big letters`, r.items[0].value, 'Open it to see and copy the art.', 'ascii/letters', { text: t });
    }]
  ];

  /** { kind, title, value, extra, go } or null, as shown under the search box. go: the page that shows it in full; without it, a tap copies it. */
  function answer(typed) {
    const s = String(typed).trim().replace(/[?]+$/, '').replace(/\s+/g, ' ');
    if (!s || s.length > 200) return null;
    for (const [re, make] of RULES) {
      const m = re.exec(s);
      if (!m) continue;
      try { const a = make(m); if (a) return a; } catch (e) { if (e.name !== 'InputError') throw e; return { kind: 'problem', title: e.message }; }
    }
    return null;
  }
  return { answer };
});
