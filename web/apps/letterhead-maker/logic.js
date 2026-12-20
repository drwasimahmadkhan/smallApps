(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'letterhead-maker', name: 'Letterhead Maker', tagline: 'Company letterhead to print',
    features: ['Company name, tagline, address, phone, email, website and NTN or registration number', 'Three styles: colour band, thin rule or centred; any accent colour',
      'A4 or US Letter paper, sized in millimetres', 'Download an HTML page: click in it to type your letter, then print or save as PDF', 'Header and footer repeat on every printed page; long footers wrap to two lines'] };

  const PAPERS = { a4: { w: 210, h: 297, css: 'A4', label: 'A4 (210 × 297 mm)' }, letter: { w: 215.9, h: 279.4, css: 'letter', label: 'US Letter (8.5 × 11 in)' } };
  const STYLES = { band: 'Colour band across the top', rule: 'Name on the left, thin colour rule', centre: 'Centred name and details' };
  const SIDE = 18, HEAD = 34, FOOT = 22; // mm
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const r1 = n => String(L.round(n, 1));

  /** Company name size in mm: 8 mm, shrunk so the name fits the text width (average bold glyph about 0.6 em). */
  const nameSize = (name, width) => Math.min(8, width / ([...name].length * 0.6));

  /** Footer pieces split into lines that fit `width` mm at 3 mm text (average glyph about 0.52 em). */
  function footerLines(parts, width) {
    const out = [];
    let cur = '';
    for (const p of parts) {
      const next = cur ? cur + '  ·  ' + p : p;
      if (cur && [...next].length * 3 * 0.52 > width) { out.push(cur); cur = p; } else cur = next;
    }
    if (cur) out.push(cur);
    return out;
  }

  function build(o) {
    const paper = PAPERS[o.paper];
    const width = paper.w - 2 * SIDE;
    const ns = nameSize(o.company, width);
    const foot = footerLines([o.address, o.phone, o.email, o.website, o.reg].filter(Boolean), width);
    const band = o.style === 'band';
    const centre = o.style === 'centre';
    const fg = band ? (o.light ? '#111111' : '#ffffff') : '#111111';
    const dateLine = o.date ? `<p>${esc(o.date)}</p>\n<p><br></p>\n` : '';
    const sign = o.signer ? `<p>Regards,</p>\n<p><br><br></p>\n<p>${o.signer.map(esc).join('<br>')}</p>` : '<p>Regards,</p>';
    const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>${esc(o.company)} letterhead</title>
<style>
@page { size: ${paper.css}; margin: 0; }
html, body { margin: 0; }
body { background: #e5e7eb; font: 11pt/1.5 "Segoe UI", Arial, sans-serif; color: #222; }
.tip { max-width: ${r1(paper.w)}mm; margin: 12px auto; font-size: 10pt; color: #444; }
.page { position: relative; width: ${r1(paper.w)}mm; min-height: ${r1(paper.h)}mm; margin: 0 auto 12px; background: #fff; box-sizing: border-box; padding: 0 ${SIDE}mm; }
.head { position: absolute; top: 0; left: 0; right: 0; height: ${HEAD - 6}mm; padding: 9mm ${SIDE}mm 0; box-sizing: border-box; ${band ? `background: ${o.accent}; color: ${fg};` : `border-bottom: ${o.style === 'rule' ? '0.8mm' : '0.4mm'} solid ${o.accent};`}${centre ? ' text-align: center;' : ''} -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.name { font-weight: 700; font-size: ${r1(ns)}mm; line-height: 1.1; ${band ? '' : `color: ${o.accent};`} }
.tagline { font-size: 3.6mm; margin-top: 1.5mm; opacity: .85; }
.foot { position: absolute; bottom: 0; left: 0; right: 0; height: ${FOOT - 6}mm; padding: 4mm ${SIDE}mm 0; box-sizing: border-box; border-top: 0.4mm solid ${o.accent}; font-size: 3mm; line-height: 1.5; color: #444; text-align: center; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
table.flow { width: 100%; border-collapse: collapse; }
table.flow td { padding: 0; }
.space-top { height: ${HEAD + 6}mm; }
.space-bottom { height: ${FOOT + 4}mm; }
.body { min-height: ${r1(paper.h - HEAD - FOOT - 10)}mm; outline: none; }
.body p { margin: 0 0 3mm; }
@media print {
  body { background: #fff; }
  .tip { display: none; }
  .page { margin: 0; min-height: 0; }
  .head, .foot { position: fixed; }
}
</style>
</head>
<body>
<p class="tip">Click inside the page and type your letter. Then press Ctrl+P (Cmd+P on a Mac), choose your printer or "Save as PDF", set Margins to None and turn off the browser's own headers and footers.</p>
<div class="page">
<div class="head">
<div class="name">${esc(o.company)}</div>
${o.tagline ? `<div class="tagline">${esc(o.tagline)}</div>\n` : ''}</div>
<table class="flow">
<thead><tr><td><div class="space-top"></div></td></tr></thead>
<tfoot><tr><td><div class="space-bottom"></div></td></tr></tfoot>
<tbody><tr><td><div class="body" contenteditable="true" spellcheck="true">
${dateLine}<p>To,</p>
<p>Name<br>Address</p>
<p><br></p>
<p><b>Subject:</b> </p>
<p>Dear Sir/Madam,</p>
<p>Write your letter here.</p>
<p><br></p>
${sign}
</div></td></tr></tbody>
</table>
<div class="foot">${foot.map(esc).join('<br>')}</div>
</div>
</body>
</html>
`;
    return { html, nameSize: ns, footer: foot };
  }

  const spec = {
    inputs: [
      { id: 'company', label: 'Company name', type: 'text', value: 'Noor Interiors (Pvt) Ltd' },
      { id: 'tagline', label: 'Tagline (optional)', type: 'text', value: 'Homes and offices designed with care' },
      { id: 'address', label: 'Address', type: 'text', value: '12-B Gulberg III, Lahore 54660, Pakistan' },
      { id: 'phone', label: 'Phone', type: 'text', value: '+92 42 3576 1234' },
      { id: 'email', label: 'Email', type: 'text', value: 'info@noorinteriors.pk' },
      { id: 'website', label: 'Website', type: 'text', value: 'www.noorinteriors.pk' },
      { id: 'reg', label: 'NTN or registration number (optional)', type: 'text', value: 'NTN 1234567-8' },
      { id: 'style', label: 'Style', type: 'select', value: 'band', options: Object.keys(STYLES).map(k => ({ value: k, label: STYLES[k] })) },
      { id: 'accent', label: 'Accent colour', type: 'color', value: '#1e3a8a' },
      { id: 'paper', label: 'Paper', type: 'select', value: 'a4', options: Object.keys(PAPERS).map(k => ({ value: k, label: PAPERS[k].label })) },
      { id: 'date', label: 'Letter date (blank = none)', type: 'date', value: () => L.todayISO() },
      { id: 'signer', label: 'Signed by (name, designation)', type: 'text', value: 'Ayesha Malik, Director' }
    ],
    compute(v) {
      const t = (x, label, max) => {
        const s = String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');
        if (s.length > max) L.fail(`Keep ${label} under ${max} characters.`);
        return s;
      };
      const o = { company: t(v.company, 'the company name', 60), tagline: t(v.tagline, 'the tagline', 90), address: t(v.address, 'the address', 120), phone: t(v.phone, 'the phone', 40),
        email: t(v.email, 'the email', 80), website: t(v.website, 'the website', 80), reg: t(v.reg, 'the registration number', 40) };
      if (!o.company) L.fail('Enter the company name.');
      if (!o.address && !o.phone && !o.email && !o.website) L.fail('Enter at least one way to reach you: address, phone, email or website.');
      if (o.phone && (!/^\+?[\d\s()/-]{7,40}$/.test(o.phone) || o.phone.replace(/\D/g, '').length < 7)) L.fail('Write the phone with digits, spaces or dashes, like +92 42 3576 1234.');
      if (o.email && !/^[^\s@<>()",;]+@[a-z0-9-]+(\.[a-z0-9-]+)+$/i.test(o.email)) L.fail('Enter the email like info@example.com, or leave it blank.');
      if (o.website && !/^(https?:\/\/)?[a-z0-9-]+(\.[a-z0-9-]+)+(\/\S*)?$/i.test(o.website)) L.fail('Enter the website like www.example.com, or leave it blank.');
      o.website = o.website.replace(/^https?:\/\//i, '').replace(/\/$/, '');
      const m = /^#?([0-9a-f]{6})$/i.exec(String(v.accent || '').trim());
      if (!m) L.fail('Enter the accent colour as a hex colour like #1e3a8a.');
      o.accent = '#' + m[1].toLowerCase();
      // A light band gets dark text: WCAG relative luminance above 0.4 is light enough for black text.
      const lum = [0, 2, 4].map(i => parseInt(m[1].slice(i, i + 2), 16) / 255).map(c => (c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)));
      o.light = 0.2126 * lum[0] + 0.7152 * lum[1] + 0.0722 * lum[2] > 0.4;
      L.choice(STYLES, v.style, 'style'); o.style = v.style;
      const paper = L.choice(PAPERS, v.paper, 'paper size'); o.paper = v.paper;
      o.date = String(v.date || '').trim() ? L.longDate(L.parseDate(v.date, 'letter date', { minYear: 1900, maxYear: 2200 })).replace(/^\w+, /, '') : '';
      const signer = t(v.signer, 'the signer', 80);
      o.signer = signer ? signer.split(/\s*,\s*/).filter(Boolean) : null;
      const r = build(o);
      return {
        items: [
          { label: 'Paper', value: `${paper.label}, ${SIDE} mm side margins` },
          { label: 'Company name size', value: `${L.fmt(r.nameSize / 25.4 * 72, 1)} pt` },
          { label: 'Footer', value: `${r.footer.length} line${r.footer.length === 1 ? '' : 's'}: ${r.footer.join(' / ')}` },
          { label: 'How to use', value: 'Open the downloaded file, click in the page to type, then print or save as PDF' }
        ],
        text: r.html, filename: 'letterhead.html', mime: 'text/html',
        note: 'In the print box choose Margins: None and untick "Headers and footers", or the browser adds its own lines. The band colour prints only if your printer prints backgrounds (it is switched on in the file).'
      };
    }
  };
  return { meta, spec, build, footerLines, nameSize };
});
