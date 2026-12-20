(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'password-free-quick-links',
    name: 'Password-free Quick Links',
    tagline: 'Start page of your favourite links',
    features: ['List your favourite sites in groups (Daily, Banking, Work...) and get a one-file start page',
      'No account, no password, no server: the page is a plain HTML file you keep on your own computer',
      'Set it as your browser\'s home page or new-tab page, or just bookmark it',
      'Light or dark look, an optional web search box, links in the same or a new tab',
      'Safe by design: only http and https links, every name escaped, and the page runs no scripts at all']
  };
  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const SEARCH = {
    none: null,
    duckduckgo: { label: 'DuckDuckGo', action: 'https://duckduckgo.com/' },
    google: { label: 'Google', action: 'https://www.google.com/search' },
    bing: { label: 'Bing', action: 'https://www.bing.com/search' }
  };
  const THEMES = {
    light: { bg: '#f6f7f9', card: '#ffffff', text: '#1d2330', muted: '#5b6475', link: '#0b57d0', border: '#dde1e8' },
    dark: { bg: '#15181e', card: '#1f242d', text: '#e8ebf0', muted: '#9aa3b2', link: '#8ab4f8', border: '#333a46' }
  };

  function readUrl(raw, where) {
    let s = str(raw);
    if (!s) L.fail(`${where}: paste the link.`);
    if (/\s/.test(s)) L.fail(`${where}: a link cannot contain spaces.`);
    if (!/^[a-z][a-z0-9+.-]*:/i.test(s)) s = 'https://' + s;
    let u;
    try { u = new URL(s); } catch (e) { L.fail(`${where}: "${str(raw)}" is not a valid web link.`); }
    if (u.protocol !== 'http:' && u.protocol !== 'https:') L.fail(`${where}: only http and https links can go on the page.`);
    if (!u.hostname.includes('.') && u.hostname !== 'localhost') L.fail(`${where}: "${str(raw)}" has no proper site name.`);
    return u;
  }

  /** Groups in the order they first appear, links in the order typed. */
  function readLinks(rows) {
    const groups = new Map();
    let count = 0;
    rows.forEach((r, i) => {
      if (!str(r.group) && !str(r.name) && !str(r.url)) return;
      const where = `Row ${i + 1}`;
      const u = readUrl(r.url, where);
      const name = str(r.name) || u.hostname.replace(/^www\./, '');
      const group = str(r.group) || 'Links';
      if (name.length > 60) L.fail(`${where}: keep the name under 60 characters.`);
      if (group.length > 40) L.fail(`${where}: keep the group under 40 characters.`);
      if (!groups.has(group)) groups.set(group, []);
      groups.get(group).push({ name, url: u.href, row: i + 1 });
      count++;
    });
    return { groups, count };
  }

  function page(title, groups, theme, search, newTab) {
    const t = THEMES[theme];
    const target = newTab ? ' target="_blank" rel="noopener noreferrer"' : '';
    const out = [
      '<!doctype html>', '<html lang="en">', '<head>', '<meta charset="utf-8">',
      '<meta name="viewport" content="width=device-width, initial-scale=1">',
      '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; form-action https:">',
      `<title>${esc(title)}</title>`,
      `<style>body{margin:0;font:16px/1.5 system-ui,sans-serif;background:${t.bg};color:${t.text}}main{max-width:960px;margin:0 auto;padding:24px}h1{font-size:1.5rem;margin:0 0 16px}`
        + `.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px}section{background:${t.card};border:1px solid ${t.border};border-radius:10px;padding:12px 16px}`
        + `h2{font-size:.85rem;text-transform:uppercase;letter-spacing:.05em;color:${t.muted};margin:0 0 8px}ul{list-style:none;margin:0;padding:0}li{margin:6px 0}a{color:${t.link};text-decoration:none}a:hover{text-decoration:underline}`
        + `form{margin:0 0 20px;display:flex;gap:8px}input{flex:1;padding:10px;font-size:1rem;border:1px solid ${t.border};border-radius:8px;background:${t.card};color:${t.text}}button{padding:10px 16px;border-radius:8px;border:1px solid ${t.border};background:${t.card};color:${t.text}}</style>`,
      '</head>', '<body>', '<main>', `<h1>${esc(title)}</h1>`
    ];
    if (search) out.push(`<form action="${search.action}" method="get"${newTab ? ' target="_blank"' : ''}><input name="q" placeholder="Search ${search.label}" aria-label="Search ${search.label}"><button type="submit">Search</button></form>`);
    out.push('<div class="grid">');
    for (const [g, links] of groups) {
      out.push(`<section><h2>${esc(g)}</h2><ul>`);
      for (const l of links) out.push(`<li><a href="${esc(l.url)}"${target}>${esc(l.name)}</a></li>`);
      out.push('</ul></section>');
    }
    out.push('</div>', '</main>', '</body>', '</html>');
    return out.join('\n') + '\n';
  }

  const spec = {
    inputs: [
      { id: 'links', label: 'Your links', type: 'rows', rowName: 'link', columns: [
        { id: 'group', label: 'Group', placeholder: 'Daily' },
        { id: 'name', label: 'Name', placeholder: 'Dawn' },
        { id: 'url', label: 'Link', placeholder: 'dawn.com' }],
        value: [
          { group: 'Daily', name: 'Dawn News', url: 'https://www.dawn.com' },
          { group: 'Daily', name: 'Weather (PMD)', url: 'https://www.pmd.gov.pk' },
          { group: 'Bills and tax', name: 'FBR IRIS', url: 'https://iris.fbr.gov.pk' },
          { group: 'Work', name: 'Gmail', url: 'https://mail.google.com' }
        ] },
      { id: 'title', label: 'Page title', type: 'text', value: 'My start page' },
      { id: 'theme', label: 'Look', type: 'select', value: 'light', options: [{ value: 'light', label: 'Light' }, { value: 'dark', label: 'Dark' }] },
      { id: 'search', label: 'Search box at the top', type: 'select', value: 'duckduckgo', options: Object.keys(SEARCH).map(k => ({ value: k, label: SEARCH[k] ? SEARCH[k].label : 'No search box' })) },
      { id: 'newTab', label: 'Open links in a new tab', type: 'checkbox', value: false }
    ],
    compute(v) {
      const title = str(v.title) || 'My start page';
      if (title.length > 80) L.fail('Keep the page title under 80 characters.');
      const theme = str(v.theme);
      L.choice(THEMES, theme, 'look');
      const search = L.choice(SEARCH, str(v.search), 'search box');
      const rows = Array.isArray(v.links) ? v.links : [];
      if (rows.length > 300) L.fail('Keep the start page under 300 links.');
      const { groups, count } = readLinks(rows);
      if (!count) return { items: [{ label: 'Links', value: 'None yet: press "+ Add link" to add your first site' }] };
      const seen = new Map(), dups = [];
      for (const links of groups.values()) for (const l of links) {
        const k = l.url.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '');
        if (seen.has(k)) dups.push(`row ${l.row} repeats row ${seen.get(k)}`); else seen.set(k, l.row);
      }
      const html = page(title, groups, theme, search, !!v.newTab);
      const items = [
        { label: 'Your start page', value: `${count} link${count === 1 ? '' : 's'} in ${groups.size} group${groups.size === 1 ? '' : 's'}` },
        { label: 'File size', value: `${L.fmt(new TextEncoder().encode(html).length / 1024, 1)} KB, runs no scripts` },
        { label: 'Repeated links', value: dups.length ? dups.join('; ') : 'none', highlight: dups.length > 0 },
        { label: 'To use it', value: 'Download, then open the file; to make it your home page copy its address (file:///...) into your browser\'s "On startup" or home page setting' }
      ];
      const table = { caption: 'Links on the page', columns: ['Group', 'Name', 'Link'], rows: [] };
      for (const [g, links] of groups) for (const l of links) table.rows.push([g, l.name, l.url]);
      return { items, table, text: html, filename: 'start-page.html', mime: 'text/html',
        note: 'This page lists your links only. It does not store or fill in passwords; signing in to each site stays with the site and your browser.' };
    }
  };
  return { meta, spec, readLinks, page, readUrl };
});
