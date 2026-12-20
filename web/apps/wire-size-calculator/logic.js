(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'wire-size-calculator', name: 'Wire Size Calculator', tagline: 'Cable size for current and length',
    features: ['Copper PVC cable size for single-phase circuits', 'Checks both current rating and voltage drop', 'Allows for hot rooms and cable in conduit', 'Shows the Pakistani 3/29, 7/29, 7/36 style equivalent'] };

  // Copper, PVC-insulated single-core cables, two loaded (single-phase), 30 °C ambient:
  // current ratings and voltage drop (mV per amp per metre) from BS 7671 Appendix 4, Tables 4D1A and 4D1B.
  const CABLES = [
    { mm2: 1, conduit: 13.5, clipped: 15.5, mv: 44 }, { mm2: 1.5, conduit: 17.5, clipped: 20, mv: 29 }, { mm2: 2.5, conduit: 24, clipped: 27, mv: 18 },
    { mm2: 4, conduit: 32, clipped: 37, mv: 11 }, { mm2: 6, conduit: 41, clipped: 47, mv: 7.3 }, { mm2: 10, conduit: 57, clipped: 65, mv: 4.4 },
    { mm2: 16, conduit: 76, clipped: 87, mv: 2.8 }, { mm2: 25, conduit: 101, clipped: 114, mv: 1.8 }, { mm2: 35, conduit: 125, clipped: 141, mv: 1.3 }
  ];
  // Ambient temperature correction for 70 °C PVC cable (BS 7671 Table 4B1).
  const AMBIENT = { 30: 1, 35: 0.94, 40: 0.87, 45: 0.79, 50: 0.71 };
  const METHOD = { conduit: 'In conduit or trunking (in or on the wall)', clipped: 'Clipped directly to the wall' };
  // Local cables named strands/wire gauge in thousandths of an inch: area = strands x pi x (d/2)².
  const IMPERIAL = [[3, 29], [7, 29], [7, 36], [7, 44], [7, 52], [7, 64], [19, 52], [19, 64]].map(([n, d]) => ({ name: `${n}/${d}`, mm2: n * Math.PI * Math.pow(d * 0.0254 / 2, 2) }));

  /** Smallest local cable with at least `mm2` of copper. */
  function imperialFor(mm2) { return IMPERIAL.find(c => c.mm2 >= mm2 - 1e-9) || null; }

  /** Rating and drop for every size, and the smallest that passes both checks. */
  function choose(amps, lengthM, volts, maxDropPct, method, ambient) {
    const derate = L.choice(AMBIENT, String(ambient), 'room temperature');
    L.choice(METHOD, method, 'installation method');
    const rows = CABLES.map(c => {
      const rating = c[method] * derate, drop = c.mv * amps * lengthM / 1000;
      return { mm2: c.mm2, rating, drop, dropPct: drop / volts * 100, okCurrent: rating >= amps, okDrop: drop / volts * 100 <= maxDropPct + 1e-9 };
    });
    return { rows, best: rows.find(r => r.okCurrent && r.okDrop) || null, derate };
  }

  const spec = {
    inputs: [
      { id: 'load', label: 'Load', type: 'number', value: '20' },
      { id: 'loadUnit', label: 'Load is in', type: 'select', value: 'A', options: [{ value: 'A', label: 'Amps' }, { value: 'W', label: 'Watts' }, { value: 'kW', label: 'Kilowatts' }] },
      { id: 'length', label: 'Cable run, one way', type: 'number', value: '20' },
      { id: 'lenUnit', label: 'Length in', type: 'select', value: 'm', options: [{ value: 'm', label: 'Metres' }, { value: 'ft', label: 'Feet' }] },
      { id: 'volts', label: 'Supply voltage', type: 'number', value: '230' },
      { id: 'drop', label: 'Allowed voltage drop (%)', type: 'number', value: '5', help: '3% for lights, 5% for other circuits.' },
      { id: 'method', label: 'How the cable runs', type: 'select', value: 'conduit', options: Object.keys(METHOD).map(k => ({ value: k, label: METHOD[k] })) },
      { id: 'ambient', label: 'Hottest room temperature (°C)', type: 'select', value: '40', options: Object.keys(AMBIENT).map(k => ({ value: k, label: k + ' °C' })) }
    ],
    compute(v) {
      const volts = L.num(v.volts, 'Supply voltage', { min: 100, max: 480 });
      const load = L.num(v.load, 'Load', { positive: true, max: 1e6 });
      const unit = L.choice({ A: 1, W: 1, kW: 1000 }, v.loadUnit, 'load unit');
      const amps = v.loadUnit === 'A' ? load : load * unit / volts;
      if (amps > 1000) L.fail('That is more than 1,000 amps. Please check the load and its unit.');
      const lenRaw = L.num(v.length, 'Cable run', { positive: true, max: 10000 });
      const lengthM = lenRaw * L.choice({ m: 1, ft: 0.3048 }, v.lenUnit, 'length unit');
      const maxDrop = L.num(v.drop, 'Allowed voltage drop', { min: 0.5, max: 10 });
      const c = choose(amps, lengthM, volts, maxDrop, v.method, v.ambient);
      if (!c.best) L.fail(`${L.fmt(amps, 1)} A over ${L.fmtSmart(lengthM, 1)} m needs more than 35 mm² of copper. Split the load, use a three-phase supply, or ask an electrician.`);
      const b = c.best, imp = imperialFor(b.mm2);
      const byCurrent = c.rows.find(r => r.okCurrent);
      return {
        items: [
          { label: 'Cable size', value: L.fmtSmart(b.mm2) + ' mm² copper', highlight: true },
          { label: 'Local equivalent', value: imp ? `${imp.name} (${L.fmt(imp.mm2, 2)} mm²)` : '—' },
          { label: 'Current', value: L.fmt(amps, 1) + ' A' },
          { label: 'Cable rating here', value: `${L.fmt(b.rating, 1)} A (x ${c.derate} for ${v.ambient} °C)` },
          { label: 'Voltage drop', value: `${L.fmt(b.drop, 2)} V (${L.fmt(b.dropPct, 2)}%)` },
          { label: 'Size decided by', value: byCurrent && byCurrent.mm2 === b.mm2 ? 'Current rating' : 'Voltage drop over the length' }
        ],
        table: { caption: 'Every size checked', columns: ['Size (mm²)', 'Rating (A)', 'Drop (%)', 'OK?'], rows: c.rows.map(r => [L.fmtSmart(r.mm2), L.fmt(r.rating, 1), L.fmt(r.dropPct, 2), r.okCurrent && r.okDrop ? 'Yes' : !r.okCurrent ? 'Too hot' : 'Drop too big']) },
        note: 'For single-phase copper PVC cable. Watts are turned into amps at power factor 1, so for motors and ACs use the current on the label. The breaker must not be larger than the cable rating. Local cables are shown with at least as much copper. Have an electrician check the final installation.'
      };
    }
  };
  return { meta, spec, choose, imperialFor };
});
