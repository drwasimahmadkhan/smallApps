(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'solar-panel-calculator', name: 'Solar Panel Calculator', tagline: 'Panels and battery for daily load',
    features: ['List your appliances with day and night hours', 'Number of panels for your sun hours and panel size', 'Battery bank in kWh and Ah for the night load', 'Inverter size with headroom'] };

  const BATTERY = {
    lithium: { label: 'Lithium (LiFePO4)', dod: 0.9, eff: 0.95 },
    lead: { label: 'Lead-acid (tubular or dry)', dod: 0.5, eff: 0.8 }
  };
  const INVERTER_EFF = 0.92; // battery energy reaching the appliances through the inverter

  /** Read the appliance rows; blank rows are skipped. */
  function readLoads(rows) {
    const out = [];
    (Array.isArray(rows) ? rows : []).forEach((r, i) => {
      const blank = x => x === undefined || x === null || String(x).trim() === '';
      if (blank(r.watts) && blank(r.qty) && blank(r.day) && blank(r.night)) return;
      const n = `row ${i + 1}`;
      const watts = L.num(r.watts, `Watts in ${n}`, { min: 0, max: 50000 });
      const qty = L.num(blank(r.qty) ? '1' : r.qty, `Quantity in ${n}`, { integer: true, min: 0, max: 500 });
      const day = L.num(blank(r.day) ? '0' : r.day, `Day hours in ${n}`, { min: 0, max: 24 });
      const night = L.num(blank(r.night) ? '0' : r.night, `Night hours in ${n}`, { min: 0, max: 24 });
      if (day + night > 24) L.fail(`Day and night hours in ${n} add up to more than 24.`);
      out.push({ name: String(r.name || '').trim() || `Appliance ${i + 1}`, watts, qty, day, night });
    });
    return out;
  }

  /** Panels, battery and inverter for a list of loads. */
  function size(loads, sunHours, panelW, lossFrac, batteryType, volts) {
    const b = L.choice(BATTERY, batteryType, 'battery type');
    const dayWh = L.sum(loads.map(a => a.watts * a.qty * a.day));
    const nightWh = L.sum(loads.map(a => a.watts * a.qty * a.night));
    const peakW = L.sum(loads.map(a => a.watts * a.qty));
    const solarWh = (dayWh + nightWh / b.eff) / (1 - lossFrac); // energy the panels must make each day
    const arrayW = solarWh / sunHours;
    const panels = Math.ceil(arrayW / panelW - 1e-9);
    const batteryWh = nightWh / (b.dod * INVERTER_EFF);
    return { dayWh, nightWh, peakW, solarWh, arrayW, panels, batteryWh, ah: batteryWh / volts, inverterW: peakW * 1.25, b };
  }

  const spec = {
    inputs: [
      { id: 'loads', label: 'Appliances', type: 'rows', rowName: 'appliance', wide: true, columns: [
        { id: 'name', label: 'Appliance', placeholder: 'Fan' }, { id: 'watts', label: 'Watts each', type: 'number' }, { id: 'qty', label: 'How many', type: 'number', value: '1' },
        { id: 'day', label: 'Hours in daylight', type: 'number' }, { id: 'night', label: 'Hours at night', type: 'number' }],
        value: [{ name: 'Ceiling fan', watts: '80', qty: '3', day: '8', night: '8' }, { name: 'LED bulb', watts: '12', qty: '6', day: '0', night: '6' },
          { name: 'Fridge (average draw)', watts: '70', qty: '1', day: '12', night: '12' }, { name: 'TV', watts: '100', qty: '1', day: '2', night: '3' },
          { name: 'Water pump', watts: '750', qty: '1', day: '0.5', night: '0' }] },
      { id: 'sun', label: 'Peak sun hours per day', type: 'number', value: '5.5', help: 'Most of Pakistan gets about 5 to 6; use less for winter.' },
      { id: 'panel', label: 'Panel size (watts)', type: 'number', value: '550' },
      { id: 'loss', label: 'System losses (%)', type: 'number', value: '20', help: 'Heat, dust, wiring and inverter. 15 to 25% is usual.' },
      { id: 'battery', label: 'Battery type', type: 'select', value: 'lithium', options: Object.keys(BATTERY).map(k => ({ value: k, label: BATTERY[k].label })) },
      { id: 'volts', label: 'Battery bank voltage', type: 'select', value: '24', options: ['12', '24', '48'].map(x => ({ value: x, label: x + ' V' })) }
    ],
    compute(v) {
      const loads = readLoads(v.loads);
      if (!loads.length) L.fail('Add at least one appliance with its watts and hours.');
      const sun = L.num(v.sun, 'Peak sun hours', { min: 1, max: 10 });
      const panelW = L.num(v.panel, 'Panel size', { min: 10, max: 1000 });
      const loss = L.num(v.loss, 'System losses', { min: 0, max: 60 }) / 100;
      const volts = L.choice({ 12: 12, 24: 24, 48: 48 }, String(v.volts), 'battery voltage');
      const s = size(loads, sun, panelW, loss, v.battery, volts);
      if (s.dayWh + s.nightWh <= 0) L.fail('The appliances use no energy. Enter watts and hours.');
      const packs = v.battery === 'lead'
        ? `${(volts / 12) * Math.ceil(s.ah / 200 - 1e-9)} × 12 V 200 Ah batteries`
        : `${Math.ceil(s.ah / 100 - 1e-9)} × ${volts} V 100 Ah packs`;
      return {
        items: [
          { label: 'Solar panels', value: `${s.panels} × ${L.fmtSmart(panelW)} W (${L.fmt(s.panels * panelW / 1000, 2)} kW)`, highlight: true },
          { label: 'Battery bank', value: s.nightWh > 0 ? `${L.fmt(s.batteryWh / 1000, 2)} kWh = ${L.fmt(s.ah, 0)} Ah at ${volts} V (e.g. ${packs})` : 'None needed (no night use)' },
          { label: 'Inverter', value: `at least ${L.fmt(s.inverterW / 1000, 2)} kW` },
          { label: 'Daily use', value: `${L.fmt((s.dayWh + s.nightWh) / 1000, 2)} kWh (day ${L.fmt(s.dayWh / 1000, 2)}, night ${L.fmt(s.nightWh / 1000, 2)})` },
          { label: 'Solar energy needed', value: L.fmt(s.solarWh / 1000, 2) + ' kWh per day' }
        ],
        table: { caption: 'Energy per appliance', columns: ['Appliance', 'Watts', 'Day Wh', 'Night Wh'], rows: loads.map(a => [a.name, L.fmtSmart(a.watts * a.qty), L.fmt(a.watts * a.qty * a.day, 0), L.fmt(a.watts * a.qty * a.night, 0)]) },
        note: `Panels make daytime use plus the night use stored in the battery (${s.b.label}: ${Math.round(s.b.eff * 100)}% round trip, ${Math.round(s.b.dod * 100)}% usable), after losses. Battery size allows ${Math.round(INVERTER_EFF * 100)}% inverter efficiency. Motors such as pumps and AC compressors start with 3 to 5 times their watts, so check the inverter surge rating.`
      };
    }
  };
  return { meta, spec, size, readLoads };
});
