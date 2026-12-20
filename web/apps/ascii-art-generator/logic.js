(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'ascii-art-generator', name: 'ASCII Art Generator', tagline: 'Turn text into ASCII banners',
    features: ['Big 5-line banner letters for A–Z, 0–9 and all keyboard symbols, in a font drawn for this app', 'Draw with #, █, *, @ or the letter itself',
      'Wraps long text to the width you choose (for code comments, terminals and README files)', 'Optional box border or code-comment frame (// or #)',
      'Copy or download as a .txt file']
  };

  // A 5-row block font made for this app. '#' marks ink.
  const G = {
    A: [' ### ', '#   #', '#####', '#   #', '#   #'], B: ['#### ', '#   #', '#### ', '#   #', '#### '], C: [' ####', '#    ', '#    ', '#    ', ' ####'],
    D: ['#### ', '#   #', '#   #', '#   #', '#### '], E: ['#####', '#    ', '#### ', '#    ', '#####'], F: ['#####', '#    ', '#### ', '#    ', '#    '],
    G: [' ####', '#    ', '#  ##', '#   #', ' ####'], H: ['#   #', '#   #', '#####', '#   #', '#   #'], I: ['###', ' # ', ' # ', ' # ', '###'],
    J: ['  ###', '   # ', '   # ', '#  # ', ' ##  '], K: ['#   #', '#  # ', '###  ', '#  # ', '#   #'], L: ['#    ', '#    ', '#    ', '#    ', '#####'],
    M: ['#   #', '## ##', '# # #', '#   #', '#   #'], N: ['#   #', '##  #', '# # #', '#  ##', '#   #'], O: [' ### ', '#   #', '#   #', '#   #', ' ### '],
    P: ['#### ', '#   #', '#### ', '#    ', '#    '], Q: [' ### ', '#   #', '# # #', '#  # ', ' ## #'], R: ['#### ', '#   #', '#### ', '#  # ', '#   #'],
    S: [' ####', '#    ', ' ### ', '    #', '#### '], T: ['#####', '  #  ', '  #  ', '  #  ', '  #  '], U: ['#   #', '#   #', '#   #', '#   #', ' ### '],
    V: ['#   #', '#   #', '#   #', ' # # ', '  #  '], W: ['#   #', '#   #', '# # #', '## ##', '#   #'], X: ['#   #', ' # # ', '  #  ', ' # # ', '#   #'],
    Y: ['#   #', ' # # ', '  #  ', '  #  ', '  #  '], Z: ['#####', '   # ', '  #  ', ' #   ', '#####'],
    0: [' ### ', '#  ##', '# # #', '##  #', ' ### '], 1: [' # ', '## ', ' # ', ' # ', '###'], 2: [' ### ', '#   #', '  ## ', ' #   ', '#####'],
    3: ['#### ', '    #', ' ### ', '    #', '#### '], 4: ['#   #', '#   #', '#####', '    #', '    #'], 5: ['#####', '#    ', '#### ', '    #', '#### '],
    6: [' ### ', '#    ', '#### ', '#   #', ' ### '], 7: ['#####', '    #', '   # ', '  #  ', '  #  '], 8: [' ### ', '#   #', ' ### ', '#   #', ' ### '],
    9: [' ### ', '#   #', ' ####', '    #', ' ### '],
    ' ': ['   ', '   ', '   ', '   ', '   '], '!': ['#', '#', '#', ' ', '#'], '?': [' ### ', '#   #', '  ## ', '     ', '  #  '], '.': [' ', ' ', ' ', ' ', '#'],
    ',': ['  ', '  ', '  ', ' #', '# '], ':': [' ', '#', ' ', '#', ' '], ';': ['  ', ' #', '  ', ' #', '# '], '-': ['   ', '   ', '###', '   ', '   '],
    '+': ['   ', ' # ', '###', ' # ', '   '], '=': ['   ', '###', '   ', '###', '   '], "'": ['#', '#', ' ', ' ', ' '], '"': ['# #', '# #', '   ', '   ', '   '],
    '/': ['    #', '   # ', '  #  ', ' #   ', '#    '], '\\': ['#    ', ' #   ', '  #  ', '   # ', '    #'], '|': ['#', '#', '#', '#', '#'],
    '(': [' #', '# ', '# ', '# ', ' #'], ')': ['# ', ' #', ' #', ' #', '# '], '[': ['##', '# ', '# ', '# ', '##'], ']': ['##', ' #', ' #', ' #', '##'],
    '{': [' ##', ' # ', '#  ', ' # ', ' ##'], '}': ['## ', ' # ', '  #', ' # ', '## '], '<': ['  #', ' # ', '#  ', ' # ', '  #'], '>': ['#  ', ' # ', '  #', ' # ', '#  '],
    '_': ['   ', '   ', '   ', '   ', '###'], '*': ['   ', '# #', ' # ', '# #', '   '], '#': [' # # ', '#####', ' # # ', '#####', ' # # '],
    '&': [' ##  ', '#  # ', ' ## #', '#  # ', ' ## #'], '$': [' ####', '# #  ', ' ### ', '  # #', '#### '], '%': ['#   #', '   # ', '  #  ', ' #   ', '#   #'],
    '@': [' ### ', '# ###', '# # #', '# ###', ' ### '], '^': [' # ', '# #', '   ', '   ', '   '], '~': ['    ', ' # #', '# # ', '    ', '    '], '`': ['# ', ' #', '  ', '  ', '  ']
  };
  const FILLS = { hash: '#', block: '█', star: '*', at: '@', letter: null };
  const BORDERS = { none: 'No border', box: 'Box (+---+)', slashes: 'Code comment (//)', hashes: 'Script comment (#)' };

  function glyph(ch) {
    const g = L.own(G, ch.toUpperCase());
    if (!g) L.fail(`"${ch}" cannot be drawn: banners use English letters, digits and keyboard symbols only.`);
    return g;
  }

  /** The 5 rows for one line of text (no wrapping). */
  function render(text, fill, spacing) {
    const rows = ['', '', '', '', ''];
    [...text].forEach((ch, i) => {
      const g = glyph(ch);
      const ink = fill === null ? (ch === ' ' ? ' ' : ch.toUpperCase()) : fill;
      for (let r = 0; r < 5; r++) rows[r] += (i ? ' '.repeat(spacing) : '') + g[r].replace(/#/g, ink);
    });
    return rows.map(r => r.replace(/\s+$/, ''));
  }

  function widthOf(text, spacing) { return [...text].reduce((w, ch, i) => w + glyph(ch)[0].length + (i ? spacing : 0), 0); }

  /** Splits a line into pieces that fit maxWidth, breaking at spaces, or inside a word that is too long. */
  function wrap(line, spacing, maxWidth) {
    const words = line.split(/ +/).filter(Boolean);
    const out = [];
    let cur = '';
    for (let w of words) {
      while (widthOf(w, spacing) > maxWidth) {
        let k = 1;
        while (k < w.length && widthOf(w.slice(0, k + 1), spacing) <= maxWidth) k++;
        if (cur) { out.push(cur); cur = ''; }
        out.push(w.slice(0, k)); w = w.slice(k);
      }
      if (!w) continue;
      const tryLine = cur ? cur + ' ' + w : w;
      if (widthOf(tryLine, spacing) <= maxWidth) cur = tryLine;
      else { if (cur) out.push(cur); cur = w; }
    }
    if (cur) out.push(cur);
    return out;
  }

  function frame(rows, border) {
    if (border === 'none') return rows;
    const w = Math.max(...rows.map(r => [...r].length));
    const pad = r => r + ' '.repeat(w - [...r].length);
    if (border === 'box') return ['+' + '-'.repeat(w + 2) + '+'].concat(rows.map(r => '| ' + pad(r) + ' |'), ['+' + '-'.repeat(w + 2) + '+']);
    const p = border === 'slashes' ? '//' : '#';
    return rows.map(r => (r ? `${p} ${r}` : p));
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', rows: 2, value: 'Hello Lahore', wide: true, help: 'A new line starts a new banner line.' },
      { id: 'fill', label: 'Draw with', type: 'select', value: 'hash', options: [{ value: 'hash', label: '# (works everywhere)' }, { value: 'block', label: '█ (solid blocks)' }, { value: 'star', label: '*' }, { value: 'at', label: '@' }, { value: 'letter', label: 'The letter itself' }] },
      { id: 'spacing', label: 'Space between letters', type: 'number', value: '1' },
      { id: 'width', label: 'Maximum width (characters)', type: 'number', value: '80', help: '80 suits terminals and code comments.' },
      { id: 'border', label: 'Border', type: 'select', value: 'none', options: Object.keys(BORDERS).map(k => ({ value: k, label: BORDERS[k] })) }
    ],
    compute(v) {
      const text = String(v.text === undefined || v.text === null ? '' : v.text).replace(/\t/g, ' ');
      if (!text.trim()) L.fail('Type some text to turn into a banner.');
      if ([...text].length > 300) L.fail('Keep the text to 300 characters or fewer.');
      const fillKey = v.fill === undefined || v.fill === '' ? 'hash' : v.fill;
      if (!L.hasOwn(FILLS, fillKey)) L.fail('Choose a valid drawing character.');
      const fill = FILLS[fillKey];
      const border = v.border === undefined || v.border === '' ? 'none' : v.border;
      L.choice(BORDERS, border, 'border');
      const spacing = L.num(v.spacing, 'Space between letters', { integer: true, min: 0, max: 5 });
      const maxWidth = L.num(v.width, 'Maximum width', { integer: true, min: 20, max: 400 });
      const inner = maxWidth - (border === 'box' ? 4 : border === 'none' ? 0 : border === 'slashes' ? 3 : 2);
      for (const ch of text.replace(/\r?\n/g, '')) glyph(ch);
      const lines = text.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      const pieces = [];
      lines.forEach(line => wrap(line, spacing, inner).forEach(p => pieces.push(p)));
      if (pieces.length > 40) L.fail('That makes more than 40 banner lines. Use less text or a wider width.');
      const rows = [];
      pieces.forEach((p, i) => { if (i) rows.push(''); render(p, fill, spacing).forEach(r => rows.push(r)); });
      const art = frame(rows, border);
      const width = Math.max(...art.map(r => [...r].length));
      return {
        items: [
          { label: 'Banner size', value: `${width} characters wide × ${art.length} lines` },
          { label: 'Banner lines', value: `${pieces.length} (${pieces.map(p => `"${p}"`).join(', ').slice(0, 120)})` },
          { label: 'Letters drawn', value: String(pieces.reduce((n, p) => n + [...p.replace(/ /g, '')].length, 0)) }
        ],
        text: art.join('\n'), filename: 'banner.txt',
        note: 'Paste it where a monospace (fixed-width) font is used, such as code, a terminal or a ``` block, or the letters will not line up.' + (fill === '█' ? ' Block characters can look different in some fonts; # is the safest.' : '')
      };
    }
  };
  return { meta, spec, render, wrap, widthOf, G };
});
