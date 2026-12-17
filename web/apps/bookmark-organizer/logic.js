(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'bookmark-organizer',
    name: 'Bookmark Organizer',
    tagline: 'Save links with tags in the browser',
    features: ['Links with a title and any number of tags, saved in this browser',
      'Filter by a tag and search titles, sites and links',
      'Tag counts, and links saved twice are pointed out (www, a trailing slash and #anchors ignored)',
      'Only web links (http and https) are accepted; "dawn.com" is read as https://dawn.com/',
      'Download a bookmarks file that Chrome, Edge and Firefox can import (one folder per first tag)']
  };
  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  /** A web link from what was typed: adds https:// when there is no scheme; refuses anything but http(s). */
  function readUrl(raw, where) {
    let s = str(raw);
    if (!s) L.fail(`${where}: paste the link.`);
    if (/\s/.test(s)) L.fail(`${where}: a link cannot contain spaces.`);
    if (!/^[a-z][a-z0-9+.-]*:/i.test(s)) s = 'https://' + s;
    let u;
    try { u = new URL(s); } catch (e) { L.fail(`${where}: "${str(raw)}" is not a valid web link.`); }
    if (u.protocol !== 'http:' && u.protocol !== 'https:') L.fail(`${where}: only http and https links can be saved.`);
    if (!u.hostname || (!u.hostname.includes('.') && u.hostname !== 'localhost')) L.fail(`${where}: "${str(raw)}" has no proper site name.`);
    if (u.href.length > 2000) L.fail(`${where}: the link is longer than 2,000 characters.`);
    return u;
  }
  /** Same page? Ignores case of the site, a leading www., a trailing slash and the #anchor. */
  function sameKey(u) {
    return `${u.hostname.replace(/^www\./, '')}${u.port ? ':' + u.port : ''}${u.pathname.replace(/\/+$/, '')}${u.search}`;
  }
  const site = u => u.hostname.replace(/^www\./, '');
  const readTags = raw => [...new Set(str(raw).split(',').map(t => t.trim().toLowerCase().replace(/\s+/g, ' ')).filter(Boolean))];

  function readBookmarks(rows) {
    return rows.map((r, i) => {
      if (!str(r.title) && !str(r.url) && !str(r.tags)) return null;
      const where = `Row ${i + 1}`;
      const u = readUrl(r.url, where);
      const title = str(r.title) || site(u);
      if (title.length > 200) L.fail(`${where}: keep the title under 200 characters.`);
      const tags = readTags(r.tags);
      if (tags.some(t => t.length > 40)) L.fail(`${where}: keep each tag under 40 characters.`);
      return { title, url: u.href, u, tags, row: i + 1 };
    }).filter(Boolean);
  }

  /** Netscape bookmark file (the format browsers import), one folder per first tag. */
  function exportHtml(list) {
    const groups = new Map();
    for (const b of list) {
      const g = b.tags[0] || 'untagged';
      if (!groups.has(g)) groups.set(g, []);
      groups.get(g).push(b);
    }
    const out = ['<!DOCTYPE NETSCAPE-Bookmark-file-1>', '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">', '<TITLE>Bookmarks</TITLE>', '<H1>Bookmarks</H1>', '<DL><p>'];
    for (const [g, bs] of [...groups].sort((a, b) => a[0].localeCompare(b[0]))) {
      out.push(`    <DT><H3>${esc(g)}</H3>`, '    <DL><p>');
      for (const b of bs) out.push(`        <DT><A HREF="${esc(b.url)}"${b.tags.length ? ` TAGS="${esc(b.tags.join(','))}"` : ''}>${esc(b.title)}</A>`);
      out.push('    </DL><p>');
    }
    out.push('</DL><p>');
    return out.join('\n') + '\n';
  }

  const spec = {
    inputs: [
      { id: 'bookmarks', label: 'Bookmarks', type: 'rows', rowName: 'link', columns: [
        { id: 'title', label: 'Title', placeholder: 'Dawn News' },
        { id: 'url', label: 'Link', placeholder: 'https://www.dawn.com' },
        { id: 'tags', label: 'Tags (comma separated)', placeholder: 'news, pakistan' }],
        value: [
          { title: 'Dawn News', url: 'https://www.dawn.com/', tags: 'news, pakistan' },
          { title: 'FBR IRIS (tax returns)', url: 'https://iris.fbr.gov.pk', tags: 'tax, pakistan' },
          { title: 'MDN Web Docs', url: 'https://developer.mozilla.org/en-US/', tags: 'dev' },
          { title: 'Daraz', url: 'daraz.pk', tags: 'shopping' }
        ] },
      { id: 'tag', label: 'Show only this tag (optional)', type: 'text', value: '' },
      { id: 'search', label: 'Search titles and links (optional)', type: 'text', value: '' },
      { id: 'sort', label: 'Sort by', type: 'select', value: 'added', options: [{ value: 'added', label: 'Order added' }, { value: 'title', label: 'Title A to Z' }, { value: 'site', label: 'Site A to Z' }] }
    ],
    compute(v) {
      const rows = Array.isArray(v.bookmarks) ? v.bookmarks : [];
      if (rows.length > 2000) L.fail('Keep the list under 2,000 links.');
      const sort = str(v.sort) || 'added';
      L.choice({ added: 1, title: 1, site: 1 }, sort, 'sort order');
      const all = readBookmarks(rows);
      const note = 'Saved in this browser only. The page cannot open links for you: copy a link from the table, or download the bookmarks file and import it in your browser (Settings > Bookmarks > Import).';
      if (!all.length) return { items: [{ label: 'Bookmarks', value: 'None yet: press "+ Add link"' }], note };
      const tag = str(v.tag).toLowerCase();
      const terms = str(v.search).toLowerCase().split(/\s+/).filter(Boolean);
      let list = all.filter(b => (!tag || b.tags.includes(tag)) && terms.every(t => (b.title + ' ' + b.url).toLowerCase().includes(t)));
      if (sort === 'title') list = list.slice().sort((a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: 'base' }) || a.row - b.row);
      if (sort === 'site') list = list.slice().sort((a, b) => site(a.u).localeCompare(site(b.u)) || a.row - b.row);
      const counts = new Map();
      for (const b of all) for (const t of b.tags) counts.set(t, (counts.get(t) || 0) + 1);
      const tagList = [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
      const seen = new Map(), dups = [];
      for (const b of all) {
        const k = sameKey(b.u);
        if (seen.has(k)) dups.push(`row ${b.row} repeats row ${seen.get(k)}`); else seen.set(k, b.row);
      }
      const items = [
        { label: 'Bookmarks', value: tag || terms.length ? `${list.length} shown of ${all.length}` : String(all.length) },
        { label: 'Tags', value: tagList.length ? tagList.slice(0, 8).map(([t, n]) => `${t} (${n})`).join(', ') + (tagList.length > 8 ? ` and ${tagList.length - 8} more` : '') : 'none yet' },
        { label: 'Saved twice', value: dups.length ? dups.join('; ') : 'none', highlight: dups.length > 0 },
        { label: 'Untagged', value: String(all.filter(b => !b.tags.length).length) }
      ];
      if (tag && !counts.has(tag)) items.push({ label: 'Tag filter', value: `No link has the tag "${tag}"` });
      return {
        items,
        table: { caption: tag ? `Tagged "${tag}"` : 'Your links', columns: ['Title', 'Site', 'Tags', 'Link'], rows: list.map(b => [b.title, site(b.u), b.tags.join(', '), b.url]) },
        bars: tagList.slice(0, 10).map(([t, n]) => ({ label: t, value: n, display: String(n) })),
        text: exportHtml(list), filename: 'bookmarks.html', mime: 'text/html',
        note
      };
    }
  };
  return { meta, spec, readUrl, sameKey, readTags, exportHtml };
});
