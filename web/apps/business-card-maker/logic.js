(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'business-card-maker', name: 'Business Card Maker', tagline: 'Print-ready business cards',
    features: ['Name, job title, company, phone, email, website and address on a clean card', 'Standard sizes: 3.5 × 2 in (Pakistan and US), 85 × 55 mm (Europe), 91 × 55 mm (Japan)',
      'Download one card with a 3 mm bleed for a print shop, or an A4 sheet of cards with crop marks to print at home', 'Long lines shrink to fit and anything below 6 pt is refused, so nothing prints too small',
      'An SVG file that keeps exact millimetre sizes; print it at 100% (Actual size)'] };

  const SIZES = { us: { w: 88.9, h: 50.8, label: '3.5 × 2 in (88.9 × 50.8 mm), Pakistan and US' }, eu: { w: 85, h: 55, label: '85 × 55 mm, Europe' }, jp: { w: 91, h: 55, label: '91 × 55 mm, Japan' } };
  const LAYOUTS = { left: 'Colour bar on the left, text left-aligned', center: 'Centred text with a colour line' };
  const OUTPUTS = { card: 'One card with 3 mm bleed (for a print shop)', sheet: 'A4 sheet of cards with crop marks (print at home)' };
  const A4 = { w: 210, h: 297 }, SHEET_MARGIN = 10, BLEED = 3, SAFE = 4, MIN_MM = 2.12; // 6 pt
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const r2 = n => String(L.round(n, 2));
  const pt = mm => mm / 25.4 * 72;

  /** Rough printed width of text in mm: average glyph width of a sans-serif face (bold a little wider). */
  const textWidth = (s, size, bold) => [...s].length * size * (bold ? 0.6 : 0.54);

  /** Font size that fits the width, never above `base`; refuses text that would need less than 6 pt. */
  function fit(s, base, avail, bold, what) {
    if (!s) return base;
    const size = Math.min(base, avail / ([...s].length * (bold ? 0.6 : 0.54)));
    if (size < MIN_MM) L.fail(`${L.sentence(what)} is too long to fit on the card at a readable size (6 pt or more). Shorten it.`);
    return size;
  }

  /** The card's text lines laid out on a w × h card; returns { lines, smallest }. */
  function layout(o, w, h) {
    const left = o.layout === 'left';
    const x = left ? 10 : w / 2;
    const avail = left ? w - x - SAFE : w - 2 * SAFE;
    const lines = [];
    const add = (text, base, y, bold, color, what) => { if (text) { const size = fit(text, base, avail, bold, what); lines.push({ text, size, y, bold, color }); } };
    add(o.company, 3.2, 9.5, true, o.accent, 'the company name');
    add(o.name, 4.6, h * 0.42, true, '#111111', 'the name');
    add(o.title, 2.8, h * 0.42 + 4.6, false, '#444444', 'the job title');
    const contact = [[o.phone, 'the phone'], [o.email, 'the email'], [o.website, 'the website'], [o.address, 'the address']].filter(c => c[0]);
    contact.forEach((c, i) => add(c[0], 2.5, h - SAFE - 1 - (contact.length - 1 - i) * 3.4, false, '#222222', c[1]));
    return { lines, x, anchor: left ? 'start' : 'middle', smallest: Math.min(...lines.map(l => l.size)) };
  }

  /** One card's SVG content, drawn with its trim box at (0,0)-(w,h); `bleed` extends the colour to the cut. */
  function cardBody(o, w, h, bleed) {
    const lay = layout(o, w, h);
    const parts = [`<rect x="${r2(-bleed)}" y="${r2(-bleed)}" width="${r2(w + 2 * bleed)}" height="${r2(h + 2 * bleed)}" fill="#ffffff"/>`];
    if (o.layout === 'left') parts.push(`<rect x="${r2(-bleed)}" y="${r2(-bleed)}" width="${r2(5 + bleed)}" height="${r2(h + 2 * bleed)}" fill="${o.accent}"/>`);
    else parts.push(`<rect x="${r2(w / 2 - 10)}" y="12.2" width="20" height="0.6" fill="${o.accent}"/>`);
    for (const l of lay.lines) parts.push(`<text x="${r2(lay.x)}" y="${r2(l.y)}" font-size="${r2(l.size)}"${l.bold ? ' font-weight="700"' : ''} fill="${l.color}" text-anchor="${lay.anchor}">${esc(l.text)}</text>`);
    return { svg: parts.join('\n'), smallest: lay.smallest };
  }

  /** Cards that fit on A4 inside a 10 mm margin, as columns × rows. */
  function sheetGrid(w, h) {
    const cols = Math.floor((A4.w - 2 * SHEET_MARGIN) / w), rows = Math.floor((A4.h - 2 * SHEET_MARGIN) / h);
    return { cols, rows, count: cols * rows };
  }

  function build(o) {
    const { w, h } = SIZES[o.size];
    const font = 'font-family="Helvetica, Arial, sans-serif"';
    if (o.output === 'card') {
      const c = cardBody(o, w, h, BLEED);
      const W = w + 2 * BLEED, H = h + 2 * BLEED;
      return { smallest: c.smallest, svg: `<svg xmlns="http://www.w3.org/2000/svg" width="${r2(W)}mm" height="${r2(H)}mm" viewBox="0 0 ${r2(W)} ${r2(H)}" ${font}>\n<!-- ${r2(w)} x ${r2(h)} mm card with ${BLEED} mm bleed on every side: the print shop trims ${BLEED} mm off each edge -->\n<g transform="translate(${BLEED} ${BLEED})">\n${c.svg}\n</g>\n</svg>\n` };
    }
    const g = sheetGrid(w, h);
    const ox = (A4.w - g.cols * w) / 2, oy = (A4.h - g.rows * h) / 2;
    const c = cardBody(o, w, h, 0);
    const cards = [];
    for (let r = 0; r < g.rows; r++) for (let k = 0; k < g.cols; k++) cards.push(`<g transform="translate(${r2(ox + k * w)} ${r2(oy + r * h)})">\n${c.svg}\n</g>`);
    // Crop marks just outside the grid, on every cut line.
    const marks = [];
    const len = 5, gap = 1.5;
    for (let k = 0; k <= g.cols; k++) { const x = r2(ox + k * w); marks.push(`<line x1="${x}" y1="${r2(oy - gap - len)}" x2="${x}" y2="${r2(oy - gap)}"/>`, `<line x1="${x}" y1="${r2(oy + g.rows * h + gap)}" x2="${x}" y2="${r2(oy + g.rows * h + gap + len)}"/>`); }
    for (let r = 0; r <= g.rows; r++) { const y = r2(oy + r * h); marks.push(`<line x1="${r2(ox - gap - len)}" y1="${y}" x2="${r2(ox - gap)}" y2="${y}"/>`, `<line x1="${r2(ox + g.cols * w + gap)}" y1="${y}" x2="${r2(ox + g.cols * w + gap + len)}" y2="${y}"/>`); }
    return { smallest: c.smallest, grid: g, svg: `<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297" ${font}>\n<!-- A4 sheet: ${g.cols} x ${g.rows} = ${g.count} cards of ${r2(w)} x ${r2(h)} mm. Print at 100% (Actual size), then cut along the crop marks. -->\n<rect width="210" height="297" fill="#ffffff"/>\n${cards.join('\n')}\n<g stroke="#000000" stroke-width="0.2">\n${marks.join('\n')}\n</g>\n</svg>\n` };
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Your name', type: 'text', value: 'Ayesha Malik' },
      { id: 'title', label: 'Job title', type: 'text', value: 'Interior Designer' },
      { id: 'company', label: 'Company', type: 'text', value: 'Noor Interiors' },
      { id: 'phone', label: 'Phone', type: 'text', value: '+92 300 1234567' },
      { id: 'email', label: 'Email', type: 'text', value: 'ayesha@noorinteriors.pk' },
      { id: 'website', label: 'Website', type: 'text', value: 'noorinteriors.pk' },
      { id: 'address', label: 'Address (one line)', type: 'text', value: '12-B Gulberg III, Lahore' },
      { id: 'size', label: 'Card size', type: 'select', value: 'us', options: Object.keys(SIZES).map(k => ({ value: k, label: SIZES[k].label })) },
      { id: 'layout', label: 'Layout', type: 'select', value: 'left', options: Object.keys(LAYOUTS).map(k => ({ value: k, label: LAYOUTS[k] })) },
      { id: 'accent', label: 'Accent colour', type: 'color', value: '#0f766e' },
      { id: 'output', label: 'Download', type: 'select', value: 'sheet', options: Object.keys(OUTPUTS).map(k => ({ value: k, label: OUTPUTS[k] })) }
    ],
    compute(v) {
      const t = (x, label, max) => {
        const s = String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');
        if (s.length > max) L.fail(`Keep ${label} under ${max} characters.`);
        return s;
      };
      const o = { name: t(v.name, 'the name', 40), title: t(v.title, 'the job title', 60), company: t(v.company, 'the company', 60), phone: t(v.phone, 'the phone', 40),
        email: t(v.email, 'the email', 80), website: t(v.website, 'the website', 80), address: t(v.address, 'the address', 100) };
      if (!o.name) L.fail('Enter the name to print on the card.');
      if (o.phone && !/^\+?[\d\s()-]{7,30}$/.test(o.phone)) L.fail('Write the phone with digits, spaces, dashes or brackets only, like +92 300 1234567.');
      if (o.phone && o.phone.replace(/\D/g, '').length < 7) L.fail('The phone number needs at least 7 digits.');
      if (o.email && !/^[^\s@<>()",;]+@[a-z0-9-]+(\.[a-z0-9-]+)+$/i.test(o.email)) L.fail('Enter the email like name@example.com, or leave it blank.');
      if (o.website && !/^(https?:\/\/)?[a-z0-9-]+(\.[a-z0-9-]+)+(\/\S*)?$/i.test(o.website)) L.fail('Enter the website like example.com, or leave it blank.');
      o.website = o.website.replace(/^https?:\/\//i, '').replace(/\/$/, '');
      const m = /^#?([0-9a-f]{6})$/i.exec(String(v.accent || '').trim());
      if (!m) L.fail('Enter the accent colour as a hex colour like #0f766e.');
      o.accent = '#' + m[1].toLowerCase();
      const size = L.choice(SIZES, v.size, 'card size');
      o.size = v.size;
      o.layout = L.choice(LAYOUTS, v.layout, 'layout') && v.layout;
      o.output = L.choice(OUTPUTS, v.output, 'download type') && v.output;
      const r = build(o);
      const g = sheetGrid(size.w, size.h);
      return {
        items: [
          { label: 'Card size', value: `${r2(size.w)} × ${r2(size.h)} mm (${r2(size.w / 25.4)} × ${r2(size.h / 25.4)} in)` },
          { label: o.output === 'card' ? 'File size with bleed' : 'Cards per A4 sheet', value: o.output === 'card' ? `${r2(size.w + 2 * BLEED)} × ${r2(size.h + 2 * BLEED)} mm` : `${g.count} (${g.cols} across × ${g.rows} down)` },
          { label: 'Smallest text', value: `${L.fmt(pt(r.smallest), 1)} pt` },
          { label: 'Print', value: 'Open the SVG in a browser, print at 100% (Actual size), no "fit to page"' }
        ],
        text: r.svg, filename: o.output === 'card' ? 'business-card.svg' : 'business-cards-a4.svg', mime: 'image/svg+xml',
        note: 'Text is kept at least 4 mm inside the cut. Use card paper of about 300 gsm. Fonts are Helvetica or Arial from the printing computer, so check one test print before printing many.'
      };
    }
  };
  return { meta, spec, build, sheetGrid, layout };
});
