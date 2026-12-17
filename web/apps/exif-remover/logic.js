(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'exif-remover', name: 'EXIF Remover', tagline: 'Strip location and camera data',
    features: ['Shows what a JPEG or PNG photo gives away: GPS location (with a map link), camera make and model, serial number, date taken, software and comments',
      'Finds EXIF, XMP, Photoshop/IPTC, comments, PNG text chunks and extra data hidden after the picture',
      'Makes a cleaned copy with all of it removed, without re-compressing the picture (same quality)', 'Keeps the colour profile and the rotation flag if you want, so the photo still looks and turns the same',
      'Works on your device: the photo is never uploaded'] };

  const MAX_BYTES = 25 * 1024 * 1024, MAX_LINK = 1536 * 1024; // browsers cap address-bar links at about 2 MB
  const on = x => x === true || x === 'true' || x === 'on';
  const ascii = (b, s, e) => { let t = ''; for (let i = s; i < e && i < b.length; i++) t += String.fromCharCode(b[i]); return t; };
  const startsWith = (b, s, text) => ascii(b, s, s + text.length) === text;

  // ---------- TIFF / EXIF reading ----------
  const TYPE_SIZE = { 1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8 };
  const TAGS0 = { 0x010F: 'Camera make', 0x0110: 'Camera model', 0x0112: 'Orientation', 0x0131: 'Software', 0x0132: 'Date changed', 0x013B: 'Artist', 0x8298: 'Copyright', 0x010E: 'Description' };
  const TAGS_EXIF = { 0x9003: 'Date taken', 0xA434: 'Lens', 0xA431: 'Camera serial number', 0xA420: 'Unique image ID', 0x9286: 'User comment', 0xA430: 'Camera owner' };

  /** Reads the TIFF block of an EXIF segment: returns { fields: [[label, value]], gps: {lat, lon, alt} | null, orientation }. */
  function readTiff(b, base, end) {
    const out = { fields: [], gps: null, orientation: 1, broken: false };
    if (end - base < 8) { out.broken = true; return out; }
    const le = b[base] === 0x49 && b[base + 1] === 0x49;
    if (!le && !(b[base] === 0x4D && b[base + 1] === 0x4D)) { out.broken = true; return out; }
    const u16 = o => (o + 2 > end ? NaN : le ? b[o] | (b[o + 1] << 8) : (b[o] << 8) | b[o + 1]);
    const u32 = o => (o + 4 > end ? NaN : le ? (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16)) + b[o + 3] * 16777216 : b[o] * 16777216 + ((b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3]));
    function ifd(off) {
      const at = base + off, entries = new Map();
      const n = u16(at);
      if (!Number.isFinite(off) || !Number.isFinite(n) || n > 500) { out.broken = true; return entries; }
      for (let i = 0; i < n; i++) {
        const e = at + 2 + i * 12;
        const tag = u16(e), type = u16(e + 2), count = u32(e + 4);
        const size = (TYPE_SIZE[type] || 0) * count;
        if (!size || !Number.isFinite(size) || size > 65536) continue;
        const vo = size <= 4 ? e + 8 : base + u32(e + 8);
        if (!(vo >= base && vo + size <= end)) { out.broken = true; continue; }
        let value;
        if (type === 2 || type === 7) value = ascii(b, vo, vo + size).replace(/\0[\s\S]*$/, '').replace(/^(ASCII|UNICODE)\0*/, '').trim();
        else if (type === 3) value = Array.from({ length: count }, (_, k) => u16(vo + 2 * k));
        else if (type === 4 || type === 9) value = Array.from({ length: count }, (_, k) => u32(vo + 4 * k));
        else if (type === 5 || type === 10) value = Array.from({ length: count }, (_, k) => { const d = u32(vo + 8 * k + 4); return d ? u32(vo + 8 * k) / d : NaN; });
        else value = Array.from(b.subarray(vo, vo + size));
        entries.set(tag, value);
      }
      return entries;
    }
    const ifd0 = ifd(u32(base + 4));
    const keep = (tags, map) => { for (const [t, label] of Object.entries(tags)) { const val = map.get(+t); if (val !== undefined && String(val) !== '') out.fields.push([label, Array.isArray(val) ? val.join(', ') : val]); } };
    keep(TAGS0, ifd0);
    if (ifd0.has(0x0112)) out.orientation = ifd0.get(0x0112)[0];
    if (ifd0.has(0x8769)) keep(TAGS_EXIF, ifd(ifd0.get(0x8769)[0]));
    if (ifd0.has(0x8825)) {
      const g = ifd(ifd0.get(0x8825)[0]);
      const dms = a => (Array.isArray(a) && a.length === 3 && a.every(Number.isFinite) ? a[0] + a[1] / 60 + a[2] / 3600 : NaN);
      let lat = dms(g.get(2)), lon = dms(g.get(4));
      if (g.get(1) === 'S') lat = -lat;
      if (g.get(3) === 'W') lon = -lon;
      const alt = g.has(6) ? g.get(6)[0] * (g.has(5) && g.get(5)[0] === 1 ? -1 : 1) : NaN;
      if (Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180) out.gps = { lat, lon, alt };
      else if (g.size) out.fields.push(['GPS block', 'present but without a readable position']);
    }
    return out;
  }

  /** A minimal EXIF segment (APP1) holding only the orientation flag, big-endian. */
  function orientationApp1(o) {
    return new Uint8Array([0xFF, 0xE1, 0x00, 0x22, 0x45, 0x78, 0x69, 0x66, 0x00, 0x00, 0x4D, 0x4D, 0x00, 0x2A, 0x00, 0x00, 0x00, 0x08,
      0x00, 0x01, 0x01, 0x12, 0x00, 0x03, 0x00, 0x00, 0x00, 0x01, 0x00, o, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]);
  }

  // ---------- JPEG ----------
  function cleanJpeg(b, opts) {
    const found = [], keep = [], info = { fields: [], gps: null, orientation: 1, broken: false };
    const note = (what, bytes) => found.push([what, bytes]);
    keep.push([0, 2]);
    let p = 2, insertAt = -1, ended = false; // the rotation-only EXIF goes after SOI and JFIF, before everything else
    while (p < b.length) {
      if (b[p] !== 0xFF) L.fail('This JPEG file looks damaged: a section marker is missing.');
      while (b[p] === 0xFF && b[p + 1] === 0xFF) p++; // fill bytes
      const m = b[p + 1];
      if (m === undefined) break;
      if (m === 0xD9) { keep.push([p, p + 2]); p += 2; ended = true; break; }
      if ((m >= 0xD0 && m <= 0xD7) || m === 0x01) { keep.push([p, p + 2]); p += 2; continue; }
      if (p + 4 > b.length) L.fail('This JPEG file is cut short.');
      const len = (b[p + 2] << 8) | b[p + 3];
      const end = p + 2 + len;
      if (len < 2 || end > b.length) L.fail('This JPEG file is cut short or damaged.');
      const d = p + 4;
      let drop = null;
      if (m === 0xE1 && startsWith(b, d, 'Exif\0')) {
        drop = 'EXIF (camera, date, GPS)';
        const t = readTiff(b, d + 6, end);
        info.fields.push(...t.fields); info.gps = info.gps || t.gps; info.broken = info.broken || t.broken;
        if (t.orientation !== 1) info.orientation = t.orientation;
      } else if (m === 0xE1) drop = startsWith(b, d, 'http://ns.adobe.com/xap/1.0/') ? 'XMP (editing history, may hold GPS)' : 'Other APP1 data';
      else if (m === 0xED) drop = 'Photoshop / IPTC (captions, names, places)';
      else if (m === 0xFE) { drop = 'Comment'; const c = ascii(b, d, Math.min(end, d + 80)).replace(/[^\x20-\x7e]/g, '').trim(); if (c) info.fields.push(['Comment', c]); }
      else if (m === 0xE2) { if (!(opts.keepIcc && startsWith(b, d, 'ICC_PROFILE\0'))) drop = startsWith(b, d, 'ICC_PROFILE\0') ? 'Colour profile' : startsWith(b, d, 'MPF\0') ? 'Multi-picture index (extra pictures)' : 'Other APP2 data'; }
      else if (m >= 0xE3 && m <= 0xEF && m !== 0xEE) drop = `Maker data (APP${m - 0xE0})`;
      if (drop) note(drop, len + 2);
      else {
        if (m !== 0xE0 && insertAt < 0) insertAt = keep.length;
        keep.push([p, end]);
      }
      p = end;
      if (m === 0xDA) { // compressed picture data runs until the next real marker
        let q = p;
        while (q + 1 < b.length && !(b[q] === 0xFF && b[q + 1] !== 0x00 && !(b[q + 1] >= 0xD0 && b[q + 1] <= 0xD7))) q++;
        if (q + 1 >= b.length) L.fail('This JPEG file is cut short: the picture data has no end.');
        keep.push([p, q]);
        p = q;
      }
    }
    if (!ended) L.fail('This JPEG file is cut short: it has no end-of-image marker.');
    if (p < b.length) note('Extra data after the end of the picture (hidden pictures or maker data)', b.length - p);
    if (opts.keepRotation && info.orientation >= 2 && info.orientation <= 8) keep.splice(insertAt < 0 ? keep.length : insertAt, 0, orientationApp1(info.orientation));
    return { found, info, parts: keep };
  }

  // ---------- PNG ----------
  const PNG_SIG = [0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A];
  function cleanPng(b, opts) {
    const found = [], keep = [[0, 8]], info = { fields: [], gps: null, orientation: 1, broken: false };
    let p = 8, ended = false;
    while (p + 12 <= b.length) {
      const len = b[p] * 16777216 + ((b[p + 1] << 16) | (b[p + 2] << 8) | b[p + 3]);
      const type = ascii(b, p + 4, p + 8);
      const end = p + 12 + len;
      if (!/^[A-Za-z]{4}$/.test(type) || end > b.length) L.fail('This PNG file is cut short or damaged.');
      const d = p + 8;
      let drop = null;
      if (type === 'eXIf') { drop = 'EXIF (camera, date, GPS)'; const t = readTiff(b, d, d + len); info.fields.push(...t.fields); info.gps = t.gps; info.broken = t.broken; }
      else if (type === 'tEXt' || type === 'zTXt' || type === 'iTXt') {
        drop = 'Text notes (' + type + ')';
        const z = b.indexOf(0, d);
        const key = ascii(b, d, z > d && z < d + len ? z : d + Math.min(len, 79));
        const val = type === 'tEXt' && z > 0 && z < d + len ? ascii(b, z + 1, Math.min(d + len, z + 81)).replace(/[^\x20-\x7e]/g, '').trim() : '';
        info.fields.push([key || 'Text', val || '(stored compressed or in Unicode)']);
      } else if (type === 'tIME') drop = 'Last-changed time';
      else if (type === 'iCCP' && !opts.keepIcc) drop = 'Colour profile';
      if (drop) found.push([drop, len + 12]); else keep.push([p, end]);
      p = end;
      if (type === 'IEND') { ended = true; break; }
    }
    if (!ended) L.fail('This PNG file is cut short: it has no IEND chunk.');
    if (p < b.length) found.push(['Extra data after the end of the picture', b.length - p]);
    return { found, info, parts: keep };
  }

  /** Cleans a photo: returns { kind, bytes (cleaned), found: [[what, bytes]], info }. */
  function clean(bytes, opts) {
    const o = Object.assign({ keepIcc: true, keepRotation: true }, opts);
    const b = bytes;
    let kind, r;
    if (b.length >= 3 && b[0] === 0xFF && b[1] === 0xD8 && b[2] === 0xFF) { kind = 'JPEG'; r = cleanJpeg(b, o); }
    else if (b.length >= 8 && PNG_SIG.every((x, i) => b[i] === x)) { kind = 'PNG'; r = cleanPng(b, o); }
    else L.fail('This is not a JPEG or PNG photo. Other formats (HEIC, WebP, GIF) are not supported yet.');
    const size = r.parts.reduce((t, x) => t + (x instanceof Uint8Array ? x.length : x[1] - x[0]), 0);
    const out = new Uint8Array(size);
    let at = 0;
    for (const x of r.parts) { const chunk = x instanceof Uint8Array ? x : b.subarray(x[0], x[1]); out.set(chunk, at); at += chunk.length; }
    return { kind, bytes: out, found: r.found, info: r.info };
  }

  function base64(u8) {
    const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
    let s = '';
    for (let i = 0; i < u8.length; i += 3) {
      const n = (u8[i] << 16) | ((u8[i + 1] || 0) << 8) | (u8[i + 2] || 0);
      s += A[(n >> 18) & 63] + A[(n >> 12) & 63] + (i + 1 < u8.length ? A[(n >> 6) & 63] : '=') + (i + 2 < u8.length ? A[n & 63] : '=');
    }
    return s;
  }
  const kb = n => (n < 1024 ? `${n} bytes` : `${L.fmt(n / 1024, 1)} KB`);
  const ORIENT = { 1: 'upright', 3: 'upside down', 6: 'turned right (portrait)', 8: 'turned left (portrait)', 2: 'mirrored', 4: 'mirrored upside down', 5: 'mirrored and turned', 7: 'mirrored and turned' };

  const spec = {
    inputs: [
      { id: 'file', label: 'Photo (JPEG or PNG)', type: 'file', accept: 'image/jpeg,image/png,.jpg,.jpeg,.png', binary: true },
      { id: 'keepIcc', label: 'Keep the colour profile (no personal data; keeps colours the same)', type: 'checkbox', value: true },
      { id: 'keepRotation', label: 'Keep the rotation flag (so portrait photos stay upright)', type: 'checkbox', value: true },
      { id: 'copy', label: 'Give me the cleaned copy as a data: link (photos up to 1.5 MB)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const note = 'Nothing is uploaded. This page can only show text, so the cleaned copy comes as a data: link: copy it, paste it into the address bar of a new tab, press Enter, then right-click the picture and choose Save image. Sharing apps such as WhatsApp also strip most of this data, but email and file transfers keep it.';
      const f = v.file;
      if (f === undefined || f === null || f === '' || (f.length === 0 && typeof f !== 'string')) {
        return { items: [{ label: 'Ready', value: 'Choose a JPEG or PNG photo to see what it gives away' }, { label: 'Looks for', value: 'GPS location, camera, serial number, dates, software, comments, hidden extra data' }, { label: 'Privacy', value: 'The photo stays on this device' }], note };
      }
      if (!(f instanceof Uint8Array)) L.fail('Choose the photo again: it was not read as a file.');
      if (f.length > MAX_BYTES) L.fail(`The photo is ${L.fmt(f.length / 1048576, 1)} MB; choose one under 25 MB.`);
      const r = clean(f, { keepIcc: on(v.keepIcc), keepRotation: on(v.keepRotation) });
      const removed = r.found.reduce((t, x) => t + x[1], 0);
      const g = r.info.gps;
      const rows = [];
      if (g) rows.push(['GPS location', `${L.fmt(Math.abs(g.lat), 5)}° ${g.lat < 0 ? 'S' : 'N'}, ${L.fmt(Math.abs(g.lon), 5)}° ${g.lon < 0 ? 'W' : 'E'}${Number.isFinite(g.alt) ? `, ${L.fmt(g.alt, 0)} m high` : ''}`]);
      for (const [k, val] of r.info.fields) rows.push([k, k === 'Orientation' ? `${val} (${ORIENT[val] || 'unknown'})` : String(val)]);
      for (const [what, n] of r.found) rows.push(['Removed: ' + what, kb(n)]);
      const items = [
        { label: 'Location', value: g ? `Yes: ${L.fmt(g.lat, 5)}, ${L.fmt(g.lon, 5)} (https://www.google.com/maps?q=${L.round(g.lat, 5)},${L.round(g.lon, 5)})` : 'No GPS position found' },
        { label: 'Found and removed', value: r.found.length ? `${r.found.length} block${r.found.length === 1 ? '' : 's'}, ${kb(removed)}` : 'Nothing: this photo is already clean' },
        { label: 'Size', value: `${kb(f.length)} → ${kb(r.bytes.length)} (${r.kind}, picture not re-compressed)` }
      ];
      if (r.info.orientation !== 1) items.push({ label: 'Rotation', value: on(v.keepRotation) ? `Kept (${ORIENT[r.info.orientation] || 'flag ' + r.info.orientation}); nothing else of the EXIF is kept` : 'Removed: the cleaned photo may show sideways; tick "Keep the rotation flag" to avoid this' });
      if (r.info.broken) items.push({ label: 'Warning', value: 'Part of the metadata was damaged and could not be read; it was removed anyway' });
      let text;
      if (on(v.copy)) {
        if (r.bytes.length > MAX_LINK) items.push({ label: 'Cleaned copy', value: `Too big for a data: link (${kb(r.bytes.length)}; browsers allow about 1.5 MB). Use the report above with your phone\u2019s "remove location" option instead.` });
        else text = `data:image/${r.kind === 'JPEG' ? 'jpeg' : 'png'};base64,` + base64(r.bytes);
      }
      return { items, table: { caption: 'What the photo contains', columns: ['Item', 'Value'], rows: rows.length ? rows : [['Metadata', 'None found']] }, text, note };
    }
  };
  return { meta, spec, clean, readTiff, base64 };
});
