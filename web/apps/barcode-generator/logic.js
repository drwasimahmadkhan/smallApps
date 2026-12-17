(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'barcode-generator', name: 'Barcode Generator', tagline: 'Code 128 barcodes for products',
    features: ['Code 128 barcodes for stock codes, SKUs, invoice and parcel numbers: letters, digits and symbols', 'Switches to the compact digit-pair set automatically, so long numbers make the shortest barcode',
      'Works out the check symbol for you and lists every symbol with its value', 'Printable SVG at the exact size you choose (bar width and height in millimetres), with the text under the bars',
      'Honest about limits: shop-till retail barcodes (EAN-13/UPC) need a number issued by GS1 Pakistan']
  };

  // Bar and space widths of Code 128 symbols 0 to 106 (106 is the stop pattern with its final bar).
  const PATTERNS = ['212222', '222122', '222221', '121223', '121322', '131222', '122213', '122312', '132212', '221213', '221312', '231212', '112232', '122132', '122231', '113222',
    '123122', '123221', '223211', '221132', '221231', '213212', '223112', '312131', '311222', '321122', '321221', '312212', '322112', '322211', '212123', '212321', '232121',
    '111323', '131123', '131321', '112313', '132113', '132311', '211313', '231113', '231311', '112133', '112331', '132131', '113123', '113321', '133121', '313121', '211331',
    '231131', '213113', '213311', '213131', '311123', '311321', '331121', '312113', '312311', '332111', '314111', '221411', '431111', '111224', '111422', '121124', '121421',
    '141122', '141221', '112214', '112412', '122114', '122411', '142112', '142211', '241211', '221114', '413111', '241112', '134111', '111242', '121142', '121241', '114212',
    '124112', '124211', '411212', '421112', '421211', '212141', '214121', '412121', '111143', '111341', '131141', '114113', '114311', '411113', '411311', '113141', '114131',
    '311141', '411131', '211412', '211214', '211232', '2331112'];
  const START_B = 104, START_C = 105, CODE_C = 99, CODE_B = 100, STOP = 106;

  /**
   * Shortest list of symbol values for text, using set B (printable ASCII) and set C (digit pairs).
   * Returns [{ value, set, text }] starting with the start symbol, without check and stop.
   */
  function encode(text) {
    const s = String(text);
    const n = s.length;
    const isDigit = i => i < n && s.charCodeAt(i) >= 48 && s.charCodeAt(i) <= 57;
    // best[i][k]: fewest symbols to encode s[i..] when currently in set k (0 = B, 1 = C).
    const best = Array.from({ length: n + 1 }, () => [Infinity, Infinity]);
    const step = Array.from({ length: n + 1 }, () => [null, null]);
    best[n] = [0, 0];
    for (let i = n - 1; i >= 0; i--) {
      for (let k = 0; k < 2; k++) {
        const opts = [];
        if (k === 0) opts.push([1 + best[i + 1][0], 'B']);
        if (k === 1 && isDigit(i) && isDigit(i + 1)) opts.push([1 + best[i + 2][1], 'C']);
        // Switch set first (one symbol), then encode in the other set.
        if (k === 0 && isDigit(i) && isDigit(i + 1)) opts.push([2 + best[i + 2][1], 'toC']);
        if (k === 1) opts.push([2 + best[i + 1][0], 'toB']);
        for (const [c, how] of opts) if (c < best[i][k]) { best[i][k] = c; step[i][k] = how; }
      }
    }
    const startC = n >= 2 && isDigit(0) && isDigit(1) && best[0][1] < best[0][0];
    const out = [{ value: startC ? START_C : START_B, set: startC ? 'C' : 'B', text: startC ? 'Start C' : 'Start B' }];
    let k = startC ? 1 : 0;
    for (let i = 0; i < n;) {
      const how = step[i][k];
      if (how === 'toC') { out.push({ value: CODE_C, set: 'B', text: 'Code C' }); k = 1; continue; }
      if (how === 'toB') { out.push({ value: CODE_B, set: 'C', text: 'Code B' }); k = 0; continue; }
      if (how === 'C') { out.push({ value: +s.slice(i, i + 2), set: 'C', text: s.slice(i, i + 2) }); i += 2; continue; }
      out.push({ value: s.charCodeAt(i) - 32, set: 'B', text: s[i] }); i += 1;
    }
    return out;
  }

  /** Check symbol: start value plus each symbol value times its position, modulo 103. */
  function checksum(values) {
    let sum = values[0];
    for (let i = 1; i < values.length; i++) sum += values[i] * i;
    return sum % 103;
  }

  /** Bar widths (alternating bar, space, starting with a bar) for the whole symbol, no quiet zones. */
  function widths(symbols) {
    const vals = symbols.map(x => x.value);
    const all = vals.concat([checksum(vals), STOP]);
    return all.map(v => PATTERNS[v]).join('').split('').map(Number);
  }

  function xmlEscape(s) { return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

  /** SVG in module units, sized in millimetres; 10-module quiet zone each side, text under the bars. */
  function toSVG(text, w, xmm, hmm, showText, pxPerModule) {
    const total = w.reduce((a, b) => a + b, 0) + 20;
    const textH = showText ? 8 : 0;
    const barH = hmm / xmm;
    const H = barH + textH + 2;
    let x = 10, d = '';
    w.forEach((width, i) => { if (i % 2 === 0) d += `M${x} 1h${width}v${L.round(barH, 3)}h-${width}z`; x += width; });
    const size = pxPerModule ? `width="${total * pxPerModule}" height="${L.round(H * pxPerModule, 2)}"` : `width="${L.round(total * xmm, 2)}mm" height="${L.round(H * xmm, 2)}mm"`;
    const label = showText ? `<text x="${total / 2}" y="${L.round(barH + 1 + 6.5, 3)}" font-family="monospace" font-size="6.5" text-anchor="middle">${xmlEscape(text)}</text>` : '';
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${total} ${L.round(H, 3)}" ${size} shape-rendering="crispEdges"><rect width="${total}" height="${L.round(H, 3)}" fill="#fff"/><path fill="#000" d="${d}"/>${label}</svg>`;
  }

  function showPreview(svg) {
    if (typeof document === 'undefined' || !document.head) return;
    let s = document.getElementById('barcode-preview-style');
    if (!s) { s = document.createElement('style'); s.id = 'barcode-preview-style'; document.head.appendChild(s); }
    s.textContent = svg ? `.sa-results::before{content:url("data:image/svg+xml,${encodeURIComponent(svg)}");display:block;margin:0 0 14px;}` : '';
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text or number to encode', type: 'text', value: 'SKU-2027-00451', wide: true },
      { id: 'xmm', label: 'Narrowest bar width (mm)', type: 'number', value: '0.33', help: '0.25 to 0.5 mm suits most label printers and phone scanners.' },
      { id: 'hmm', label: 'Bar height (mm)', type: 'number', value: '15' },
      { id: 'showText', label: 'Print the text under the bars', type: 'checkbox', value: true },
      { id: 'output', label: 'Text box shows', type: 'select', value: 'svg', options: [{ value: 'svg', label: 'SVG file (download to print)' }, { value: 'widths', label: 'Bar and space widths' }] }
    ],
    compute(v) {
      showPreview('');
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (!text.trim()) L.fail('Type the text or number to put in the barcode.');
      if (text !== text.trim()) L.fail('Remove the spaces at the start or end: scanners would read them too.');
      const bad = [...text].find(c => c.charCodeAt(0) < 32 || c.charCodeAt(0) > 126);
      if (bad) L.fail(`Code 128 can only hold English letters, digits, spaces and the symbols on a keyboard; "${bad}" cannot be encoded.`);
      if (text.length > 48) L.fail('Keep it to 48 characters or fewer: longer Code 128 barcodes get too wide to scan reliably.');
      const xmm = L.num(v.xmm, 'Narrowest bar width', { min: 0.1, max: 2 });
      const hmm = L.num(v.hmm, 'Bar height', { min: 3, max: 300 });
      const out = v.output === undefined || v.output === '' ? 'svg' : v.output;
      L.choice({ svg: 1, widths: 1 }, out, 'output');
      const symbols = encode(text);
      const values = symbols.map(s => s.value);
      const check = checksum(values);
      const w = widths(symbols);
      const modules = w.reduce((a, b) => a + b, 0) + 20;
      const widthMm = modules * xmm;
      const svg = toSVG(text, w, xmm, hmm, v.showText !== false, null);
      showPreview(toSVG(text, w, xmm, Math.min(hmm, 25), v.showText !== false, 2));
      const dataSets = new Set(symbols.slice(1).filter(s => s.text !== 'Code C' && s.text !== 'Code B').map(s => s.set));
      const rows = symbols.map((s, i) => [i === 0 ? 'Start' : i, s.set, s.text, s.value, PATTERNS[s.value]])
        .concat([['Check', '', `(${values[0]} + Σ position × value) mod 103`, check, PATTERNS[check]], ['Stop', '', '', STOP, PATTERNS[STOP]]]);
      const note = 'Test-scan the printed label before printing many. Code 128 suits stock codes, shelf labels, invoices and parcels. Products sold through supermarket tills need an EAN-13 barcode with a number registered with GS1 Pakistan; this tool does not make those.' +
        (widthMm > 120 ? ' This barcode is wider than 12 cm: use a thinner bar width or shorter text if your labels are small.' : '') + (xmm < 0.25 ? ' Bars thinner than 0.25 mm need a good printer (300 dpi or better).' : '');
      return {
        items: [
          { label: 'Barcode', value: `Code 128, ${symbols.length + 2} symbols including start, check and stop (${modules} narrow-bar widths including the quiet zones)` },
          { label: 'Printed size', value: `${L.fmt(widthMm, 1)} mm wide × ${L.fmt(hmm + (v.showText !== false ? 8 * xmm : 0) + 2 * xmm, 1)} mm tall, white margins included` },
          { label: 'Check symbol', value: String(check) },
          { label: 'Character sets used', value: dataSets.size === 2 ? 'B (letters and symbols) and C (digit pairs, half the width)' : dataSets.has('C') ? 'C (digit pairs, the most compact)' : 'B (letters, digits and symbols)' }
        ],
        table: { caption: 'Symbols in order', columns: ['Position', 'Set', 'Encodes', 'Value', 'Bar/space widths'], rows },
        text: out === 'svg' ? svg : w.join(''),
        filename: out === 'svg' ? 'barcode-code128.svg' : undefined,
        mime: out === 'svg' ? 'image/svg+xml' : undefined,
        note
      };
    }
  };
  return { meta, spec, encode, checksum, widths, toSVG, PATTERNS };
});
