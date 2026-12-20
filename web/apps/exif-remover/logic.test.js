const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = over => app.spec.compute(Object.assign(defaults(), over));

// Builders written from the JPEG, TIFF and PNG specifications, independent of the app.
const bytes = (...parts) => Uint8Array.from(parts.flatMap(p => (typeof p === 'string' ? [...p].map(c => c.charCodeAt(0)) : Array.from(p))));
const u16 = n => [n >> 8, n & 255], u32 = n => [n >>> 24, (n >> 16) & 255, (n >> 8) & 255, n & 255];
const entry = (tag, type, count, value4) => [...u16(tag), ...u16(type), ...u32(count), ...value4];
const rational = (a, b) => [...u32(a), ...u32(b)];
// Big-endian TIFF: IFD0 at 8 (4 entries, ends at 62), "Canon\0" at 62, GPS IFD at 68 (ends at 122), latitude at 122, longitude at 146.
const tiff = bytes('MM', [0, 42], u32(8), u16(4),
  entry(0x010F, 2, 6, u32(62)), entry(0x0110, 2, 4, [69, 79, 83, 0]), entry(0x0112, 3, 1, [0, 6, 0, 0]), entry(0x8825, 4, 1, u32(68)), u32(0),
  'Canon\0', u16(4), entry(1, 2, 2, [78, 0, 0, 0]), entry(2, 5, 3, u32(122)), entry(3, 2, 2, [69, 0, 0, 0]), entry(4, 5, 3, u32(146)), u32(0),
  rational(31, 1), rational(31, 1), rational(1344, 100), rational(74, 1), rational(21, 1), rational(1080, 100));
const SOI = [0xFF, 0xD8], APP0 = bytes([0xFF, 0xE0, 0, 16], 'JFIF\0', [1, 1, 0, 0, 1, 0, 1, 0, 0]);
const APP1 = bytes([0xFF, 0xE1], u16(2 + 6 + tiff.length), 'Exif\0\0', tiff);
const DQT = [0xFF, 0xDB, 0, 4, 0, 1], COM = bytes([0xFF, 0xFE, 0, 7], 'hello');
const SOS = [0xFF, 0xDA, 0, 8, 1, 1, 0, 0, 63, 0], DATA = [0x12, 0x34, 0xFF, 0x00, 0x56, 0xFF, 0xD0, 0x78], EOI = [0xFF, 0xD9];
const photo = bytes(SOI, APP0, APP1, DQT, COM, SOS, DATA, EOI, 'XX');
// Rotation-only EXIF by hand: "Exif\0\0", MM, 42, IFD at 8, one entry 0x0112 SHORT 1 = 6, no next IFD: 34 bytes after the marker.
const ROT6 = bytes([0xFF, 0xE1, 0, 34], 'Exif\0\0', 'MM', [0, 42], u32(8), u16(1), entry(0x0112, 3, 1, [0, 6, 0, 0]), u32(0));

test('JPEG: GPS 31° 31\' 13.44" N, 74° 21\' 10.8" E = 31.52040, 74.35300 (Lahore); camera and rotation read', () => {
  assert.equal(tiff.length, 170);
  const r = run({ file: photo });
  assert.equal(r.items[0].value, 'Yes: 31.52040, 74.35300 (https://www.google.com/maps?q=31.5204,74.353)');
  const t = Object.fromEntries(r.table.rows);
  assert.equal(t['Camera make'], 'Canon');
  assert.equal(t['Camera model'], 'EOS');
  assert.equal(t['Orientation'], '6 (turned right (portrait))');
  assert.equal(t['Comment'], 'hello');
  // EXIF 178 + 2, comment 7 + 2, trailing "XX" 2 = 191 bytes in 3 blocks
  assert.equal(r.items[1].value, '3 blocks, 191 bytes');
});

test('JPEG cleaned byte for byte: SOI, JFIF, rotation-only EXIF, then the picture untouched up to EOI', () => {
  const c = app.clean(photo, { keepIcc: true, keepRotation: true });
  assert.deepEqual(Array.from(c.bytes), Array.from(bytes(SOI, APP0, ROT6, DQT, SOS, DATA, EOI)));
  const noRot = app.clean(photo, { keepRotation: false });
  assert.deepEqual(Array.from(noRot.bytes), Array.from(bytes(SOI, APP0, DQT, SOS, DATA, EOI)));
  // cleaning a clean photo changes nothing
  assert.deepEqual(Array.from(app.clean(noRot.bytes, {}).bytes), Array.from(noRot.bytes));
  assert.equal(run({ file: noRot.bytes }).items[1].value, 'Nothing: this photo is already clean');
});

test('PNG: tEXt "Author" is shown and removed, other chunks kept; data: link is standard Base64', () => {
  const chunk = (type, data) => bytes(u32(data.length), type, data, [0, 0, 0, 0]);
  const sig = [0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A];
  const IHDR = chunk('IHDR', [0, 0, 0, 1, 0, 0, 0, 1, 8, 0, 0, 0, 0]), IDAT = chunk('IDAT', [1, 2]), IEND = chunk('IEND', []);
  const png = bytes(sig, IHDR, chunk('tEXt', bytes('Author\0Ali')), IDAT, IEND);
  const r = run({ file: png, copy: true });
  assert.deepEqual(r.table.rows[0], ['Author', 'Ali']);
  assert.equal(r.items[1].value, '1 block, 22 bytes'); // 10 data bytes + 12 for length, type and CRC
  assert.deepEqual(Array.from(app.clean(png).bytes), Array.from(bytes(sig, IHDR, IDAT, IEND)));
  assert.match(r.text, /^data:image\/png;base64,iVBORw0KGgo/); // the PNG signature in Base64
  assert.equal(app.base64(bytes('Man')), 'TWFu');
  assert.equal(app.base64(bytes('Ma')), 'TWE=');
});

test('bad input is refused with a friendly message; no file shows a ready message', () => {
  assert.match(run({}).items[0].value, /Choose a JPEG or PNG photo/);
  assert.throws(() => run({ file: bytes('GIF89a....') }), /not a JPEG or PNG/);
  assert.throws(() => run({ file: bytes(SOI, APP0, DQT) }), /cut short/);
  assert.throws(() => run({ file: bytes(SOI, [0xFF, 0xE1, 0x10, 0x00], 'Exif') }), /cut short or damaged/);
  assert.throws(() => run({ file: 'not bytes' }), /Choose the photo again/);
  assert.throws(() => run({ file: bytes(SOI, SOS, DATA) }), /picture data has no end/);
});
