(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'water-usage-calculator', name: 'Water Usage Calculator', tagline: 'Daily household water use',
    features: ['Litres per day from each use: baths, wudu, toilet, washing and more', 'Uses counted per day or per week', 'Litres per person against the 50 to 100 litre basic-needs guide', 'How long a full tank lasts and how many water tankers a month']
  };

  const UNITS = { litre: { l: 1, name: 'litres' }, ukgal: { l: 4.54609, name: 'UK gallons' }, usgal: { l: 3.785411784, name: 'US gallons' } };
  const PER = { day: 1, week: 7 };
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  const f1 = n => L.fmt(n, 1);

  const spec = {
    inputs: [
      { id: 'people', label: 'People in the house', type: 'number', value: '6' },
      { id: 'uses', label: 'Water uses', type: 'rows', rowName: 'use', columns: [
        { id: 'name', label: 'Use', placeholder: 'Bucket bath' },
        { id: 'litres', label: 'Litres each time', type: 'number' },
        { id: 'times', label: 'Times', type: 'number' },
        { id: 'per', label: 'Per', type: 'select', value: 'day', options: [{ value: 'day', label: 'Day' }, { value: 'week', label: 'Week' }] }],
        value: [
          { name: 'Bucket bath', litres: '20', times: '6', per: 'day' },
          { name: 'Toilet', litres: '6', times: '20', per: 'day' },
          { name: 'Wudu', litres: '4', times: '12', per: 'day' },
          { name: 'Washing dishes', litres: '30', times: '2', per: 'day' },
          { name: 'Drinking and cooking', litres: '3', times: '6', per: 'day' },
          { name: 'Washing machine load', litres: '100', times: '3', per: 'week' },
          { name: 'Mopping floors', litres: '10', times: '1', per: 'day' },
          { name: 'Washing the car', litres: '40', times: '1', per: 'week' }] },
      { id: 'unit', label: 'Tank and tanker size in', type: 'select', value: 'ukgal', options: [{ value: 'ukgal', label: 'Gallons (UK / imperial, 4.546 L)' }, { value: 'usgal', label: 'Gallons (US, 3.785 L)' }, { value: 'litre', label: 'Litres' }] },
      { id: 'tank', label: 'Water tank size (optional)', type: 'number', value: '500' },
      { id: 'tanker', label: 'Water tanker size (optional)', type: 'number', value: '1000' },
      { id: 'price', label: 'Price of one tanker (Rs, optional)', type: 'number', value: '3500' }
    ],
    compute(v) {
      const people = L.num(v.people, 'people in the house', { min: 1, max: 200, integer: true });
      const unit = L.choice(UNITS, String(v.unit || 'ukgal'), 'unit for the tank');
      const opt = (x, label) => blank(x) ? null : L.num(x, label, { positive: true, max: 1e7 });
      const tank = opt(v.tank, 'the tank size'), tanker = opt(v.tanker, 'the tanker size');
      const price = blank(v.price) ? null : L.num(v.price, 'the tanker price', { min: 0, max: 1e7 });
      const rows = (v.uses || []).filter(r => ['name', 'litres', 'times'].some(k => !blank(r[k])));
      if (!rows.length) L.fail('Add at least one water use with litres and how often.');
      if (rows.length > 100) L.fail('Enter at most 100 water uses.');
      const uses = rows.map((r, i) => {
        const name = String(r.name || '').trim() || `Use ${i + 1}`;
        const litres = L.num(r.litres, `litres for ${name}`, { min: 0, max: 100000 });
        const times = L.num(r.times, `times for ${name}`, { min: 0, max: 10000 });
        const per = L.choice(PER, blank(r.per) ? 'day' : String(r.per), `"per" for ${name}`);
        return { name, litres, times, per, day: litres * times / per };
      });
      const day = L.sum(uses.map(u => u.day));
      if (day <= 0) L.fail('Your uses add up to no water at all. Enter litres and how often for at least one.');
      const month = day * 30, inUnit = x => x / unit.l;
      const items = [
        { label: 'Water a day', value: `${f1(day)} litres` + (unit.l !== 1 ? ` (${f1(inUnit(day))} ${unit.name})` : '') },
        { label: 'Per person a day', value: `${f1(day / people)} litres` + (day / people < 50 ? ' (below the 50 to 100 L basic-needs guide)' : day / people > 100 ? ' (above the 50 to 100 L basic-needs guide)' : ' (within the 50 to 100 L basic-needs guide)') },
        { label: 'Water in a 30-day month', value: `${L.fmt(month, 0)} litres` + (unit.l !== 1 ? ` (${L.fmt(inUnit(month), 0)} ${unit.name})` : '') }
      ];
      if (tank !== null) items.push({ label: `A full ${L.fmtSmart(tank)} ${unit.name} tank lasts`, value: `${f1(tank * unit.l / day)} days` });
      if (tanker !== null) {
        const n = month / (tanker * unit.l);
        items.push({ label: `${L.fmtSmart(tanker)} ${unit.name} tankers a month`, value: `about ${L.fmt(n, 1)}` + (price !== null ? ` (Rs ${L.fmt(n * price, 0)} a month at Rs ${L.fmt(price, 0)} each)` : '') });
      }
      const sorted = uses.slice().sort((a, b) => b.day - a.day);
      items.push({ label: 'Biggest use', value: `${sorted[0].name}: ${f1(sorted[0].day)} litres a day (${L.fmt(sorted[0].day / day * 100, 0)}%)` });
      return {
        items,
        bars: sorted.map(u => ({ label: u.name, value: L.round(u.day, 1), display: f1(u.day) + ' L' })),
        table: { caption: 'Each use', columns: ['Use', 'Litres each', 'How often', 'Litres a day', 'Share'],
          rows: sorted.map(u => [u.name, L.fmtSmart(u.litres, 2), `${L.fmtSmart(u.times, 2)} a ${u.per === 1 ? 'day' : 'week'}`, f1(u.day), L.fmt(u.day / day * 100, 1) + '%']) },
        note: 'The 50 to 100 litres per person a day guide is the UN and WHO figure for basic needs. A running tap uses roughly 6 to 12 litres a minute, so a bucket or a lota saves a lot. Litres per use are estimates: measure with a bucket for your own numbers.'
      };
    }
  };
  return { meta, spec };
});
