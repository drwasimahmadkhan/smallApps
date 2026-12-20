(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'citation-generator', name: 'Citation Generator', tagline: 'APA and MLA citations for books and websites',
    features: ['APA 7th edition and MLA 9th edition', 'Books (with edition and DOI) and web pages (with retrieval or access dates)', 'One to many authors, or an organisation as author, or no author',
      'Reference list entry plus in-text citations, with or without a page number', 'Italic parts marked so you can format them in Word or Google Docs'] };

  const MLA_MONTHS = ['Jan.', 'Feb.', 'Mar.', 'Apr.', 'May', 'June', 'July', 'Aug.', 'Sept.', 'Oct.', 'Nov.', 'Dec.'];
  const clean = s => String(s || '').trim().replace(/\s+/g, ' ');
  const endDot = s => /[.?!]$/.test(s) ? s : s + '.';

  /** "Last, Given Names[, Suffix]" lines -> people; organisation lines kept whole. */
  function parseAuthors(text, kind) {
    const lines = String(text || '').split(/\r?\n/).map(clean).filter(Boolean);
    if (kind === 'none') return [];
    if (!lines.length) L.fail(kind === 'org' ? 'Type the organisation\'s name, or choose "No author".' : 'Add at least one author as Last, First (for example Jackson, Lynne M.), or choose "No author".');
    if (lines.length > 100) L.fail('Use at most 100 authors.');
    if (kind === 'org') return lines.map(name => ({ org: name }));
    return lines.map((line, i) => {
      const parts = line.split(',').map(s => s.trim());
      if (parts.length < 2 || !parts[0] || !parts[1]) L.fail(`Author ${i + 1} ("${line}"): write people as Last, First (for example Rees, Nigel). For a company or group choose "Organisation".`);
      if (parts.length > 3) L.fail(`Author ${i + 1} ("${line}") has too many commas; use Last, First or Last, First, Jr.`);
      if (!/\p{L}/u.test(parts[0] + parts[1])) L.fail(`Author ${i + 1} ("${line}") has no letters.`);
      return { last: parts[0], given: parts[1], suffix: parts[2] || '' };
    });
  }

  /** APA initials: "Lynne M." -> "L. M.", "Jean-Paul" -> "J.-P.". */
  function initials(given) {
    return given.split(/\s+/).filter(Boolean).map(tok => tok.split('-').filter(Boolean).map(p => p.replace(/[^\p{L}]/gu, '').charAt(0).toUpperCase() + '.').join('-')).join(' ');
  }

  function apaName(a) { return a.org || `${a.last}, ${initials(a.given)}${a.suffix ? ', ' + a.suffix : ''}`; }
  function apaAuthors(list) {
    const n = list.map(apaName);
    if (n.length === 1) return n[0];
    if (n.length <= 20) return n.slice(0, -1).join(', ') + ', & ' + n[n.length - 1];
    return n.slice(0, 19).join(', ') + ', . . . ' + n[n.length - 1];
  }
  function mlaAuthors(list) {
    if (list[0].org) return list.map(a => a.org).join(', and ');
    const first = a => `${a.last}, ${a.given}${a.suffix ? ', ' + a.suffix : ''}`;
    const later = a => `${a.given} ${a.last}${a.suffix ? ', ' + a.suffix : ''}`;
    if (list.length === 1) return first(list[0]);
    if (list.length === 2) return `${first(list[0])}, and ${later(list[1])}`;
    return first(list[0]) + ', et al';
  }

  /** "", "2019", "2019-10" or "2019-10-31". */
  function parsePubDate(s) {
    const t = clean(s);
    if (!t) return null;
    let m = /^(\d{4})$/.exec(t);
    const yearOk = y => { if (y < 1000 || y > 2100) L.fail('The year should be between 1000 and 2100.'); return y; };
    if (m) return { y: yearOk(+m[1]) };
    m = /^(\d{4})-(\d{2})$/.exec(t);
    if (m) { if (+m[2] < 1 || +m[2] > 12) L.fail('The month must be 01 to 12.'); return { y: yearOk(+m[1]), m: +m[2] }; }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(t)) L.fail('Write the date as a year (2019), year and month (2019-10) or a full date (2019-10-31). Leave it empty if there is none.');
    const d = L.parseDate(t, 'Publication date');
    return { y: yearOk(d.getUTCFullYear()), m: d.getUTCMonth() + 1, d: d.getUTCDate() };
  }
  const apaDate = (d, yearOnly) => !d ? 'n.d.' : yearOnly || !d.m ? String(d.y) : `${d.y}, ${L.MONTHS[d.m - 1]}${d.d ? ' ' + d.d : ''}`;
  const mlaDate = d => !d ? '' : (d.d ? d.d + ' ' : '') + (d.m ? MLA_MONTHS[d.m - 1] + ' ' : '') + d.y;

  function ordinal(n) { const s = n % 100 >= 11 && n % 100 <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'); return n + s; }

  function parseLink(s) {
    const t = clean(s);
    if (!t) return '';
    const doi = /^(?:doi:\s*|https?:\/\/(?:dx\.)?doi\.org\/)?(10\.\d{4,9}\/\S+)$/i.exec(t);
    if (doi) return 'https://doi.org/' + doi[1];
    if (!/^https?:\/\/[^\s.]+\.[^\s]+$/i.test(t)) L.fail('The link must start with http:// or https://, or be a DOI like 10.1037/0000168-000.');
    return t;
  }

  /** Each part is [text, italic?]; joined to plain text, Markdown (*italic*) and HTML (<i>). */
  function render(parts) {
    const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    return { plain: parts.map(p => p[0]).join('').trim(), md: parts.map(p => p[1] ? '*' + p[0] + '*' : p[0]).join('').trim(), html: parts.map(p => p[1] ? '<i>' + esc(p[0]) + '</i>' : esc(p[0])).join('').trim(),
      italic: parts.filter(p => p[1]).map(p => p[0]).join(' / ') };
  }

  function cite(v) {
    const style = v.style, type = v.type;
    if (!['apa', 'mla'].includes(style)) L.fail('Choose APA or MLA.');
    if (!['book', 'website'].includes(type)) L.fail('Choose a book or a web page.');
    if (!['people', 'org', 'none'].includes(v.authorType)) L.fail('Choose who the author is.');
    const authors = parseAuthors(v.authors, v.authorType);
    const title = clean(v.title).replace(/(?<!\.\.)\.$/, ''); // the style adds its own full stop; ? and ! are kept
    if (!title) L.fail('Enter the title.');
    if (title.length > 500) L.fail('The title is too long (over 500 characters).');
    const date = parsePubDate(v.date);
    const container = clean(v.container);
    const link = parseLink(v.url);
    if (type === 'website' && !link) L.fail('Enter the web page\'s address (URL).');
    let ed = 0;
    const edRaw = clean(v.edition);
    if (type === 'book' && edRaw) {
      if (!/^\d+$/.test(edRaw)) L.fail('Enter the edition as a number, like 2 for the second edition.');
      ed = L.num(edRaw, 'Edition', { integer: true, min: 1, max: 200 });
    }
    const accRaw = clean(v.accessed);
    const accessed = accRaw ? L.parseDate(accRaw, 'Date you read it') : null;
    const page = clean(v.page);
    if (page && !/^[\divxlcIVXLC]+(\s*[-–]\s*[\divxlcIVXLC]+)?$/.test(page)) L.fail('Write the page as a number or a range, like 45 or 45-47.');
    const pageRange = /[-–]/.test(page);

    const parts = [];
    let inText, narrative;
    const n = authors.length;
    const lastName = a => a.org || a.last;
    if (style === 'apa') {
      const sameAsAuthor = n === 1 && authors[0].org && authors[0].org.toLowerCase() === container.toLowerCase();
      const dateStr = apaDate(date, type === 'book');
      const titleEnd = /[?!]$/.test(title) ? '' : '.';
      const edStr = ed > 1 ? ` (${ordinal(ed)} ed.)` : '';
      if (n) parts.push([endDot(apaAuthors(authors)) + ` (${dateStr}). `, false], [title, true], [edStr ? edStr + '. ' : titleEnd + ' ', false]);
      else parts.push([title, true], [(edStr ? edStr + '.' : titleEnd) + ` (${dateStr}). `, false]); // no author: the title moves to the front
      if (container && !sameAsAuthor) parts.push([endDot(container) + ' ', false]);
      if (type === 'website' && !date && accessed) parts.push([`Retrieved ${L.MONTHS[accessed.getUTCMonth()]} ${accessed.getUTCDate()}, ${accessed.getUTCFullYear()}, from ${link}`, false]);
      else if (link) parts.push([link, false]);
      const y = date ? String(date.y) : 'n.d.';
      const who = n === 0 ? null : n === 1 ? lastName(authors[0]) : n === 2 ? `${lastName(authors[0])} & ${lastName(authors[1])}` : `${lastName(authors[0])} et al.`;
      const pg = page ? `, ${pageRange ? 'pp.' : 'p.'} ${page.replace(/\s*[-–]\s*/, '–')}` : '';
      inText = who ? `(${who}, ${y}${pg})` : `(${title}, ${y}${pg})`;
      narrative = who ? `${who.replace(' & ', ' and ')} (${y}${pg})` : `${title} (${y}${pg})`;
    } else {
      const authorFirst = n && !(n === 1 && authors[0].org && authors[0].org.toLowerCase() === container.toLowerCase());
      if (authorFirst) parts.push([endDot(mlaAuthors(authors)) + ' ', false]);
      const tail = [];
      if (type === 'book') {
        parts.push([title, true], [/[?!]$/.test(title) ? ' ' : '. ', false]);
        if (ed > 1) tail.push(`${ordinal(ed)} ed.`);
        if (container) tail.push(container);
        if (date) tail.push(String(date.y));
        if (link) tail.push(link.replace(/^https?:\/\//, ''));
        if (tail.length) parts.push([endDot(tail.join(', ')), false]);
      } else {
        parts.push([`“${/[.?!]$/.test(title) ? title : title + '.'}” `, false]);
        if (container) { parts.push([container, true]); tail.push(''); }
        if (date) tail.push(mlaDate(date));
        tail.push(link.replace(/^https?:\/\//, ''));
        parts.push([endDot(tail.join(', ')), false]);
        if (accessed) parts.push([` Accessed ${accessed.getUTCDate()} ${MLA_MONTHS[accessed.getUTCMonth()]} ${accessed.getUTCFullYear()}.`, false]);
      }
      const who = !authorFirst ? null : n === 1 ? lastName(authors[0]) : n === 2 ? `${lastName(authors[0])} and ${lastName(authors[1])}` : `${lastName(authors[0])} et al.`;
      const pg = page ? ' ' + page.replace(/\s*[-–]\s*/, '–') : '';
      const shortTitle = type === 'website' ? `“${title}”` : title;
      inText = `(${who || shortTitle}${pg})`;
      narrative = (who || shortTitle) + (page ? ` … (${pg.trim()})` : '');
    }
    return { ref: render(parts), inText, narrative };
  }

  const spec = {
    inputs: [
      { id: 'style', label: 'Style', type: 'select', value: 'apa', options: [{ value: 'apa', label: 'APA 7th edition' }, { value: 'mla', label: 'MLA 9th edition' }] },
      { id: 'type', label: 'Source', type: 'select', value: 'book', options: [{ value: 'book', label: 'Book' }, { value: 'website', label: 'Web page' }] },
      { id: 'authorType', label: 'Author is', type: 'select', value: 'people', options: [{ value: 'people', label: 'One or more people' }, { value: 'org', label: 'An organisation' }, { value: 'none', label: 'No author' }] },
      { id: 'authors', label: 'Authors (one per line: Last, First Middle)', type: 'textarea', rows: 3, value: 'Jackson, Lynne M.' },
      { id: 'date', label: 'Published (2019, 2019-10 or 2019-10-31; empty if none)', type: 'text', value: '2019' },
      { id: 'title', label: 'Title', type: 'text', value: 'The psychology of prejudice: From attitudes to social action', wide: true },
      { id: 'container', label: 'Publisher (book) or website name (web page)', type: 'text', value: 'American Psychological Association' },
      { id: 'edition', label: 'Edition (books, e.g. 2)', type: 'number', value: '2' },
      { id: 'url', label: 'URL or DOI (optional for books)', type: 'text', value: '10.1037/0000168-000' },
      { id: 'accessed', label: 'Date you read it (web pages)', type: 'date', value: '' },
      { id: 'page', label: 'Page for the in-text citation (optional)', type: 'text', value: '' }
    ],
    compute(v) {
      const r = cite(v);
      const caseTip = v.style === 'apa' ? 'APA uses sentence case for book and page titles: capitals only for the first word, the first word after a colon and names.' : 'MLA uses title case: capitalise the main words of titles.';
      return {
        items: [{ label: 'Reference', value: r.ref.plain }, { label: 'Put in italics', value: r.ref.italic || 'nothing' }, { label: 'In-text citation', value: r.inText }, { label: 'Narrative citation', value: r.narrative }],
        text: `${r.ref.plain}\n\nWith italics marked (*like this*):\n${r.ref.md}\n\nHTML:\n${r.ref.html}`,
        note: 'Titles are kept as you typed them. ' + caseTip + (v.style === 'apa' ? ' In a reference list, use a hanging indent and sort by the first author\'s surname.' : ' In the Works Cited list, use a hanging indent and sort alphabetically.')
      };
    }
  };
  return { meta, spec, cite, initials, parseAuthors, apaAuthors, mlaAuthors, ordinal };
});
