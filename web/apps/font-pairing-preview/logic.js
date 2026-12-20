(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'font-pairing-preview', name: 'Font Pairing Preview', tagline: 'Preview heading and body font pairs',
    features: ['Shows your own heading and paragraph in the chosen fonts, right on the page', 'Classic pairs to start from, or any heading and body font from a list of fonts found on most computers and phones',
      'A type scale (major third, perfect fourth, golden ratio …) with the h1 to h4 sizes in px and rem', 'A pairing tip: whether the two fonts contrast well or clash',
      'Copy-ready CSS with sensible fallback fonts, works offline (no font downloads)']
  };

  // name: [CSS font stack, kind]
  const FONTS = {
    georgia: ['Georgia', "Georgia, 'Times New Roman', serif", 'serif'],
    times: ['Times New Roman', "'Times New Roman', Times, serif", 'serif'],
    palatino: ['Palatino', "'Palatino Linotype', Palatino, 'Book Antiqua', serif", 'serif'],
    garamond: ['Garamond', "Garamond, 'Garamond Premier Pro', Georgia, serif", 'serif'],
    cambria: ['Cambria', 'Cambria, Georgia, serif', 'serif'],
    arial: ['Arial', 'Arial, Helvetica, sans-serif', 'sans'],
    helvetica: ['Helvetica Neue', "'Helvetica Neue', Helvetica, Arial, sans-serif", 'sans'],
    verdana: ['Verdana', 'Verdana, Geneva, sans-serif', 'sans'],
    tahoma: ['Tahoma', 'Tahoma, Geneva, Verdana, sans-serif', 'sans'],
    trebuchet: ['Trebuchet MS', "'Trebuchet MS', 'Lucida Grande', sans-serif", 'sans'],
    segoe: ['Segoe UI', "'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif", 'sans'],
    system: ['System UI (the device\'s own font)', "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif", 'sans'],
    gill: ['Gill Sans', "'Gill Sans', 'Gill Sans MT', Calibri, sans-serif", 'sans'],
    calibri: ['Calibri', 'Calibri, Carlito, Arial, sans-serif', 'sans'],
    impact: ['Impact', "Impact, 'Arial Black', sans-serif", 'display'],
    courier: ['Courier New', "'Courier New', Courier, monospace", 'mono'],
    consolas: ['Consolas', "Consolas, 'Courier New', monospace", 'mono'],
    nastaliq: ['Noto Nastaliq Urdu (if installed)', "'Noto Nastaliq Urdu', 'Jameel Noori Nastaleeq', 'Urdu Typesetting', serif", 'urdu'],
    naskh: ['Noto Naskh Arabic (if installed)', "'Noto Naskh Arabic', 'Segoe UI', Tahoma, serif", 'urdu']
  };
  const PAIRS = {
    custom: ['My own choice (pick both fonts below)', null, null],
    'georgia-verdana': ['Georgia headings, Verdana text (classic screen pair)', 'georgia', 'verdana'],
    'helvetica-georgia': ['Helvetica headings, Georgia text', 'helvetica', 'georgia'],
    'trebuchet-georgia': ['Trebuchet MS headings, Georgia text', 'trebuchet', 'georgia'],
    'gill-garamond': ['Gill Sans headings, Garamond text (bookish)', 'gill', 'garamond'],
    'palatino-arial': ['Palatino headings, Arial text', 'palatino', 'arial'],
    'impact-arial': ['Impact headings, Arial text (posters, bold)', 'impact', 'arial'],
    'segoe-segoe': ['Segoe UI for both (one family, clean apps)', 'segoe', 'segoe'],
    'courier-georgia': ['Courier New headings, Georgia text (typewriter feel)', 'courier', 'georgia']
  };
  const SCALES = { '1.125': 'Major second (1.125, subtle)', '1.2': 'Minor third (1.2)', '1.25': 'Major third (1.25)', '1.333': 'Perfect fourth (1.333)', '1.5': 'Perfect fifth (1.5)', '1.618': 'Golden ratio (1.618, dramatic)' };

  function tip(h, b) {
    const H = FONTS[h], B = FONTS[b];
    if (h === b) return 'One family for both: give headings a bolder weight and a bigger size so the levels still stand apart.';
    if (B[2] === 'display') return `${B[0]} is a display face: fine for short headings but tiring in paragraphs. Use a plainer body font.`;
    if (B[2] === 'mono') return 'Monospace body text is slow to read in long paragraphs; keep it for code or short notes.';
    if (H[2] === 'urdu' || B[2] === 'urdu') return 'For Urdu text, check the font is installed on your readers\' devices, and give Nastaliq a taller line height (about 2) because its letters stack.';
    if (H[2] === B[2]) return `Both are ${H[2] === 'serif' ? 'serif' : 'sans-serif'} fonts that look alike, which can read as a mistake. Pair a serif with a sans-serif, or use one family.`;
    return `Good contrast: a ${H[2] === 'serif' ? 'serif' : H[2] === 'sans' ? 'sans-serif' : H[2] === 'mono' ? 'monospace' : 'display'} heading over ${B[2] === 'serif' ? 'serif' : 'sans-serif'} text keeps the two roles clear.`;
  }

  /** Heading sizes h4 to h1: base × ratio^1 … ratio^4. */
  function scale(base, ratio) { return [4, 3, 2, 1].map(k => base * Math.pow(ratio, 5 - k)); }

  function showPreview(css) {
    if (typeof document === 'undefined' || !document.head) return;
    let s = document.getElementById('font-preview-style');
    if (!s) { s = document.createElement('style'); s.id = 'font-preview-style'; document.head.appendChild(s); }
    s.textContent = css;
  }

  const spec = {
    inputs: [
      { id: 'pair', label: 'Font pair', type: 'select', value: 'georgia-verdana', options: Object.keys(PAIRS).map(k => ({ value: k, label: PAIRS[k][0] })) },
      { id: 'heading', label: 'Heading font (for "My own choice")', type: 'select', value: 'palatino', options: Object.keys(FONTS).map(k => ({ value: k, label: FONTS[k][0] })) },
      { id: 'body', label: 'Body font (for "My own choice")', type: 'select', value: 'segoe', options: Object.keys(FONTS).map(k => ({ value: k, label: FONTS[k][0] })) },
      { id: 'title', label: 'Heading text', type: 'text', value: 'Fresh mangoes from Multan', wide: true },
      { id: 'text', label: 'Paragraph text', type: 'textarea', rows: 3, wide: true, value: 'Hand-picked Chaunsa and Sindhri mangoes, packed the same day and delivered to your door in Lahore, Karachi and Islamabad. Order by Thursday for weekend delivery.' },
      { id: 'size', label: 'Body text size (px)', type: 'number', value: '16' },
      { id: 'ratio', label: 'Heading scale', type: 'select', value: '1.25', options: Object.keys(SCALES).map(k => ({ value: k, label: SCALES[k] })) }
    ],
    compute(v) {
      showPreview('');
      const pairKey = v.pair === undefined || v.pair === '' ? 'georgia-verdana' : v.pair;
      const pair = L.choice(PAIRS, pairKey, 'font pair');
      const h = pair[1] || v.heading, b = pair[2] || v.body;
      const H = L.choice(FONTS, h, 'heading font'), B = L.choice(FONTS, b, 'body font');
      const title = String(v.title === undefined || v.title === null ? '' : v.title).trim();
      const text = String(v.text === undefined || v.text === null ? '' : v.text).trim();
      if (!title) L.fail('Type a heading to preview.');
      if (!text) L.fail('Type a paragraph to preview.');
      if (title.length > 120) L.fail('Keep the heading to 120 characters or fewer.');
      if (text.length > 1500) L.fail('Keep the paragraph to 1,500 characters or fewer.');
      const size = L.num(v.size, 'Body text size', { min: 10, max: 32 });
      const ratioKey = v.ratio === undefined || v.ratio === '' ? '1.25' : String(v.ratio);
      L.choice(SCALES, ratioKey, 'heading scale');
      const ratio = Number(ratioKey);
      const sizes = scale(size, ratio);
      const px = x => L.fmtSmart(L.round(x, 2), 2);
      const rem = x => L.fmtSmart(L.round(x / 16, 3), 3);
      const lineHeight = B[2] === 'urdu' ? 2 : 1.5;
      const css = `h1, h2, h3, h4 {\n  font-family: ${H[1]};\n  line-height: 1.2;\n}\nh1 { font-size: ${rem(sizes[3])}rem; }  /* ${px(sizes[3])}px */\nh2 { font-size: ${rem(sizes[2])}rem; }  /* ${px(sizes[2])}px */\nh3 { font-size: ${rem(sizes[1])}rem; }  /* ${px(sizes[1])}px */\nh4 { font-size: ${rem(sizes[0])}rem; }  /* ${px(sizes[0])}px */\nbody {\n  font-family: ${B[1]};\n  font-size: ${rem(size)}rem;  /* ${px(size)}px */\n  line-height: ${lineHeight};\n}`;
      // Style the first three result lines in the chosen fonts (stacks come from the fixed list above).
      const sel = n => `.sa-results .sa-items .sa-item:nth-child(${n}) dd`;
      showPreview(`${sel(1)}{font-family:${H[1]};font-size:${px(Math.min(sizes[3], 48))}px;line-height:1.2;font-weight:700;}` +
        `${sel(2)}{font-family:${H[1]};font-size:${px(Math.min(sizes[1], 36))}px;line-height:1.25;font-weight:700;}` +
        `${sel(3)}{font-family:${B[1]};font-size:${px(size)}px;line-height:${lineHeight};font-weight:400;max-width:66ch;}`);
      return {
        items: [
          { label: `Heading 1 in ${H[0]} (${px(sizes[3])}px)`, value: title, highlight: true },
          { label: `Heading 3 in ${H[0]} (${px(sizes[1])}px)`, value: title },
          { label: `Body text in ${B[0]} (${px(size)}px)`, value: text },
          { label: 'Pairing tip', value: tip(h, b) }
        ],
        table: { caption: `Type scale: ${SCALES[ratioKey]} from ${px(size)}px`, columns: ['Level', 'Size (px)', 'Size (rem)', 'Font'],
          rows: [['h1', px(sizes[3]), rem(sizes[3]), H[0]], ['h2', px(sizes[2]), rem(sizes[2]), H[0]], ['h3', px(sizes[1]), rem(sizes[1]), H[0]], ['h4', px(sizes[0]), rem(sizes[0]), H[0]], ['body', px(size), rem(size), B[0]]] },
        text: css,
        note: 'The preview uses fonts already on this device: if one is not installed, the browser uses the next font in its list (shown in the CSS), so check on the devices your readers use. Large headings are capped in the preview to fit; the CSS has the full sizes. Keep body lines to about 60–75 characters.'
      };
    }
  };
  return { meta, spec, scale, tip, FONTS, PAIRS };
});
