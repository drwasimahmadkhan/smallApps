(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'sitemap-xml-generator', name: 'Sitemap XML Generator', tagline: 'Build sitemap.xml from a list of URLs',
    features: ['Paste full URLs or paths like /about with a base address', 'Optional last-modified date per line or for all', 'Characters like & and Urdu letters escaped correctly', 'Duplicates removed; checks every URL is on the same site', 'Follows the sitemaps.org 0.9 protocol and its 50,000-URL limit'] };
  const FREQ = ['', 'always', 'hourly', 'daily', 'weekly', 'monthly', 'yearly', 'never'];
  const MAX_URLS = 50000;

  function xmlEscape(s) { return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[c])); }

  /** Parse "URL [YYYY-MM-DD]" lines into entries, resolving paths against the base. */
  function parseList(text, base) {
    let baseUrl = null;
    const b = String(base || '').trim();
    if (b) {
      try { baseUrl = new URL(b); } catch (e) { L.fail('The base address must be a full address like https://www.example.com'); }
      if (!/^https?:$/.test(baseUrl.protocol)) L.fail('The base address must start with https:// or http://.');
    }
    const entries = [], seen = new Set();
    let dupes = 0, origin = null;
    L.lines(text).forEach((raw, i) => {
      const line = raw.trim();
      if (!line || line.startsWith('#')) return;
      const parts = line.split(/\s+/);
      if (parts.length > 2) L.fail(`Line ${i + 1}: write a URL, optionally followed by a date (YYYY-MM-DD). Spaces inside a URL must be written as %20.`);
      const [u, d] = parts;
      let url;
      if (/^[a-z][a-z0-9+.-]*:/i.test(u)) {
        try { url = new URL(u); } catch (e) { L.fail(`Line ${i + 1}: "${u}" is not a valid URL.`); }
      } else if (u.startsWith('/')) {
        if (!baseUrl) L.fail(`Line ${i + 1}: "${u}" is a path. Fill in the base address (https://…) or use full URLs.`);
        url = new URL(u, baseUrl);
      } else L.fail(`Line ${i + 1}: "${u}" must be a full URL (https://…) or a path starting with /.`);
      if (!/^https?:$/.test(url.protocol)) L.fail(`Line ${i + 1}: only http:// and https:// addresses can go in a sitemap.`);
      url.hash = '';
      if (origin === null) origin = url.origin;
      else if (url.origin !== origin) L.fail(`Line ${i + 1}: ${url.origin} is a different site from ${origin}. A sitemap may only list pages of one site (same protocol and host).`);
      if (url.href.length > 2048) L.fail(`Line ${i + 1}: the URL is longer than 2,048 characters.`);
      const lastmod = d === undefined ? '' : L.formatDate(L.parseDate(d, `the date on line ${i + 1}`));
      if (seen.has(url.href)) { dupes++; return; }
      seen.add(url.href);
      entries.push({ loc: url.href, lastmod });
      if (entries.length > MAX_URLS) L.fail(`A sitemap holds at most ${MAX_URLS.toLocaleString('en-US')} URLs. Split the list into several sitemaps.`);
    });
    return { entries, dupes };
  }

  /** L.num, but refuses 0x/0b/0o forms and other non-decimal text. */
  function plainNum(s, label, o) {
    if (!/^[-+]?(\d+\.?\d*|\.\d+)$/.test(String(s).trim().replace(/,/g, ''))) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, o);
  }

  function priorityText(p) { const s = String(Number(p.toFixed(2))); return s.includes('.') ? s : s + '.0'; }

  function toXml(entries, o) {
    const out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'];
    for (const e of entries) {
      out.push('  <url>', '    <loc>' + xmlEscape(e.loc) + '</loc>');
      const lm = e.lastmod || o.lastmod;
      if (lm) out.push('    <lastmod>' + lm + '</lastmod>');
      if (o.changefreq) out.push('    <changefreq>' + o.changefreq + '</changefreq>');
      if (o.priority !== null) out.push('    <priority>' + priorityText(o.priority) + '</priority>');
      out.push('  </url>');
    }
    out.push('</urlset>');
    return out.join('\n') + '\n';
  }

  const spec = {
    inputs: [
      { id: 'urls', label: 'URLs or paths, one per line (optionally followed by a date)', type: 'textarea', wide: true,
        value: 'https://www.example.com/\nhttps://www.example.com/about 2026-11-02\n/blog/zakat-guide?lang=ur&ref=home\n/blog/zakat-guide?lang=ur&ref=home' },
      { id: 'base', label: 'Base address for paths (optional)', type: 'text', value: 'https://www.example.com' },
      { id: 'lastmod', label: 'Last modified for lines without a date (YYYY-MM-DD, optional)', type: 'text', value: '' },
      { id: 'changefreq', label: 'Change frequency (optional)', type: 'select', value: '', options: FREQ.map(f => ({ value: f, label: f || 'Leave out' })) },
      { id: 'priority', label: 'Priority 0.0 to 1.0 (optional)', type: 'number', value: '' }
    ],
    compute(v) {
      if (!String(v.urls || '').trim()) L.fail('Paste at least one URL.');
      if (!FREQ.includes(String(v.changefreq || ''))) L.fail('Choose a change frequency.');
      const lmRaw = String(v.lastmod || '').trim();
      const lastmod = lmRaw ? L.formatDate(L.parseDate(lmRaw, 'Last modified')) : '';
      const pRaw = String(v.priority === undefined ? '' : v.priority).trim();
      const priority = pRaw === '' ? null : plainNum(pRaw, 'Priority', { min: 0, max: 1 });
      const { entries, dupes } = parseList(v.urls, v.base);
      if (!entries.length) L.fail('Paste at least one URL.');
      const xml = toXml(entries, { lastmod, changefreq: v.changefreq || '', priority });
      const bytes = new TextEncoder().encode(xml).length;
      return {
        items: [{ label: 'URLs in sitemap', value: String(entries.length) }, { label: 'Duplicates removed', value: String(dupes) },
          { label: 'File size', value: bytes < 1024 ? bytes + ' bytes' : L.fmt(bytes / 1024, 1) + ' KB' + (bytes > 52428800 ? ' (over the 50 MB limit: split it)' : '') }],
        text: xml, filename: 'sitemap.xml', mime: 'application/xml',
        table: { caption: 'URLs (first 200)', columns: ['URL', 'Last modified'], rows: entries.slice(0, 200).map(e => [e.loc, e.lastmod || lastmod || '—']) },
        note: 'Upload to the root of the site and add a "Sitemap:" line to robots.txt. Google ignores changefreq and priority; an accurate lastmod helps most.'
      };
    }
  };
  return { meta, spec, parseList, toXml, xmlEscape };
});
