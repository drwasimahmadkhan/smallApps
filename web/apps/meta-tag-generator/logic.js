(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'meta-tag-generator', name: 'Meta Tag Generator', tagline: 'SEO and social meta tags for a web page',
    features: ['Title, description, canonical and robots tags', 'Open Graph tags for Facebook, WhatsApp and LinkedIn previews', 'Twitter / X card tags', 'Length checks for title and description', 'Every value safely escaped'] };
  const TYPES = ['website', 'article', 'product', 'profile'];
  const ROBOTS = ['index, follow', 'noindex, follow', 'index, nofollow', 'noindex, nofollow'];

  function attr(s) { return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }
  function oneLine(s) { return String(s || '').replace(/\s+/g, ' ').trim(); }
  function absUrl(s, label) {
    const t = String(s || '').trim();
    if (!t) return '';
    let u; try { u = new URL(t); } catch (e) { L.fail(`${label} must be a full address starting with https:// (social sites cannot use a relative path).`); }
    if (u.protocol !== 'https:' && u.protocol !== 'http:') L.fail(`${label} must start with https:// or http://.`);
    return u.href;
  }

  /** Validated fields → list of [kind, key, value] tags. */
  function buildTags(f) {
    const title = oneLine(f.title), desc = oneLine(f.description);
    if (!title) L.fail('Enter the page title.');
    if (title.length > 300 || desc.length > 1000) L.fail('The title or description is far too long (keep the title under 300 and the description under 1,000 characters).');
    const url = absUrl(f.url, 'Page URL'), image = absUrl(f.image, 'Image URL');
    const type = String(f.type || 'website');
    if (!TYPES.includes(type)) L.fail('Choose a page type.');
    const robots = String(f.robots || ROBOTS[0]);
    if (!ROBOTS.includes(robots)) L.fail('Choose how search engines should treat the page.');
    let handle = oneLine(f.twitter).replace(/^@/, '');
    if (handle && !/^[A-Za-z0-9_]{1,15}$/.test(handle)) L.fail('A Twitter / X handle has 1 to 15 letters, digits or _ (for example @smallapps).');
    const locale = oneLine(f.locale);
    if (locale && !/^[a-z]{2,3}_[A-Z]{2}$/.test(locale)) L.fail('Write the locale as language_COUNTRY, for example en_US or ur_PK.');
    const site = oneLine(f.siteName);
    const tags = [['title', '', title]];
    if (desc) tags.push(['name', 'description', desc]);
    if (robots !== ROBOTS[0]) tags.push(['name', 'robots', robots]);
    if (url) tags.push(['link', 'canonical', url]);
    tags.push(['property', 'og:type', type], ['property', 'og:title', title]);
    if (desc) tags.push(['property', 'og:description', desc]);
    if (url) tags.push(['property', 'og:url', url]);
    if (image) tags.push(['property', 'og:image', image]);
    if (site) tags.push(['property', 'og:site_name', site]);
    if (locale) tags.push(['property', 'og:locale', locale]);
    tags.push(['name', 'twitter:card', image ? 'summary_large_image' : 'summary']);
    if (handle) tags.push(['name', 'twitter:site', '@' + handle]);
    return { tags, title, desc, url, image };
  }

  function toHtml(tags) {
    return tags.map(([kind, key, value]) => {
      if (kind === 'title') return '<title>' + attr(value) + '</title>';
      if (kind === 'link') return `<link rel="${key}" href="${attr(value)}">`;
      return `<meta ${kind}="${key}" content="${attr(value)}">`;
    }).join('\n') + '\n';
  }

  function lengthVerdict(n, lo, hi, what) {
    if (n === 0) return 'missing: search engines will pick text from the page';
    if (n < lo) return `${n} characters (short; ${lo} to ${hi} is typical for a ${what})`;
    if (n > hi) return `${n} characters (Google may cut it after about ${hi})`;
    return `${n} characters (good)`;
  }

  const spec = {
    inputs: [
      { id: 'title', label: 'Page title', type: 'text', value: 'Zakat Calculator 2026: Gold, Silver & Cash | Example Finance', wide: true },
      { id: 'description', label: 'Description', type: 'textarea', rows: 3, value: 'Work out the zakat you owe on gold, silver, cash and savings in rupees, using today\'s nisab. Free, private and works on your phone.' },
      { id: 'url', label: 'Page URL (canonical)', type: 'text', value: 'https://www.example.com/zakat-calculator' },
      { id: 'image', label: 'Share image URL (1200 × 630 works best)', type: 'text', value: 'https://www.example.com/images/zakat-share.png' },
      { id: 'siteName', label: 'Site name', type: 'text', value: 'Example Finance' },
      { id: 'type', label: 'Page type', type: 'select', value: 'website', options: TYPES },
      { id: 'twitter', label: 'Twitter / X handle (optional)', type: 'text', value: '' },
      { id: 'locale', label: 'Locale (optional, e.g. en_US, ur_PK)', type: 'text', value: '' },
      { id: 'robots', label: 'Search engines', type: 'select', value: ROBOTS[0], options: ROBOTS.map(r => ({ value: r, label: r })) }
    ],
    compute(v) {
      const b = buildTags(v);
      const html = toHtml(b.tags);
      return {
        items: [{ label: 'Title length', value: lengthVerdict([...b.title].length, 30, 60, 'title') },
          { label: 'Description length', value: lengthVerdict([...b.desc].length, 70, 160, 'description') },
          { label: 'Share preview image', value: b.image ? 'set (large card)' : 'none (small card without a picture)' },
          { label: 'Tags', value: String(b.tags.length) }],
        text: html, filename: 'meta-tags.html',
        table: { columns: ['Tag', 'Content'], rows: b.tags.map(t => [t[0] === 'title' ? '<title>' : t[0] === 'link' ? 'link rel=' + t[1] : t[1], t[2]]) },
        note: 'Paste inside <head>. Twitter / X reads the og: tags when its own title and description tags are missing, so they are not repeated.'
      };
    }
  };
  return { meta, spec, buildTags, toHtml, lengthVerdict };
});
