(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'image-to-base64', name: 'Image to Base64', tagline: 'Convert an image into a data URI',
    features: ['Turns a PNG, JPEG, GIF, WebP, SVG, BMP, ICO or AVIF file into a data: URI', 'Detects the real image type from the file itself and reads its width and height',
      'Ready to paste as a data URI, plain Base64, a CSS background, an HTML <img> tag or Markdown', 'Shows the size before and after (Base64 adds about a third) and warns when an image is too big to inline',
      'Shows a preview of the image; the file never leaves your browser']
  };

  const MAX = 5 * 1024 * 1024;
  const ALPH = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';

  /** Standard Base64 (RFC 4648) of bytes, with = padding. */
  function base64(bytes) {
    const out = [];
    let chunk = '';
    for (let i = 0; i < bytes.length; i += 3) {
      const a = bytes[i], b = bytes[i + 1], c = bytes[i + 2];
      const n = (a << 16) | ((b || 0) << 8) | (c || 0);
      chunk += ALPH[(n >> 18) & 63] + ALPH[(n >> 12) & 63] + (i + 1 < bytes.length ? ALPH[(n >> 6) & 63] : '=') + (i + 2 < bytes.length ? ALPH[n & 63] : '=');
      if (chunk.length >= 8192) { out.push(chunk); chunk = ''; }
    }
    out.push(chunk);
    return out.join('');
  }

  const u16be = (b, i) => (b[i] << 8) | b[i + 1];
  const u16le = (b, i) => b[i] | (b[i + 1] << 8);
  const u24le = (b, i) => b[i] | (b[i + 1] << 8) | (b[i + 2] << 16);
  const u32be = (b, i) => ((b[i] << 24) >>> 0) + (b[i + 1] << 16) + (b[i + 2] << 8) + b[i + 3];
  const i32le = (b, i) => b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24);
  const ascii = (b, i, n) => String.fromCharCode.apply(null, Array.from(b.slice(i, i + n)));

  function jpegSize(b) {
    let i = 2;
    while (i + 9 < b.length) {
      if (b[i] !== 0xFF) return null;
      const m = b[i + 1];
      if (m === 0xFF) { i++; continue; }
      if (m === 0xD8 || m === 0x01 || (m >= 0xD0 && m <= 0xD7)) { i += 2; continue; }
      const len = u16be(b, i + 2);
      if (m >= 0xC0 && m <= 0xCF && m !== 0xC4 && m !== 0xC8 && m !== 0xCC) return { w: u16be(b, i + 7), h: u16be(b, i + 5) };
      if (len < 2) return null;
      i += 2 + len;
    }
    return null;
  }

  /** Real type and pixel size from the first bytes of the file. */
  function sniff(b) {
    const has = (sig, at) => sig.every((x, k) => b[(at || 0) + k] === x);
    if (has([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])) return { mime: 'image/png', name: 'PNG', size: b.length >= 24 ? { w: u32be(b, 16), h: u32be(b, 20) } : null };
    if (has([0xFF, 0xD8, 0xFF])) return { mime: 'image/jpeg', name: 'JPEG', size: jpegSize(b) };
    if (ascii(b, 0, 6) === 'GIF87a' || ascii(b, 0, 6) === 'GIF89a') return { mime: 'image/gif', name: 'GIF', size: b.length >= 10 ? { w: u16le(b, 6), h: u16le(b, 8) } : null };
    if (ascii(b, 0, 4) === 'RIFF' && ascii(b, 8, 4) === 'WEBP') {
      const kind = ascii(b, 12, 4);
      let size = null;
      if (kind === 'VP8X' && b.length >= 30) size = { w: u24le(b, 24) + 1, h: u24le(b, 27) + 1 };
      else if (kind === 'VP8 ' && b.length >= 30 && has([0x9D, 0x01, 0x2A], 23)) size = { w: u16le(b, 26) & 0x3FFF, h: u16le(b, 28) & 0x3FFF };
      else if (kind === 'VP8L' && b.length >= 25 && b[20] === 0x2F) { const v = b[21] | (b[22] << 8) | (b[23] << 16) | (b[24] << 24); size = { w: (v & 0x3FFF) + 1, h: ((v >>> 14) & 0x3FFF) + 1 }; }
      return { mime: 'image/webp', name: 'WebP', size };
    }
    if (ascii(b, 0, 2) === 'BM' && b.length >= 26) return { mime: 'image/bmp', name: 'BMP', size: { w: Math.abs(i32le(b, 18)), h: Math.abs(i32le(b, 22)) } };
    if (has([0x00, 0x00, 0x01, 0x00]) && b.length >= 8) return { mime: 'image/x-icon', name: 'ICO (icon)', size: { w: b[6] || 256, h: b[7] || 256 } };
    if (ascii(b, 4, 4) === 'ftyp' && /^avi[fs]$/.test(ascii(b, 8, 4))) return { mime: 'image/avif', name: 'AVIF', size: null };
    const head = new TextDecoder('utf-8', { fatal: false }).decode(b.slice(0, 4096)).replace(/^\uFEFF/, '');
    if (/^\s*(<\?xml[^>]*>\s*)?(<!--[\s\S]*?-->\s*)*(<!DOCTYPE[^>]*>\s*)?<svg[\s>]/i.test(head)) {
      const tag = /<svg[^>]*>/i.exec(head);
      const wm = tag && /\swidth\s*=\s*["']([\d.]+)(px)?["']/.exec(tag[0]), hm = tag && /\sheight\s*=\s*["']([\d.]+)(px)?["']/.exec(tag[0]);
      return { mime: 'image/svg+xml', name: 'SVG', size: wm && hm ? { w: +wm[1], h: +hm[1] } : null };
    }
    return null;
  }

  function sizeText(n) { return n < 1024 ? `${n} bytes` : n < 1048576 ? `${L.fmt(n / 1024, 1)} KB (${L.fmt(n, 0)} bytes)` : `${L.fmt(n / 1048576, 2)} MB (${L.fmt(n, 0)} bytes)`; }

  function showPreview(uri) {
    if (typeof document === 'undefined' || !document.head) return;
    let s = document.getElementById('b64-preview-style');
    if (!s) { s = document.createElement('style'); s.id = 'b64-preview-style'; document.head.appendChild(s); }
    s.textContent = uri ? `.sa-results::before{content:"";display:block;height:140px;margin:0 0 14px;background:url("${uri}") no-repeat left center/contain;}` : '';
  }

  const FORMATS = {
    uri: 'Data URI (data:image/…;base64,…)', b64: 'Base64 only (no prefix)', css: 'CSS background-image', html: 'HTML <img> tag', md: 'Markdown image'
  };

  const spec = {
    inputs: [
      { id: 'file', label: 'Image file', type: 'file', accept: 'image/*,.svg,.ico', binary: true, help: 'Read in this browser; it is not uploaded.' },
      { id: 'format', label: 'Copy as', type: 'select', value: 'uri', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) },
      { id: 'alt', label: 'Alt text (for the HTML and Markdown versions)', type: 'text', value: 'Logo', help: 'Describe the image for people using screen readers.' },
      { id: 'wrap', label: 'Break the Base64 into lines of 76 characters', type: 'checkbox', value: false, help: 'Email (MIME) style; leave off for web pages.' }
    ],
    compute(v) {
      showPreview('');
      const fmt = v.format === undefined || v.format === '' ? 'uri' : v.format;
      L.choice(FORMATS, fmt, 'output format');
      const alt = String(v.alt === undefined || v.alt === null ? '' : v.alt);
      if (alt.length > 200) L.fail('Keep the alt text to 200 characters or fewer.');
      const b = v.file;
      if (!b || !(b instanceof Uint8Array) || b.length === 0) {
        if (typeof b === 'string' && b.length) L.fail('The file could not be read as bytes. Choose it again.');
        if (b instanceof Uint8Array) L.fail('This file is empty.');
        return { items: [{ label: 'Image', value: 'Choose an image file above to convert it' }, { label: 'Works with', value: 'PNG, JPEG, GIF, WebP, SVG, BMP, ICO and AVIF' }, { label: 'Best for', value: 'small icons and logos (under about 10 KB)' }] };
      }
      if (b.length > MAX) L.fail(`This image is ${sizeText(b.length)}. The limit is 5 MB, and data URIs over about 100 KB make pages slow; link to the image file instead.`);
      const t = sniff(b);
      if (!t) L.fail('This file is not an image a browser can show (PNG, JPEG, GIF, WebP, SVG, BMP, ICO or AVIF). Check it is not a PDF, HEIC or document.');
      let data = base64(b);
      if (v.wrap) data = data.replace(/(.{76})(?=.)/g, '$1\n');
      const uri = `data:${t.mime};base64,${base64(b)}`;
      const shown = v.wrap ? `data:${t.mime};base64,\n${data}` : uri;
      const altEsc = alt.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
      const out = { uri: shown, b64: data, css: `background-image: url("${uri}");`, html: `<img src="${uri}" alt="${altEsc}"${t.size ? ` width="${t.size.w}" height="${t.size.h}"` : ''}>`, md: `![${alt.replace(/[[\]\\]/g, '\\$&')}](${uri})` }[fmt];
      showPreview(uri);
      const warn = b.length > 100 * 1024 ? 'This image is big for a data URI: it cannot be cached separately and makes the page or CSS file slower. Link to the image file instead, or shrink it first. '
        : b.length > 10 * 1024 ? 'Over 10 KB: fine for an occasional image, but small icons are where data URIs help most. ' : '';
      return {
        items: [
          { label: 'Type', value: `${t.name} (${t.mime})` },
          { label: 'Image size', value: t.size ? `${L.fmt(t.size.w, 0)} × ${L.fmt(t.size.h, 0)} pixels` : 'not stated in the file' },
          { label: 'File size', value: sizeText(b.length) },
          { label: 'Data URI length', value: `${L.fmt(uri.length, 0)} characters (${L.fmt((uri.length / b.length - 1) * 100, 0)}% bigger than the file)` }
        ],
        text: out,
        note: warn + (fmt === 'html' && !alt.trim() ? 'The alt text is empty: fine for decoration, but describe the image if it carries meaning. ' : '') + 'The preview above is made from this data URI, so what you see is what you paste.'
      };
    }
  };
  return { meta, spec, base64, sniff, jpegSize };
});
