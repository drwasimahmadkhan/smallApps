const test = require('node:test');
const assert = require('node:assert/strict');
const { cite, initials, apaAuthors, parseAuthors, ordinal, spec } = require('./logic.js');
const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
const md = o => cite({ ...d, ...o }).ref.md;

test('APA 7 book: the APA manual\'s own example (defaults)', () => {
  const r = cite(d);
  assert.equal(r.ref.md, 'Jackson, L. M. (2019). *The psychology of prejudice: From attitudes to social action* (2nd ed.). American Psychological Association. https://doi.org/10.1037/0000168-000');
  assert.equal(r.inText, '(Jackson, 2019)');
  assert.equal(r.narrative, 'Jackson (2019)');
  assert.match(r.ref.html, /<i>The psychology of prejudice: From attitudes to social action<\/i> \(2nd ed\.\)/);
});

test('APA 7 web pages: person, organisation as its own site, and no date with retrieval date', () => {
  assert.equal(md({ type: 'website', authors: 'Bologna, Caroline', date: '2019-10-31', title: 'Why some people with anxiety love watching horror movies', container: 'HuffPost', edition: '', url: 'https://www.huffpost.com/entry/x' }),
    'Bologna, C. (2019, October 31). *Why some people with anxiety love watching horror movies*. HuffPost. https://www.huffpost.com/entry/x');
  assert.equal(md({ type: 'website', authorType: 'org', authors: 'World Health Organization', date: '2018-05-24', title: 'The top 10 causes of death', container: 'World Health Organization', url: 'https://www.who.int/x' }),
    'World Health Organization. (2018, May 24). *The top 10 causes of death*. https://www.who.int/x');
  const r = cite({ ...d, type: 'website', authorType: 'org', authors: 'U.S. Census Bureau', date: '', title: 'U.S. and world population clock', container: 'U.S. Department of Commerce', url: 'https://www.census.gov/popclock/', accessed: '2019-07-03' });
  assert.equal(r.ref.md, 'U.S. Census Bureau. (n.d.). *U.S. and world population clock*. U.S. Department of Commerce. Retrieved July 3, 2019, from https://www.census.gov/popclock/');
  assert.equal(r.inText, '(U.S. Census Bureau, n.d.)');
});

test('MLA 9 books and web pages: standard handbook examples', () => {
  const mla = { style: 'mla', edition: '', url: '' };
  const r = cite({ ...d, ...mla, authors: 'Morrison, Toni', date: '1987', title: 'Beloved', container: 'Alfred A. Knopf', page: '45' });
  assert.equal(r.ref.md, 'Morrison, Toni. *Beloved*. Alfred A. Knopf, 1987.');
  assert.equal(r.inText, '(Morrison 45)');
  assert.equal(md({ ...mla, authors: 'Dorris, Michael\nErdrich, Louise', date: '1991', title: 'The Crown of Columbus', container: 'HarperCollins' }), 'Dorris, Michael, and Louise Erdrich. *The Crown of Columbus*. HarperCollins, 1991.');
  assert.equal(md({ ...mla, authors: 'Rees, Nigel', date: '1999', title: 'Sayings', container: 'Penguin', edition: '3' }), 'Rees, Nigel. *Sayings*. 3rd ed., Penguin, 1999.');
  assert.equal(md({ ...mla, type: 'website', authors: 'Hollmichel, Stefanie', date: '2013-04-25', title: 'The Reading Brain: Differences between Digital and Print', container: 'So Many Books, So Little Time', url: 'https://somanybooksblog.com/2013/04/25/the-reading-brain/', accessed: '2013-10-04' }),
    'Hollmichel, Stefanie. “The Reading Brain: Differences between Digital and Print.” *So Many Books, So Little Time*, 25 Apr. 2013, somanybooksblog.com/2013/04/25/the-reading-brain/. Accessed 4 Oct. 2013.');
  assert.equal(cite({ ...d, ...mla, authors: 'A, B\nC, D\nE, F' }).inText, '(A et al.)');
});

test('author lists, initials and ordinals', () => {
  assert.equal(initials('Jean-Paul'), 'J.-P.');
  assert.equal(initials('J. R. R.'), 'J. R. R.');
  assert.equal(apaAuthors(parseAuthors('Khan, Ayesha\nAli, Bilal Ahmed', 'people')), 'Khan, A., & Ali, B. A.');
  assert.equal(apaAuthors(parseAuthors('King, Martin Luther, Jr.', 'people')), 'King, M. L., Jr.');
  const many = Array.from({ length: 22 }, (_, i) => `L${i + 1}, F`).join('\n');
  assert.match(apaAuthors(parseAuthors(many, 'people')), /^L1, F\., .*L19, F\., \. \. \. L22, F\.$/);
  assert.deepEqual([1, 2, 3, 4, 11, 12, 13, 21, 22, 101].map(ordinal), ['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '101st']);
  assert.equal(cite({ ...d, authors: 'A, B\nC, D', page: '45-47' }).inText, '(A & C, 2019, pp. 45–47)');
});

test('no author: the title moves to the front', () => {
  assert.equal(md({ authorType: 'none', authors: '', title: "Merriam-Webster's collegiate dictionary", edition: '11', date: '2003', container: 'Merriam-Webster', url: '' }),
    "*Merriam-Webster's collegiate dictionary* (11th ed.). (2003). Merriam-Webster.");
});

test('refuses incomplete or malformed details with friendly messages', () => {
  assert.throws(() => cite({ ...d, authors: 'Lynne Jackson' }), /Last, First/);
  assert.throws(() => cite({ ...d, title: '  ' }), /Enter the title/);
  assert.throws(() => cite({ ...d, date: '31/10/2019' }), /Write the date as a year/);
  assert.throws(() => cite({ ...d, date: '2019-02-30' }), /not a real calendar date/);
  assert.throws(() => cite({ ...d, url: 'www.example.com' }), /http/);
  assert.throws(() => cite({ ...d, edition: 'second' }), /edition as a number/);
  assert.throws(() => cite({ ...d, type: 'website', url: '' }), /address \(URL\)/);
});
