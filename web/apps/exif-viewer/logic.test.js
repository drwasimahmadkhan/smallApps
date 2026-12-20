const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

/** Builds a JPEG whose APP1 segment holds a TIFF block with the given IFD0, Exif and GPS entries. */
function jpegWithExif(little, ifd0, exif, gps) {
  const bytes = [];
  const u16 = v => (little ? [v & 255, v >> 8] : [v >> 8, v & 255]);
  const u32 = v => (little ? [v & 255, (v >> 8) & 255, (v >> 16) & 255, v >>> 24] : [v >>> 24, (v >> 16) & 255, (v >> 8) & 255, v & 255]);
  const groups = [ifd0, exif, gps].filter(Boolean);
  // Layout: header (8), then each IFD, then its out-of-line data.
  const enc = e => {
    if (e.type === 2) { const b = [...Buffer.from(e.value, 'latin1'), 0]; return { count: b.length, data: b }; }
    if (e.type === 3) return { count: e.value.length, data: e.value.flatMap(u16) };
    if (e.type === 4) return { count: e.value.length, data: e.value.flatMap(u32) };
    if (e.type === 5) return { count: e.value.length, data: e.value.flatMap(([a, b]) => u32(a).concat(u32(b))) };
    throw new Error('type');
  };
  let offset = 8;
  const plan = groups.map(g => { const start = offset; offset += 2 + g.length * 12 + 4; return { g, start }; });
  const out = [...(little ? [0x49, 0x49] : [0x4D, 0x4D]), ...u16(42), ...u32(8)];
  const extra = [];
  // pointers to Exif and GPS IFDs go into IFD0
  if (exif) ifd0.push({ tag: 0x8769, type: 4, value: [plan[1].start] });
  if (gps) ifd0.push({ tag: 0x8825, type: 4, value: [plan[exif ? 2 : 1].start] });
  // recompute plan sizes now that IFD0 grew
  offset = 8;
  plan.forEach(p => { p.start = offset; offset += 2 + p.g.length * 12 + 4; });
  if (exif) ifd0.find(e => e.tag === 0x8769).value = [plan[1].start];
  if (gps) ifd0.find(e => e.tag === 0x8825).value = [plan[exif ? 2 : 1].start];
  let dataAt = offset;
  for (const p of plan) {
    out.push(...u16(p.g.length));
    for (const e of p.g) {
      const { count, data } = enc(e);
      out.push(...u16(e.tag), ...u16(e.type), ...u32(count));
      if (data.length <= 4) out.push(...data, ...new Array(4 - data.length).fill(0));
      else { out.push(...u32(dataAt)); extra.push(...data); dataAt += data.length; }
    }
    out.push(...u32(0));
  }
  const tiff = out.concat(extra);
  const app1 = [0xFF, 0xE1, (tiff.length + 8) >> 8, (tiff.length + 8) & 255, 0x45, 0x78, 0x69, 0x66, 0, 0, ...tiff];
  bytes.push(0xFF, 0xD8, ...app1, 0xFF, 0xD9);
  return new Uint8Array(bytes);
}

const sample = little => jpegWithExif(little,
  [{ tag: 0x010F, type: 2, value: 'Canon' }, { tag: 0x0110, type: 2, value: 'Canon EOS 200D' }, { tag: 0x0112, type: 3, value: [6] }],
  [{ tag: 0x829A, type: 5, value: [[1, 125]] }, { tag: 0x829D, type: 5, value: [[28, 10]] }, { tag: 0x8827, type: 3, value: [400] },
    { tag: 0x9003, type: 2, value: '2026:03:14 09:26:53' }, { tag: 0x920A, type: 5, value: [[50, 1]] }, { tag: 0x9209, type: 3, value: [16] }],
  [{ tag: 0x0001, type: 2, value: 'N' }, { tag: 0x0002, type: 5, value: [[31, 1], [31, 1], [12, 1]] }, { tag: 0x0003, type: 2, value: 'E' }, { tag: 0x0004, type: 5, value: [[74, 1], [21, 1], [0, 1]] }]);

