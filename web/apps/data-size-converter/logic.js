(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'data-size-converter', name: 'Data Size Converter', tagline: 'Bits and bytes in decimal and binary', features: ['KB/MB/GB (1000) and KiB/MiB/GiB (1024)', 'Bits and bytes', 'Explains why a 1 TB drive shows 931 GB'] };
  const UNITS = [{ id: 'b', label: 'Bits', factor: 1 / 8 }, { id: 'B', label: 'Bytes', factor: 1 }];
  ['K', 'M', 'G', 'T', 'P'].forEach((p, i) => {
    UNITS.push({ id: p + 'B', label: p + 'B (decimal)', factor: Math.pow(1000, i + 1) });
    UNITS.push({ id: p + 'iB', label: p + 'iB (binary)', factor: Math.pow(1024, i + 1) });
  });
  UNITS.push({ id: 'Mb', label: 'Megabits', factor: 125000 }, { id: 'Gb', label: 'Gigabits', factor: 125000000 });
  const spec = L.unitConverterSpec(UNITS, { value: '1', from: 'TB', note: 'Drive makers use decimal units (1 TB = 1,000,000,000,000 bytes); Windows shows binary units, so 1 TB appears as about 931 GiB.' });
  return { meta, spec, UNITS };
});
