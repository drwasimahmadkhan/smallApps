(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'ups-backup-calculator', name: 'UPS Backup Calculator', tagline: 'Battery backup time for a load',
    features: ['Backup time for any load in watts', 'One or more batteries, any Ah rating', 'Tubular, dry and lithium batteries', 'Allows for faster drain at heavy loads (Peukert)'] };

  // k is the Peukert exponent (how much capacity a battery loses when drained fast, rated at 20 hours);
  // usable is how much the UPS takes out before its low-battery cut-off.
  const TYPES = {
    tubular: { label: 'Tubular lead-acid', k: 1.25, usable: 0.8 },
    dry: { label: 'Dry / sealed (AGM, gel)', k: 1.15, usable: 0.8 },
    lithium: { label: 'Lithium (LiFePO4)', k: 1.05, usable: 0.9 }
  };
  const RATED_HOURS = 20;

  /** Backup in hours for a load (W) on n batteries of volts and ah each. */
  function backup(watts, volts, ah, n, type, eff) {
    const t = L.choice(TYPES, type, 'battery type');
    const current = watts / (eff * n * volts); // amps drawn from each battery
    const rate = Math.min(1, Math.pow(ah / (current * RATED_HOURS), t.k - 1)); // never more than the 20-hour capacity
    return { hours: t.usable * ah / current * rate, current, cRate: current / ah, simple: t.usable * ah * volts * n * eff / watts };
  }
  /** "1 h 45 min" */
  function hm(hours) {
    const total = Math.round(hours * 60);
    const h = Math.floor(total / 60), m = total % 60;
    return h ? `${h.toLocaleString('en-US')} h ${m} min` : `${m} min`;
  }

  const spec = {
    inputs: [
      { id: 'load', label: 'Load (watts)', type: 'number', value: '300', help: 'Add up what will run: a fan about 80 W, an LED bulb 10 to 15 W, a router 10 W, a TV 100 W.' },
      { id: 'volts', label: 'Battery voltage (each)', type: 'select', value: '12', options: ['12', '24', '48'].map(x => ({ value: x, label: x + ' V' })) },
      { id: 'ah', label: 'Battery capacity (Ah, each)', type: 'number', value: '100' },
      { id: 'count', label: 'Number of batteries', type: 'number', value: '1' },
      { id: 'type', label: 'Battery type', type: 'select', value: 'tubular', options: Object.keys(TYPES).map(k => ({ value: k, label: TYPES[k].label })) },
      { id: 'eff', label: 'UPS efficiency (%)', type: 'number', value: '85' }
    ],
    compute(v) {
      const watts = L.num(v.load, 'Load', { min: 1, max: 100000 });
      const volts = L.choice({ 12: 12, 24: 24, 48: 48 }, String(v.volts), 'battery voltage');
      const ah = L.num(v.ah, 'Battery capacity', { min: 1, max: 10000 });
      const n = L.num(v.count, 'Number of batteries', { integer: true, min: 1, max: 64 });
      const eff = L.num(v.eff, 'UPS efficiency', { min: 50, max: 100 }) / 100;
      const r = backup(watts, volts, ah, n, v.type, eff);
      const heavy = r.cRate > (v.type === 'lithium' ? 1 : 0.5);
      const rows = [0.5, 0.75, 1, 1.5, 2].map(f => [L.fmtSmart(watts * f, 0) + ' W', hm(backup(watts * f, volts, ah, n, v.type, eff).hours)]);
      return {
        items: [
          { label: 'Backup time', value: hm(r.hours), highlight: true },
          { label: 'Current from each battery', value: `${L.fmt(r.current, 1)} A (${L.fmt(r.cRate, 2)} C)` },
          { label: 'Energy stored', value: L.fmt(volts * ah * n, 0) + ' Wh' },
          { label: 'Simple estimate (ignores faster drain)', value: hm(r.simple) },
          { label: 'Load check', value: heavy ? 'Very heavy for these batteries: expect less backup and add a battery' : 'Fine for these batteries' }
        ],
        table: { caption: 'Backup at other loads', columns: ['Load', 'Backup'], rows },
        note: 'Estimate for healthy, fully charged batteries at about 25 °C. Old batteries, heat and frequent deep discharge give less. The UPS itself must also be rated for the load.'
      };
    }
  };
  return { meta, spec, backup, hm };
});
