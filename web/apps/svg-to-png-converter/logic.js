(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'svg-to-png-converter', name: 'SVG to PNG Converter', tagline: 'Rasterize SVG at any size',
    features: ['Paste SVG code or choose an .svg file', 'Reads the SVG\'s own size from width, height (px, pt, mm, cm, in) and viewBox',
      'Any output size up to 8,192 pixels a side: give a width, a height or both; the shape is kept unless you give both',
      'Transparent, white or coloured background', 'Refuses SVGs with scripts, event handlers or links to outside files, and adds the SVG namespace pasted code often lacks',
      'Drawn into a PNG by your own browser: the SVG never leaves the page']
  };

  const MAX_TEXT = 5000000, MAX_SIDE = 8192;
  const UNITS = { '': 1, px: 1, pt: 96 / 72, pc: 16, mm: 96 / 25.4, cm: 96 / 2.54, in: 96, q: 96 / 101.6 };
  const BACKGROUNDS = { transparent: 'Transparent', white: 'White', custom: 'The colour below' };
  const ATTR = /([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g;

  function attrs(text) {
    const out = [];
    for (const m of text.matchAll(ATTR)) out.push({ name: m[1], value: m[2] !== undefined ? m[2] : m[3] !== undefined ? m[3] : m[4] !== undefined ? m[4] : '' });
    return out;
  }
  const short = s => (s.length > 60 ? s.slice(0, 57) + '…' : s);

  /** A length like "24", "24px", "2in" or "210mm" in CSS pixels; null for a percentage or nothing. */
  function length(value, name) {
    if (value === undefined) return null;
    const s = value.trim();
    if (s === '' || /%$/.test(s) || s === 'auto') return null;
    const m = /^([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*([a-z]*)$/i.exec(s);
    if (!m || !L.hasOwn(UNITS, m[2].toLowerCase())) L.fail(`The SVG's ${name} "${short(s)}" is not a length this app reads. Use a number with px, pt, mm, cm or in.`);
    const px = Number(m[1]) * UNITS[m[2].toLowerCase()];
    if (!(px > 0) || !Number.isFinite(px)) L.fail(`The SVG's ${name} must be greater than 0.`);
    return px;
  }

  /** Refuses anything that could run code or load a file from outside, naming what was found. */
  function checkSafe(body) {
    if (/<!ENTITY/i.test(body) || /<!DOCTYPE[^>]*\[/i.test(body)) L.fail('This SVG defines its own entities (<!ENTITY>), which can hide content or freeze the browser. Remove the DOCTYPE section.');
    if (/@import/i.test(body)) L.fail('This SVG imports an outside style sheet (@import). Remove it: outside files are not loaded.');
    const url = /url\(\s*(['"]?)\s*([^'")\s]*)/gi;
    for (const m of body.matchAll(url)) if (!/^(#|data:)/i.test(m[2])) L.fail(`This SVG links to an outside file (${short(m[2]) || 'url()'}). Outside files are not loaded when it is drawn; embed it or remove it.`);
    const tag = /<([A-Za-z][\w:.-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>/g;
    let count = 0;
    for (const m of body.matchAll(tag)) {
      count++;
      const el = m[1].toLowerCase().replace(/^svg:/, '');
      if (el === 'script') L.fail('This SVG contains a script. Scripts are refused: they could run code in a page that shows the SVG.');
      if (el === 'foreignobject' || el === 'iframe' || el === 'embed' || el === 'object') L.fail(`This SVG contains <${m[1]}> (web page content inside the drawing), which browsers will not turn into a PNG safely. Remove it.`);
      for (const a of attrs(m[2])) {
        const n = a.name.toLowerCase();
        if (/^on/.test(n)) L.fail(`This SVG has an event handler (${a.name}), which is a script. It is refused for safety.`);
        if (/javascript\s*:/i.test(a.value)) L.fail('This SVG contains a javascript: link, which is a script. It is refused for safety.');
        if ((n === 'href' || /:href$/.test(n)) && el !== 'a') {
          const v = a.value.trim();
          if (!/^#/.test(v) && !/^data:image\//i.test(v)) L.fail(`This SVG links to an outside file (${short(v) || 'an empty link'}). Outside files are not loaded when it is drawn; embed the image as a data: URL or remove it.`);
        }
      }
    }
    return count;
  }

  /**
   * Checks and measures SVG code. Returns { width, height } (its own size in CSS pixels, from width/height
   * or the viewBox), the viewBox, how many elements it has, the root tag, and notes.
   */
  function measure(text) {
    let s = String(text === undefined || text === null ? '' : text);
    if (!s.trim()) L.fail('Paste SVG code or choose an .svg file.');
    if (s.length > MAX_TEXT) L.fail(`This SVG is ${L.fmt(s.length / 1e6, 1)} million characters long. The limit is ${MAX_TEXT / 1e6} million.`);
    s = s.replace(/^\uFEFF/, '');
    const body = s.replace(/<!--[\s\S]*?-->/g, '');
    const lead = /^\s*(?:<\?xml[\s\S]*?\?>\s*)?(?:<!DOCTYPE[^>[]*(?:\[[\s\S]*?\])?\s*>\s*)?/i.exec(body)[0];
    const rest = body.slice(lead.length);
    if (!/^<svg[\s>/]/i.test(rest)) L.fail(/<svg[\s>]/i.test(body) ? 'The SVG code should start with <svg. Copy only the <svg> … </svg> part.' : 'This is not SVG code: it should start with <svg.');
    const count = checkSafe(body);
    const m = /^<svg((?:[^>"']|"[^"]*"|'[^']*')*?)(\/?)>/i.exec(rest);
    if (!m) L.fail('The <svg> tag is not closed with >. The code looks cut off.');
    if (!m[2] && !/<\/svg\s*>\s*$/i.test(rest.trim())) L.fail('The SVG code looks cut off: it does not end with </svg>.');
    const a = {};
    for (const x of attrs(m[1])) a[x.name.toLowerCase()] = x.value;
    let vb = null;
    if (a.viewbox !== undefined) {
      const p = a.viewbox.trim().split(/[\s,]+/).map(Number);
      if (p.length !== 4 || p.some(n => !Number.isFinite(n))) L.fail(`The SVG's viewBox "${short(a.viewbox)}" should be four numbers, like 0 0 24 24.`);
      if (p[2] <= 0 || p[3] <= 0) L.fail('The SVG\'s viewBox must have a width and height greater than 0.');
      vb = { x: p[0], y: p[1], width: p[2], height: p[3] };
    }
    let w = length(a.width, 'width'), h = length(a.height, 'height'), from;
    if (w && h) from = 'its width and height';
    else if (vb && (w || h)) { if (w) h = w * vb.height / vb.width; else w = h * vb.width / vb.height; from = (a.width !== undefined && w ? 'its width' : 'its height') + ' and the viewBox shape'; }
    else if (vb) { w = vb.width; h = vb.height; from = 'its viewBox'; }
    else L.fail('This SVG has no size: give the <svg> tag a viewBox (like viewBox="0 0 24 24") or a width and height.');
    const notes = [];
    if (!/\sxmlns\s*=\s*["']http:\/\/www\.w3\.org\/2000\/svg["']/.test(' ' + m[1])) notes.push('The SVG namespace (xmlns) was missing, as in code copied from a web page; it is added for drawing.');
    return { width: w, height: h, from, viewBox: vb, elements: count, attrs: a, rootAttrs: m[1], selfClosing: !!m[2], notes, rest };
  }

  /** The output size: as given, or following the SVG's shape when one side is blank. */
  function outputSize(svg, wIn, hIn) {
    const blank = x => x === undefined || x === null || String(x).trim() === '';
    const side = (x, label) => L.num(x, label, { integer: true, min: 1, max: MAX_SIDE });
    let w, h;
    if (blank(wIn) && blank(hIn)) { w = Math.max(1, Math.round(svg.width)); h = Math.max(1, Math.round(svg.height)); }
    else if (blank(hIn)) { w = side(wIn, 'the width'); h = Math.max(1, Math.round(w * svg.height / svg.width)); }
    else if (blank(wIn)) { h = side(hIn, 'the height'); w = Math.max(1, Math.round(h * svg.width / svg.height)); }
    else { w = side(wIn, 'the width'); h = side(hIn, 'the height'); }
    if (w > MAX_SIDE || h > MAX_SIDE) L.fail(`The PNG would be ${L.fmt(w, 0)} × ${L.fmt(h, 0)} pixels. Keep each side to ${L.fmt(MAX_SIDE, 0)} pixels or fewer.`);
    if (w * h > L.MAX_IMAGE_PIXELS) L.fail(`The PNG would be ${L.fmt(w * h / 1e6, 1)} megapixels. The limit is ${L.MAX_IMAGE_PIXELS / 1e6} megapixels.`);
    return { width: w, height: h };
  }

  /** The SVG rewritten for drawing at w × h: new width and height on <svg>, a viewBox so it scales, and the namespace. */
  function forDrawing(svg, w, h) {
    const kept = attrs(svg.rootAttrs).filter(x => !/^(width|height)$/i.test(x.name));
    let head = '<svg';
    if (!kept.some(x => x.name === 'xmlns')) head += ' xmlns="http://www.w3.org/2000/svg"';
    if (/\bxlink:/.test(svg.rest) && !kept.some(x => x.name === 'xmlns:xlink')) head += ' xmlns:xlink="http://www.w3.org/1999/xlink"';
    for (const x of kept) head += ` ${x.name}="${x.value.replace(/&(?!(?:[a-z]+|#\d+|#x[0-9a-f]+);)/gi, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')}"`;
    if (!svg.viewBox) head += ` viewBox="0 0 ${L.round(svg.width, 4)} ${L.round(svg.height, 4)}"`;
    head += ` width="${w}" height="${h}"`;
    const tagEnd = /^<svg((?:[^>"']|"[^"]*"|'[^']*')*?)(\/?)>/i.exec(svg.rest)[0];
    return head + (svg.selfClosing ? '/>' : '>') + svg.rest.slice(tagEnd.length);
  }

  const SAMPLE = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">\n  <circle cx="12" cy="12" r="11" fill="#3554d1"/>\n  <path d="M6.5 12.5l3.5 3.5 7.5-8" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>\n</svg>';

  const spec = {
    inputs: [
      { id: 'svg', label: 'SVG code', type: 'textarea', rows: 8, wide: true, value: SAMPLE, help: 'Paste the code of an .svg file, from <svg to </svg>.' },
      { id: 'file', label: 'Or choose an .svg file', type: 'file', accept: '.svg,image/svg+xml', noSave: true, help: 'A chosen file is used instead of the code box. Press Reset to go back to the box.' },
      { id: 'width', label: 'PNG width (pixels)', type: 'number', value: '512', help: 'Leave the width or the height blank to keep the shape; both blank uses the SVG\'s own size.' },
      { id: 'height', label: 'PNG height (pixels)', type: 'number', value: '' },
      { id: 'background', label: 'Background', type: 'select', value: 'transparent', options: Object.keys(BACKGROUNDS).map(k => ({ value: k, label: BACKGROUNDS[k] })) },
      { id: 'bgColor', label: 'Background colour', type: 'color', value: '#ffffff', help: 'Used when the background is "The colour below".' }
    ],
    compute(v) {
      const fromFile = typeof v.file === 'string' && v.file.trim() !== '';
      const svg = measure(fromFile ? v.file : v.svg);
      const out = outputSize(svg, v.width, v.height);
      const bgKind = v.background === undefined || v.background === '' ? 'transparent' : v.background;
      L.choice(BACKGROUNDS, bgKind, 'background');
      const bg = bgKind === 'white' ? '#ffffff' : bgKind === 'custom' ? L.toHex(L.parseHexColor(v.bgColor, 'the background colour')) : '';
      const notes = svg.notes.slice();
      const ratio = (out.width / out.height) / (svg.width / svg.height);
      if (Math.abs(ratio - 1) > 0.01) notes.push(/^\s*none\b/i.test(svg.attrs.preserveaspectratio || '') ? 'The width and height you gave change the shape, and this SVG says to stretch (preserveAspectRatio="none"), so it is stretched.' : 'The width and height you gave change the shape, so the drawing keeps its own shape and is centred with empty bands at the sides or top and bottom. Leave one side blank to avoid them.');
      const own = `${L.fmtSmart(svg.width, 2)} × ${L.fmtSmart(svg.height, 2)} px (from ${svg.from})`;
      return {
        rasterSvg: { svg: forDrawing(svg, out.width, out.height), width: out.width, height: out.height, background: bg, filename: 'image', alt: 'The SVG drawn as a PNG' },
        items: [
          { label: 'PNG size', value: `${L.fmt(out.width, 0)} × ${L.fmt(out.height, 0)} pixels` },
          { label: 'SVG\'s own size', value: own },
          { label: 'viewBox', value: svg.viewBox ? [svg.viewBox.x, svg.viewBox.y, svg.viewBox.width, svg.viewBox.height].join(' ') : 'none (one is added so it scales)' },
          { label: 'Read from', value: fromFile ? 'the chosen file' : 'the code box' },
          { label: 'Elements', value: L.fmt(svg.elements, 0) },
          { label: 'Background', value: bg && bgKind === 'custom' ? bg : BACKGROUNDS[bgKind] }
        ],
        note: (notes.length ? notes.join(' ') + ' ' : '') + 'The PNG is drawn by your own browser, so it looks as this SVG looks here. Text uses fonts on this device, and outside fonts and images are never loaded.'
      };
    }
  };
  return { meta, spec, measure, outputSize, forDrawing, length };
});