test('reads camera, settings and GPS from a little-endian (Intel) EXIF block, worked by hand', () => {
  const r = app.spec.compute({ file: sample(true), show: 'all', coords: 'decimal' });
  assert.equal(r.items[0].value, 'Canon EOS 200D', 'maker repeated at the start of the model is shown once');
  assert.equal(r.items[1].value, '2026-03-14 09:26:53 (camera clock, time zone not recorded)');
  assert.equal(r.items[2].value, '1/125 s · f/2.8 · ISO 400 · 50 mm');
  // 31° 31′ 12″ = 31 + 31/60 + 12/3600 = 31.52; 74° 21′ 0″ = 74.35 (Lahore)
  assert.equal(r.items[3].value, '31.520000, 74.350000');
  assert.equal(r.items[4].value, 'Rotated 90° clockwise');
  assert.match(r.note, /GPS position/);
  const flash = r.table.rows.find(x => x[1] === 'Flash');
  assert.equal(flash[2], 'Did not fire'); // 16 = 0b10000, bit 0 clear
});

test('big-endian (Motorola) files give the same answers; DMS display', () => {
  const r = app.spec.compute({ file: sample(false), show: 'location', coords: 'dms' });
  assert.equal(r.items[2].value, '1/125 s · f/2.8 · ISO 400 · 50 mm');
  assert.equal(r.items[3].value, '31° 31′ 12.0″ N, 74° 21′ 0.0″ E');
  assert.ok(r.table.rows.every(x => x[0] === 'Location'));
  assert.equal(app.dmsToDecimal([[33, 1], [30, 1], [0, 1]], 'S'), -33.5);
  assert.equal(app.dmsText(-0.5, 'N', 'S'), '0° 30′ 0.0″ S');
});

test('a photo without EXIF, and no file yet, are explained instead of failing', () => {
  const plain = new Uint8Array([0xFF, 0xD8, 0xFF, 0xDB, 0x00, 0x04, 0, 0, 0xFF, 0xD9]);
  const r = app.spec.compute({ file: plain, show: 'all', coords: 'decimal' });
  assert.equal(r.items[0].value, 'None found in this JPEG file');
  assert.equal(r.items[1].value, 'none: no GPS position in this file');
  const none = app.spec.compute({ file: '', show: 'all', coords: 'decimal' });
  assert.equal(none.items[0].value, 'Choose a photo above to read its EXIF data');
});

test('damaged offsets are skipped, not followed', () => {
  const b = sample(true);
  const t = app.findTiff(b).tiff;
  // Point the Exif IFD pointer far past the end of the block.
  const d0 = app.readTiff(t);
  assert.ok(d0.exif[0x829A]);
  const broken = new Uint8Array(b);
  const tiffStart = b.indexOf(0x49);
  // IFD0 starts at 8; its 4th entry (index 3) is the Exif pointer; value field at 8 + 2 + 3 × 12 + 8
  const at = tiffStart + 8 + 2 + 3 * 12 + 8;
  broken[at] = 0xFF; broken[at + 1] = 0xFF; broken[at + 2] = 0x00; broken[at + 3] = 0x00;
  const r = app.spec.compute({ file: broken, show: 'all', coords: 'decimal' });
  assert.equal(r.items[0].value, 'Canon EOS 200D');
  assert.equal(r.items[2].value, 'not recorded');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute({ file: new Uint8Array(Buffer.from('%PDF-1.7')), show: 'all', coords: 'decimal' }), /HEIC/);
  assert.throws(() => app.spec.compute({ file: new Uint8Array(0), show: 'all', coords: 'decimal' }), /empty/);
  assert.throws(() => app.spec.compute({ file: '', show: 'everything', coords: 'decimal' }), /Choose a valid table view/);
  const bad = new Uint8Array([0xFF, 0xD8, 0xFF, 0xE1, 0, 16, 0x45, 0x78, 0x69, 0x66, 0, 0, 0x58, 0x58, 0, 42, 0, 0, 0, 8]);
  assert.throws(() => app.spec.compute({ file: bad, show: 'all', coords: 'decimal' }), /damaged/);
});
