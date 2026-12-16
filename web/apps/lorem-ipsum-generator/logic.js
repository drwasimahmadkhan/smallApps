(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'lorem-ipsum-generator', name: 'Lorem Ipsum Generator', tagline: 'Placeholder paragraphs, sentences or words',
    features: ['Paragraphs, sentences or an exact word count', 'Classic "Lorem ipsum dolor sit amet" start', 'Same seed gives the same text', 'Plain text or HTML <p> tags'] };
  const WORDS = 'lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et dolore magna aliqua enim ad minim veniam quis nostrud exercitation ullamco laboris nisi aliquip ex ea commodo consequat duis aute irure in reprehenderit voluptate velit esse cillum fugiat nulla pariatur excepteur sint occaecat cupidatat non proident sunt culpa qui officia deserunt mollit anim id est laborum'.split(' ');
  const CLASSIC = 'Lorem ipsum dolor sit amet, consectetur adipiscing elit';
  function generate(kind, count, seed, classic) {
    const rand = L.rng(seed);
    let last = '';
    // Never the same word twice in a row ("dolor dolor" looks like a typo).
    const word = () => { let w; do { w = WORDS[Math.floor(rand() * WORDS.length)]; } while (w === last); last = w; return w; };
    const sentence = () => {
      const n = L.randInt(rand, 6, 14), ws = Array.from({ length: n }, word);
      if (n > 8 && rand() < 0.5) ws[L.randInt(rand, 3, n - 3)] += ',';
      const s = ws.join(' ');
      return s[0].toUpperCase() + s.slice(1) + '.';
    };
    const paragraph = () => Array.from({ length: L.randInt(rand, 4, 7) }, sentence).join(' ');
    let parts;
    if (kind === 'words') {
      const start = classic ? CLASSIC.replace(',', '').toLowerCase().split(' ').slice(0, count) : [];
      if (start.length) last = start[start.length - 1];
      const ws = start.concat(Array.from({ length: count - start.length }, word));
      const s = ws.join(' ');
      return [s[0].toUpperCase() + s.slice(1)];
    }
    parts = Array.from({ length: count }, kind === 'sentences' ? sentence : paragraph);
    if (classic) parts[0] = CLASSIC + '. ' + parts[0].split('. ').slice(1).join('. ');
    parts[0] = parts[0].replace(/\.\s*$/, '.').replace(/^\. /, '');
    return kind === 'sentences' ? [parts.join(' ')] : parts;
  }
  /** Only plain decimal digits: refuses 0x10, 1e2 and words that L.num would otherwise read as numbers. */
  function digits(value, label) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s === '') L.fail(`Enter ${label === 'Seed' ? 'a seed' : 'how many you want'}.`);
    if (!/^-?\d+(\.\d+)?$/.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return s;
  }
  const spec = {
    inputs: [
      { id: 'kind', label: 'Generate', type: 'select', value: 'paragraphs', options: [{ value: 'paragraphs', label: 'Paragraphs' }, { value: 'sentences', label: 'Sentences' }, { value: 'words', label: 'Words' }] },
      { id: 'count', label: 'How many', type: 'number', value: '3' },
      { id: 'classic', label: 'Start with "Lorem ipsum dolor sit amet"', type: 'checkbox', value: true },
      { id: 'html', label: 'Wrap paragraphs in <p> tags', type: 'checkbox', value: false },
      { id: 'seed', label: 'Seed (change for different text)', type: 'number', value: '1' }
    ],
    compute(v) {
      if (!['paragraphs', 'sentences', 'words'].includes(v.kind)) L.fail('Choose paragraphs, sentences or words.');
      const max = v.kind === 'words' ? 10000 : v.kind === 'sentences' ? 500 : 100;
      const n = L.num(digits(v.count, 'How many'), 'How many', { integer: true, min: 1, max });
      const seedText = String(v.seed === undefined || v.seed === null ? '' : v.seed).trim();
      const seed = seedText === '' ? 1 : L.num(digits(seedText, 'Seed'), 'Seed', { integer: true, min: 0, max: 4294967295 });
      const parts = generate(v.kind, n, seed, v.classic);
      const text = v.html ? parts.map(p => '<p>' + p + '</p>').join('\n') : parts.join('\n\n');
      const words = parts.join(' ').split(/\s+/).length;
      const sentences = (parts.join(' ').match(/\./g) || []).length;
      return { items: [{ label: 'Words', value: String(words) }, { label: 'Sentences', value: String(sentences) }, { label: 'Characters', value: L.fmt(text.length, 0) + (v.html ? ' (with tags)' : '') }], text, filename: v.html ? 'lorem.html' : 'lorem.txt' };
    }
  };
  return { meta, spec, generate };
});
