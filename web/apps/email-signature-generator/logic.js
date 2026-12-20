(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'email-signature-generator', name: 'Email Signature Generator', tagline: 'HTML email signatures',
    features: ['A table-based HTML signature with inline styles, the kind Gmail and Outlook keep', 'Click-to-call, click-to-email and website links built for you (0300 numbers become +92 300 …)',
      'Your accent colour, checked for contrast on a white background', 'A plain-text version for apps that do not take HTML', 'Every value is escaped, so names with & or < show correctly'] };

  const FONTS = { arial: 'Arial, Helvetica, sans-serif', verdana: 'Verdana, Geneva, sans-serif', tahoma: 'Tahoma, Geneva, sans-serif', georgia: 'Georgia, \'Times New Roman\', serif' };
  const LAYOUTS = { bar: 'Coloured bar on the left', plain: 'Plain, name on top', line: 'Line under the name' };
  const FORMATS = { html: 'HTML file (open it, select all, copy into your email settings)', text: 'Plain text' };

  const str = x => String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function field(v, id, label, max, required) {
    const s = str(v[id]);
    if (required && !s) L.fail(`Fill in ${label}.`);
    if (s.length > max) L.fail(`${L.sentence(label)} is too long (keep it under ${max} characters).`);
    return s;
  }

  /** Link for a phone number: "+92 300 1234567" or "0300-1234567" (with country code 92) -> "tel:+923001234567". */
  function telLink(phone, cc) {
    if (!/^\+?[0-9(][0-9 ()-]{5,19}$/.test(phone) || !/\d{6}/.test(phone.replace(/\D/g, ""))) L.fail('The phone number should be digits, spaces or dashes, like 0300-1234567 or +92 300 1234567.');
    const digits = phone.replace(/\D/g, '');
    if (phone.startsWith('+')) return 'tel:+' + digits;
    if (digits.startsWith('00')) return 'tel:+' + digits.slice(2);
    if (digits.startsWith('0')) return 'tel:+' + cc + digits.slice(1);
    return 'tel:' + digits;
  }

  /** "www.example.com/team" -> https://www.example.com/team (shown without https://). */
  function webLink(site) {
    const s = site.replace(/^https?:\/\//i, '');
    if (!/^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}(\/[^\s"'<>]*)?$/i.test(s)) L.fail('The website should look like www.example.com or https://example.pk/team.');
    return { href: (/^http:\/\//i.test(site) ? 'http://' : 'https://') + s, shown: s.replace(/\/$/, '') };
  }

  /** WCAG contrast ratio of a #rrggbb colour against white. */
  function contrastOnWhite(hex) {
    const ch = i => { const c = parseInt(hex.slice(i, i + 2), 16) / 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
    const lum = 0.2126 * ch(1) + 0.7152 * ch(3) + 0.0722 * ch(5);
    return 1.05 / (lum + 0.05);
  }

  function build(v) {
    const name = field(v, 'name', 'your name', 60, true);
    const title = field(v, 'title', 'the job title', 80), company = field(v, 'company', 'the company', 80);
    const phone = field(v, 'phone', 'the phone number', 25), email = field(v, 'email', 'the email address', 100);
    const site = field(v, 'website', 'the website', 120), address = field(v, 'address', 'the address', 150);
    const note = String(v.disclaimer === undefined || v.disclaimer === null ? '' : v.disclaimer).trim();
    if (note.length > 600) L.fail('The note under the signature is too long (keep it under 600 characters).');
    if (email && !/^[^\s@<>"']+@[^\s@<>"']+\.[a-z]{2,}$/i.test(email)) L.fail('The email address does not look right (like name@example.com).');
    if (!phone && !email) L.fail('Add a phone number or an email address so people can reach you.');
    const cc = str(v.cc) || '92';
    if (!/^\d{1,3}$/.test(cc)) L.fail('The country code should be 1 to 3 digits, like 92 for Pakistan.');
    const color = str(v.color).toLowerCase();
    if (!/^#[0-9a-f]{6}$/.test(color)) L.fail('Choose an accent colour like #0f6e56.');
    const font = L.choice(FONTS, v.font, 'font');
    L.choice(LAYOUTS, v.layout, 'layout');
    const layout = v.layout;
    L.choice(FORMATS, v.format, 'output');
    const tel = phone ? telLink(phone, cc) : '', web = site ? webLink(site) : null;

    const role = [title, company].filter(Boolean).join(', ');
    const link = (href, text) => `<a href="${esc(href)}" style="color:${color};text-decoration:none;">${esc(text)}</a>`;
    const contacts = [phone ? link(tel, phone) : '', email ? link('mailto:' + email, email) : '', web ? link(web.href, web.shown) : ''].filter(Boolean).join(' &nbsp;|&nbsp; ');
    const small = `font-family:${font};font-size:13px;line-height:1.5;color:#444444;`;
    const rows = [
      `<tr><td style="font-family:${font};font-size:16px;font-weight:bold;color:${color};${layout === 'line' ? `border-bottom:2px solid ${color};padding-bottom:4px;` : ''}">${esc(name)}</td></tr>`,
      role ? `<tr><td style="${small}">${esc(role)}</td></tr>` : '',
      contacts ? `<tr><td style="${small}">${contacts}</td></tr>` : '',
      address ? `<tr><td style="${small}">${esc(address)}</td></tr>` : '',
      note ? `<tr><td style="font-family:${font};font-size:11px;line-height:1.4;color:#777777;padding-top:8px;">${esc(note).replace(/\r?\n/g, '<br>')}</td></tr>` : ''
    ].filter(Boolean);
    const inner = `<table cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;">\n  ${rows.join('\n  ')}\n</table>`;
    const sig = layout === 'bar'
      ? `<table cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;"><tr>\n<td style="border-left:4px solid ${color};padding-left:12px;">\n${inner}\n</td>\n</tr></table>`
      : inner;
    const html = `<!DOCTYPE html>\n<html><head><meta charset="utf-8"><title>Email signature</title></head><body>\n<!-- Email signature: select it on the page, copy, and paste into your email signature settings. -->\n${sig}\n</body></html>\n`;
    const plain = ['--', name, role, [phone, email, web ? web.shown : ''].filter(Boolean).join(' | '), address, note].filter(Boolean).join('\n');
    return { html, plain, tel, web, email, ratio: contrastOnWhite(color), color };
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Full name', type: 'text', value: 'Sana Iqbal' },
      { id: 'title', label: 'Job title', type: 'text', value: 'Sales Manager' },
      { id: 'company', label: 'Company', type: 'text', value: 'Indus Packaging (Pvt) Ltd' },
      { id: 'phone', label: 'Phone', type: 'text', value: '0300-1234567' },
      { id: 'cc', label: 'Country code for the phone link', type: 'text', value: '92', help: 'A number starting with 0 is dialled as +92 without the 0.' },
      { id: 'email', label: 'Email', type: 'text', value: 'sana@induspack.example' },
      { id: 'website', label: 'Website (optional)', type: 'text', value: 'www.induspack.example' },
      { id: 'address', label: 'Address (optional)', type: 'text', value: 'Plot 12, Sundar Industrial Estate, Lahore', wide: true },
      { id: 'color', label: 'Accent colour', type: 'color', value: '#0f6e56' },
      { id: 'font', label: 'Font', type: 'select', value: 'arial', options: Object.keys(FONTS).map(k => ({ value: k, label: FONTS[k].split(',')[0].replace(/'/g, '') })) },
      { id: 'layout', label: 'Layout', type: 'select', value: 'bar', options: Object.keys(LAYOUTS).map(k => ({ value: k, label: LAYOUTS[k] })) },
      { id: 'disclaimer', label: 'Small note under the signature (optional)', type: 'textarea', rows: 2, value: '', wide: true, placeholder: 'e.g. Please consider the environment before printing this email.' },
      { id: 'format', label: 'Output', type: 'select', value: 'html', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) }
    ],
    compute(v) {
      const s = build(v);
      const ratio = Math.floor(s.ratio * 100) / 100;
      const html = v.format === 'html';
      return {
        items: [
          { label: 'Accent colour contrast on white', value: `${L.fmt(ratio, 2)} : 1 ` + (ratio >= 4.5 ? '(easy to read)' : ratio >= 3 ? '(fine for the name, a little light for small links)' : '(too light: pick a darker colour)') },
          { label: 'Phone link', value: s.tel || '—' },
          { label: 'Email link', value: s.email ? 'mailto:' + s.email : '—' },
          { label: 'Website link', value: s.web ? s.web.href : '—' },
          { label: html ? 'HTML size' : 'Plain text lines', value: html ? `${L.fmt(s.html.length, 0)} characters` : String(s.plain.split('\n').length) }
        ],
        text: html ? s.html : s.plain,
        filename: html ? 'email-signature.html' : 'email-signature.txt', mime: html ? 'text/html' : 'text/plain',
        note: html ? 'This app shows the HTML code, not a preview. Download it, open the file in your browser, select the signature, copy it and paste it into Gmail (Settings > Signature) or Outlook (Signatures). Pasting the code itself as text will not work.'
          : 'Plain text works everywhere, including apps that strip HTML.'
      };
    }
  };
  return { meta, spec, build, telLink, webLink, contrastOnWhite, esc };
});
