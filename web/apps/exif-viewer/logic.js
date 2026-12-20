(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'exif-viewer', name: 'EXIF Viewer', tagline: 'Read photo metadata',
    features: ['Reads the EXIF data inside JPEG photos (and PNG or WebP files that carry EXIF): camera, lens, date taken and settings',
      'Shutter speed, aperture, ISO, focal length, flash and orientation in plain words', 'GPS location in decimal degrees and degrees-minutes-seconds, with a privacy warning before you share the photo',
      'Every tag found, in a table you can download as CSV', 'The photo is read in your browser and never uploaded']
  };

  const MAX = 30 * 1024 * 1024;
  const TYPE_SIZE = { 1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8 };

  const IFD0 = { 0x010E: 'Description', 0x010F: 'Camera maker', 0x0110: 'Camera model', 0x0112: 'Orientation', 0x011A: 'X resolution', 0x011B: 'Y resolution', 0x0128: 'Resolution unit',
    0x0131: 'Software', 0x0132: 'Date modified', 0x013B: 'Artist', 0x8298: 'Copyright' };
  const EXIF = { 0x829A: 'Exposure time', 0x829D: 'F-number', 0x8822: 'Exposure program', 0x8827: 'ISO', 0x9003: 'Date taken', 0x9004: 'Date digitised', 0x9011: 'Time zone (taken)',
    0x9204: 'Exposure bias', 0x9207: 'Metering mode', 0x9209: 'Flash', 0x920A: 'Focal length', 0xA002: 'Width (pixels)', 0xA003: 'Height (pixels)', 0xA402: 'Exposure mode',
    0xA403: 'White balance', 0xA405: 'Focal length (35 mm equivalent)', 0xA433: 'Lens maker', 0xA434: 'Lens model', 0xA431: 'Camera serial number', 0xA420: 'Image unique ID' };
  const GPS = { 0x0001: 'GPS latitude ref', 0x0002: 'GPS latitude', 0x0003: 'GPS longitude ref', 0x0004: 'GPS longitude', 0x0005: 'GPS altitude ref', 0x0006: 'GPS altitude',
    0x0007: 'GPS time (UTC)', 0x001D: 'GPS date' };

  const ORIENT = { 1: 'Normal', 2: 'Mirrored left-right', 3: 'Rotated 180°', 4: 'Mirrored top-bottom', 5: 'Mirrored and rotated 90° anticlockwise', 6: 'Rotated 90° clockwise',
    7: 'Mirrored and rotated 90° clockwise', 8: 'Rotated 90° anticlockwise' };
  const PROGRAM = { 0: 'Not defined', 1: 'Manual', 2: 'Normal program', 3: 'Aperture priority', 4: 'Shutter priority', 5: 'Creative', 6: 'Action', 7: 'Portrait', 8: 'Landscape' };
  const METERING = { 0: 'Unknown', 1: 'Average', 2: 'Centre-weighted average', 3: 'Spot', 4: 'Multi-spot', 5: 'Pattern (matrix)', 6: 'Partial', 255: 'Other' };

  /** Finds the TIFF block that holds EXIF inside a JPEG, PNG (eXIf) or WebP (EXIF) file. */
  function findTiff(b) {
    const s4 = i => String.fromCharCode(b[i], b[i + 1], b[i + 2], b[i + 3]);
    if (b[0] === 0xFF && b[1] === 0xD8) {
      let i = 2;
      while (i + 4 <= b.length) {
        if (b[i] !== 0xFF) return { kind: 'JPEG', tiff: null };
        const m = b[i + 1];
        if (m === 0xFF) { i++; continue; }
        if (m === 0xD9 || m === 0xDA) return { kind: 'JPEG', tiff: null };
        if (m === 0x01 || (m >= 0xD0 && m <= 0xD7)) { i += 2; continue; }
        const len = (b[i + 2] << 8) | b[i + 3];
        if (len < 2) return { kind: 'JPEG', tiff: null };
        if (m === 0xE1 && len >= 8 && s4(i + 4) === 'Exif' && b[i + 8] === 0 && b[i + 9] === 0) return { kind: 'JPEG', tiff: b.subarray(i + 10, Math.min(b.length, i + 2 + len)) };
        i += 2 + len;
      }
      return { kind: 'JPEG', tiff: null };
    }
    if (b[0] === 0x89 && s4(1).slice(0, 3) === 'PNG') {
      let i = 8;
      while (i + 12 <= b.length) {
        const len = ((b[i] << 24) >>> 0) + (b[i + 1] << 16) + (b[i + 2] << 8) + b[i + 3];
        const type = s4(i + 4);
        if (type === 'eXIf') return { kind: 'PNG', tiff: b.subarray(i + 8, Math.min(b.length, i + 8 + len)) };
        if (type === 'IEND') break;
        i += 12 + len;
      }
      return { kind: 'PNG', tiff: null };
    }
    if (s4(0) === 'RIFF' && s4(8) === 'WEBP') {
      let i = 12;
      while (i + 8 <= b.length) {
        const len = b[i + 4] | (b[i + 5] << 8) | (b[i + 6] << 16) | ((b[i + 7] << 24) >>> 0);
        if (s4(i) === 'EXIF') { let t = b.subarray(i + 8, Math.min(b.length, i + 8 + len)); if (String.fromCharCode(...t.slice(0, 4)) === 'Exif') t = t.subarray(6); return { kind: 'WebP', tiff: t }; }
        i += 8 + len + (len % 2);
      }
      return { kind: 'WebP', tiff: null };
    }
    if ((b[0] === 0x49 && b[1] === 0x49 && b[2] === 42 && b[3] === 0) || (b[0] === 0x4D && b[1] === 0x4D && b[2] === 0 && b[3] === 42)) return { kind: 'TIFF', tiff: b };
    return null;
  }

  /** Reads the IFDs of a TIFF block into { ifd0, exif, gps } maps of tag → value. Bad offsets are skipped, never followed. */
  function readTiff(t) {
    if (t.length < 8) L.fail('The EXIF block in this file is cut short.');
    const le = t[0] === 0x49 && t[1] === 0x49;
    if (!le && !(t[0] === 0x4D && t[1] === 0x4D)) L.fail('The EXIF block in this file is damaged (no II or MM byte-order mark).');
    const u16 = i => (le ? t[i] | (t[i + 1] << 8) : (t[i] << 8) | t[i + 1]);
    const u32 = i => (le ? (t[i] | (t[i + 1] << 8) | (t[i + 2] << 16)) + t[i + 3] * 16777216 : t[i] * 16777216 + ((t[i + 1] << 16) | (t[i + 2] << 8) | t[i + 3]));
    const s32 = i => { const v = u32(i); return v >= 2147483648 ? v - 4294967296 : v; };
    if (u16(2) !== 42) L.fail('The EXIF block in this file is damaged (wrong TIFF marker).');
    const seen = new Set();
    function ifd(off) {
      const out = {};
      if (!off || off + 2 > t.length || seen.has(off)) return out;
      seen.add(off);
      const n = Math.min(u16(off), 500);
      for (let k = 0; k < n; k++) {
        const e = off + 2 + k * 12;
        if (e + 12 > t.length) break;
        const tag = u16(e), type = u16(e + 2), count = u32(e + 4);
        const size = TYPE_SIZE[type];
        if (!size || count > 100000) continue;
        const total = size * count;
        const at = total <= 4 ? e + 8 : u32(e + 8);
        if (at + total > t.length) continue;
        let val;
        if (type === 2) { val = ''; for (let i = 0; i < count; i++) { const c = t[at + i]; if (c === 0) break; val += String.fromCharCode(c); } val = val.trim(); }
        else if (type === 5 || type === 10) { val = []; for (let i = 0; i < count; i++) { const a = type === 5 ? u32(at + i * 8) : s32(at + i * 8), d = type === 5 ? u32(at + i * 8 + 4) : s32(at + i * 8 + 4); val.push([a, d]); } }
        else if (type === 3 || type === 8) { val = []; for (let i = 0; i < count; i++) val.push(u16(at + i * 2)); }
        else if (type === 4 || type === 9) { val = []; for (let i = 0; i < count; i++) val.push(type === 4 ? u32(at + i * 4) : s32(at + i * 4)); }
        else { val = Array.from(t.subarray(at, at + Math.min(count, 64))); }
        out[tag] = { type, val };
      }
      return out;
    }
    const ifd0 = ifd(u32(4));
    const ptr = (d, tag) => (d[tag] && Array.isArray(d[tag].val) ? d[tag].val[0] : 0);
    return { ifd0, exif: ifd(ptr(ifd0, 0x8769)), gps: ifd(ptr(ifd0, 0x8825)), le };
  }

  const ratio = r => (r && r[1] ? r[0] / r[1] : NaN);
  /** Degrees, minutes, seconds (three rationals) to decimal degrees; ref S or W makes it negative. */
  function dmsToDecimal(dms, ref) {
    if (!Array.isArray(dms) || dms.length < 3) return NaN;
    const d = ratio(dms[0]), m = ratio(dms[1]), s = ratio(dms[2]);
    if (![d, m, s].every(Number.isFinite)) return NaN;
    const v = d + m / 60 + s / 3600;
    return /^[SW]$/i.test(String(ref || '').trim()) ? -v : v;
  }
  function dmsText(v, pos, neg) {
    const a = Math.abs(v);
    let d = Math.floor(a), m = Math.floor((a - d) * 60), s = L.round(((a - d) * 60 - m) * 60, 1);
    if (s >= 60) { s = 0; m++; } if (m >= 60) { m = 0; d++; }
    return `${d}° ${m}′ ${L.fmt(s, 1)}″ ${v < 0 ? neg : pos}`;
  }
  function exposureText(x) {
    if (!Number.isFinite(x) || x <= 0) return '';
    return x < 1 ? `1/${Math.round(1 / x)} s` : `${L.fmtSmart(L.round(x, 1), 1)} s`;
  }
  function dateText(s) { const m = /^(\d{4}):(\d{2}):(\d{2}) (\d{2}:\d{2}:\d{2})$/.exec(String(s || '')); return m ? `${m[1]}-${m[2]}-${m[3]} ${m[4]}` : String(s || ''); }

  /** Readable values of every tag that was found. */
  function describe(d) {
    const rows = [];
    const add = (group, names, map) => {
      for (const key of Object.keys(map)) {
        const tag = +key, e = map[tag];
        if (!e || !names[tag]) continue;
        const v = e.val, first = Array.isArray(v) ? v[0] : v;
        let text;
        switch (tag + ':' + group) {
          case '274:0': text = ORIENT[first] || String(first); break;
          case '33434:1': text = exposureText(ratio(first)); break;
          case '33437:1': text = Number.isFinite(ratio(first)) ? `f/${L.fmtSmart(L.round(ratio(first), 1), 1)}` : ''; break;
          case '34850:1': text = PROGRAM[first] || String(first); break;
          case '36868:1': case '36867:1': case '306:0': text = dateText(v); break;
          case '37380:1': text = Number.isFinite(ratio(first)) ? `${ratio(first) > 0 ? '+' : ''}${L.fmtSmart(L.round(ratio(first), 2), 2)} EV` : ''; break;
          case '37383:1': text = METERING[first] || String(first); break;
          case '37385:1': text = (first & 1) ? 'Fired' : 'Did not fire'; break;
          case '37386:1': text = Number.isFinite(ratio(first)) ? `${L.fmtSmart(L.round(ratio(first), 1), 1)} mm` : ''; break;
          case '41989:1': text = `${first} mm`; break;
          case '41986:1': text = ({ 0: 'Auto', 1: 'Manual', 2: 'Auto bracket' })[first] || String(first); break;
          case '41987:1': text = ({ 0: 'Auto', 1: 'Manual' })[first] || String(first); break;
          case '296:0': text = ({ 1: 'None', 2: 'inches', 3: 'centimetres' })[first] || String(first); break;
          case '282:0': case '283:0': text = L.fmtSmart(L.round(ratio(first), 2), 2); break;
          case '6:2': text = Number.isFinite(ratio(first)) ? `${L.fmtSmart(L.round(ratio(first), 1), 1)} m` : ''; break;
          case '5:2': text = first === 1 ? 'Below sea level' : 'Above sea level'; break;
          case '7:2': text = Array.isArray(v) && v.length === 3 ? v.map(r => String(Math.floor(ratio(r))).padStart(2, '0')).join(':') : ''; break;
          case '2:2': case '4:2': text = Array.isArray(v) ? v.map(r => L.fmtSmart(ratio(r), 4)).join(', ') : ''; break;
          default:
            text = typeof v === 'string' ? v : Array.isArray(v) && Array.isArray(first) ? v.map(r => L.fmtSmart(ratio(r), 4)).join(', ') : Array.isArray(v) ? v.slice(0, 16).join(', ') : String(v);
        }
        if (text === '' || text === undefined) continue;
        rows.push([['Image', 'Camera settings', 'Location'][group], names[tag], text.length > 200 ? text.slice(0, 197) + '…' : text]);
      }
    };
    add(0, IFD0, d.ifd0); add(1, EXIF, d.exif); add(2, GPS, d.gps);
    return rows;
  }

  function location(gps) {
    const g = k => gps[k] && gps[k].val;
    const lat = dmsToDecimal(g(2), g(1)), lon = dmsToDecimal(g(4), g(3));
    if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return null;
    if (lat === 0 && lon === 0) return null;
    return { lat, lon };
  }

  const spec = {
    inputs: [
      { id: 'file', label: 'Photo (JPEG; PNG and WebP if they carry EXIF)', type: 'file', accept: 'image/jpeg,image/png,image/webp,image/tiff,.jpg,.jpeg', binary: true, help: 'Read in this browser; the photo is not uploaded.' },
      { id: 'show', label: 'Table shows', type: 'select', value: 'all', options: [{ value: 'all', label: 'Every tag found' }, { value: 'camera', label: 'Camera settings only' }, { value: 'location', label: 'Location only' }] },
      { id: 'coords', label: 'Coordinates as', type: 'select', value: 'decimal', options: [{ value: 'decimal', label: 'Decimal degrees (31.52, 74.35)' }, { value: 'dms', label: 'Degrees, minutes, seconds' }] }
    ],
    compute(v) {
      const show = v.show === undefined || v.show === '' ? 'all' : v.show;
      L.choice({ all: 1, camera: 1, location: 1 }, show, 'table view');
      const coords = v.coords === undefined || v.coords === '' ? 'decimal' : v.coords;
      L.choice({ decimal: 1, dms: 1 }, coords, 'coordinate style');
      const b = v.file;
      if (!(b instanceof Uint8Array)) {
        if (typeof b === 'string' && b.length) L.fail('The photo could not be read as bytes. Choose it again.');
        return { items: [{ label: 'Photo', value: 'Choose a photo above to read its EXIF data' }, { label: 'Works with', value: 'JPEG photos from phones and cameras (PNG and WebP when they carry EXIF)' }, { label: 'Privacy', value: 'the photo stays in this browser' }] };
      }
      if (b.length === 0) L.fail('This file is empty.');
      if (b.length > MAX) L.fail('This file is over 30 MB. Choose a photo, not a video or a RAW archive.');
      const f = findTiff(b);
      if (!f) L.fail('This is not a JPEG, PNG, WebP or TIFF image. iPhone HEIC photos are not supported here: share or export them as JPEG ("Most Compatible") first.');
      if (!f.tiff) {
        return { items: [{ label: 'EXIF data', value: `None found in this ${f.kind} file`, highlight: true }, { label: 'Location', value: 'none: no GPS position in this file' },
          { label: 'Why', value: 'Screenshots, edited and downloaded images and photos sent through WhatsApp or social media usually have their EXIF removed' }],
          table: { caption: 'Tags', columns: ['Group', 'Tag', 'Value'], rows: [] } };
      }
      const d = readTiff(f.tiff);
      const all = describe(d);
      const pick = (group, name) => { const r = all.find(x => x[0] === group && x[1] === name); return r ? r[2] : ''; };
      const loc = location(d.gps);
      const camera = [pick('Image', 'Camera maker'), pick('Image', 'Camera model')].filter(Boolean);
      if (camera.length === 2 && camera[1].toLowerCase().startsWith(camera[0].toLowerCase())) camera.shift();
      const settings = [pick('Camera settings', 'Exposure time'), pick('Camera settings', 'F-number'), pick('Camera settings', 'ISO') && 'ISO ' + pick('Camera settings', 'ISO'), pick('Camera settings', 'Focal length')].filter(Boolean);
      const where = loc ? (coords === 'dms' ? `${dmsText(loc.lat, 'N', 'S')}, ${dmsText(loc.lon, 'E', 'W')}` : `${L.fmt(loc.lat, 6)}, ${L.fmt(loc.lon, 6)}`) : 'none: no GPS position in this photo';
      const rows = all.filter(r => show === 'all' || (show === 'camera' ? r[0] === 'Camera settings' : r[0] === 'Location'));
      if (loc && show !== 'camera') rows.push(['Location', 'Position (decimal degrees)', `${L.fmt(loc.lat, 6)}, ${L.fmt(loc.lon, 6)}`]);
      return {
        items: [
          { label: 'Camera', value: camera.join(' ') || 'not recorded' },
          { label: 'Taken', value: pick('Camera settings', 'Date taken') ? pick('Camera settings', 'Date taken') + (pick('Camera settings', 'Time zone (taken)') ? ' (UTC' + pick('Camera settings', 'Time zone (taken)') + ')' : ' (camera clock, time zone not recorded)') : 'not recorded' },
          { label: 'Settings', value: settings.join(' · ') || 'not recorded' },
          { label: 'Location', value: where, highlight: !!loc },
          { label: 'Orientation', value: pick('Image', 'Orientation') || 'not recorded' },
          { label: 'Tags found', value: `${all.length} (${f.kind}, ${d.le ? 'little-endian' : 'big-endian'} EXIF)` }
        ],
        table: { caption: 'EXIF tags', columns: ['Group', 'Tag', 'Value'], rows },
        note: loc ? 'This photo contains the GPS position where it was taken. Anyone you send the original file to can see it. To share safely, turn off location for the camera app, or send a copy with location removed (many phone gallery apps offer this when sharing).'
          : 'No GPS position was found. Other details (camera, date) can still identify a photo, so check before posting originals.'
      };
    }
  };
  return { meta, spec, findTiff, readTiff, describe, dmsToDecimal, dmsText, location };
});
