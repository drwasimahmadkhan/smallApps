(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'frequency-converter', name: 'Frequency Converter', tagline: 'Hz, kHz, MHz and GHz',
    features: ['Hz, kHz, MHz, GHz, THz and rpm', 'Start from a period (s, ms, µs, ns) instead', 'Period and wavelength in air, cable or water', 'Quarter-wave antenna length for radio'] };

  // How many hertz one of each unit is. Period units are inverse (frequency = 1 / period).
  const UNITS = {
    hz: { label: 'Hz', f: 1 }, khz: { label: 'kHz', f: 1e3 }, mhz: { label: 'MHz', f: 1e6 }, ghz: { label: 'GHz', f: 1e9 }, thz: { label: 'THz', f: 1e12 },
    rpm: { label: 'rpm (turns per minute)', f: 1 / 60 },
    s: { label: 'Period in seconds', p: 1 }, ms: { label: 'Period in milliseconds', p: 1e-3 }, us: { label: 'Period in microseconds (µs)', p: 1e-6 }, ns: { label: 'Period in nanoseconds', p: 1e-9 }
  };
  const C = 299792458; // speed of light, m/s (exact)
  const WAVES = {
    radio: { label: 'Radio or light in air', speed: C },
    coax: { label: 'Signal in coax cable (66% of light speed)', speed: C * 0.66 },
    sound: { label: 'Sound in air at 20 °C (343 m/s)', speed: 343 },
    water: { label: 'Sound in water (1,480 m/s)', speed: 1480 }
  };
  const PREFIX = [[1e-3, 'm'], [1e-6, 'µ'], [1e-9, 'n'], [1e-12, 'p'], [1e-15, 'f']];
  const sig4 = x => L.fmtSmart(Number(x.toPrecision(4)), 6);
  /** A time with the SI prefix that keeps it between 1 and 999, to 4 significant figures, like 10 ns. */
  function si(x, unit) {
    const a = Math.abs(x);
    if (a >= 1) return sig4(x) + ' ' + unit; // whole seconds stay seconds (no "ks")
    const p = PREFIX.find(([f]) => a >= f * 0.9999995) || PREFIX[PREFIX.length - 1];
    return sig4(x / p[0]) + ' ' + p[1] + unit;
  }
  /** A length in km, m, cm, mm, µm or nm, to 4 significant figures, like 2.998 m or 34.3 cm. */
  function len(m) {
    const UNITS_M = [[1000, 'km'], [1, 'm'], [0.01, 'cm'], [0.001, 'mm'], [1e-6, 'µm'], [1e-9, 'nm'], [1e-12, 'pm']];
    const p = UNITS_M.find(([f]) => m >= f * 0.9999995) || UNITS_M[UNITS_M.length - 1];
    return sig4(m / p[0]) + ' ' + p[1];
  }
  /** Frequency in Hz from a value in any unit. */
  function toHz(value, unit) {
    const u = L.choice(UNITS, unit, 'unit');
    return u.f !== undefined ? value * u.f : 1 / (value * u.p);
  }

  const spec = {
    inputs: [
      { id: 'value', label: 'Value', type: 'number', value: '100' },
      { id: 'unit', label: 'Unit', type: 'select', value: 'mhz', options: Object.keys(UNITS).map(k => ({ value: k, label: UNITS[k].label })) },
      { id: 'wave', label: 'Wave travelling as', type: 'select', value: 'radio', options: Object.keys(WAVES).map(k => ({ value: k, label: WAVES[k].label })) }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { positive: true });
      const hz = toHz(x, v.unit);
      if (hz < 1e-3 * 0.9999995 || hz > 1e16) L.fail('That works out beyond 0.001 Hz to 10,000 THz. Please check the number and unit.');
      const w = L.choice(WAVES, v.wave, 'wave type');
      const lambda = w.speed / hz;
      const items = [
        { label: 'Hertz', value: L.fmtSmart(hz, 6) + ' Hz', highlight: true },
        { label: 'Kilohertz', value: L.fmtSmart(hz / 1e3, 6) + ' kHz' },
        { label: 'Megahertz', value: L.fmtSmart(hz / 1e6, 6) + ' MHz' },
        { label: 'Gigahertz', value: L.fmtSmart(hz / 1e9, 9) + ' GHz' },
        { label: 'Period (one cycle)', value: si(1 / hz, 's') },
        { label: 'Wavelength', value: len(lambda) }
      ];
      if (v.wave === 'radio' || v.wave === 'coax') items.push({ label: 'Quarter-wave antenna', value: len(lambda / 4) });
      return {
        items,
        table: { caption: 'All units', columns: ['Unit', 'Value'], rows: [
          ['Hz', L.fmtSmart(hz, 6)], ['kHz', L.fmtSmart(hz / 1e3, 9)], ['MHz', L.fmtSmart(hz / 1e6, 9)], ['GHz', L.fmtSmart(hz / 1e9, 9)], ['THz', L.fmtSmart(hz / 1e12, 9)],
          ['rpm', L.fmtSmart(hz * 60, 6)], ['Period', si(1 / hz, 's')], ['Wavelength', len(lambda)]] },
        note: `Wavelength = speed ÷ frequency, using ${L.fmtSmart(w.speed, 0)} m/s. A real quarter-wave wire antenna is usually cut about 5% shorter than the figure shown.`
      };
    }
  };
  return { meta, spec, toHz, si, len };
});
