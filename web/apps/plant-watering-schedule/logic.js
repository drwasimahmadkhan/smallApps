(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'plant-watering-schedule', name: 'Plant Watering Schedule', tagline: 'Watering reminders by plant',
    features: ['How often each plant needs water and when it was last watered', 'What to water today, including overdue plants', 'A day-by-day plan for the next weeks', 'Water more often in a hot spell, less when it is cool']
  };

  const WEATHER = { normal: { f: 1, label: 'As set' }, hot: { f: 2 / 3, label: 'Hot spell' }, cool: { f: 1.5, label: 'Cool or rainy' } };
  const SHORT = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  function dayText(n) { return n === 0 ? 'Today' : n < 0 ? `Overdue by ${-n} day${n === -1 ? '' : 's'}` : n === 1 ? 'Tomorrow' : `In ${n} days`; }
  function shortDate(d) { return `${SHORT[d.getUTCDay()]} ${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)}`; }

  const spec = {
    inputs: [
      { id: 'plants', label: 'Plants', type: 'rows', rowName: 'plant', columns: [
        { id: 'name', label: 'Plant', placeholder: 'Money plant' },
        { id: 'every', label: 'Water every (days)', type: 'number' },
        { id: 'last', label: 'Last watered (YYYY-MM-DD)', placeholder: '2026-12-15' }],
        value: [
          { name: 'Money plant', every: '7', last: '2026-12-12' },
          { name: 'Aloe vera', every: '14', last: '2026-12-01' },
          { name: 'Tulsi', every: '2', last: '2026-12-15' },
          { name: 'Rose (pot)', every: '3', last: '2026-12-16' },
          { name: 'Snake plant', every: '21', last: '2026-11-20' }] },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'weather', label: 'Weather', type: 'select', value: 'normal', options: [
        { value: 'normal', label: 'Normal: water as set' }, { value: 'hot', label: 'Hot spell: water about a third sooner' }, { value: 'cool', label: 'Cool or rainy: wait half as long again' }] },
      { id: 'ahead', label: 'Plan this many days ahead', type: 'number', value: '14' }
    ],
    compute(v) {
      const today = L.parseDate(v.today, 'today', { minYear: 1900, maxYear: 2200 });
      const w = L.choice(WEATHER, String(v.weather || 'normal'), 'weather');
      const ahead = L.num(blank(v.ahead) ? '14' : v.ahead, 'days ahead', { min: 1, max: 90, integer: true });
      const rows = (v.plants || []).filter(r => ['name', 'every', 'last'].some(k => !blank(r[k])));
      if (!rows.length) L.fail('Add at least one plant with how often it needs water.');
      if (rows.length > 300) L.fail('Enter at most 300 plants.');
      const plants = rows.map((r, i) => {
        const name = String(r.name || '').trim() || `Plant ${i + 1}`;
        const set = L.num(r.every, `days between waterings for ${name}`, { min: 1, max: 365, integer: true });
        const last = L.parseDate(r.last, `last watered date for ${name}`, { minYear: 1900, maxYear: 2200 });
        if (last > today) L.fail(`${name} was last watered after today. Please check the date.`);
        const every = Math.max(1, Math.round(set * w.f));
        const next = L.addDays(last, every);
        return { name, set, every, last, next, inDays: L.daysBetween(today, next) };
      }).sort((a, b) => a.next - b.next || a.name.localeCompare(b.name));
      const end = L.addDays(today, ahead - 1);
      const plan = new Map();
      let count = 0;
      for (const p of plants) {
        for (let d = p.next < today ? today : p.next; d <= end; d = L.addDays(d, p.every)) {
          const k = L.formatDate(d);
          if (!plan.has(k)) plan.set(k, []);
          plan.get(k).push(p.name);
          count++;
        }
      }
      const due = plants.filter(p => p.inDays <= 0), later = plants.filter(p => p.inDays > 0);
      const overdue = plants.filter(p => p.inDays < 0);
      const lines = [];
      for (let i = 0; i < ahead; i++) {
        const d = L.addDays(today, i), k = L.formatDate(d);
        lines.push(`${shortDate(d).padEnd(10)}  ${plan.has(k) ? plan.get(k).join(', ') : '-'}`);
      }
      return {
        items: [
          { label: 'Water today', value: due.length ? due.map(p => p.name).join(', ') : 'Nothing today' },
          { label: 'Overdue', value: overdue.length ? overdue.map(p => `${p.name} (${-p.inDays} day${p.inDays === -1 ? '' : 's'})`).join(', ') : 'None' },
          { label: 'Next after today', value: later.length ? `${later.filter(p => p.inDays === later[0].inDays).map(p => p.name).join(', ')}: ${L.longDate(later[0].next)}` : '—' },
          { label: `Waterings in the next ${ahead} day${ahead === 1 ? '' : 's'}`, value: String(count) }
        ],
        table: { caption: 'Each plant', columns: ['Plant', 'Water every', 'Last watered', 'Next due', 'When'],
          rows: plants.map(p => [p.name, `${p.every} day${p.every === 1 ? '' : 's'}` + (p.every !== p.set ? ` (set ${p.set})` : ''), L.formatDate(p.last), L.formatDate(p.next), dayText(p.inDays)]) },
        text: `Watering plan from ${L.longDate(today)}\n` + lines.join('\n'),
        note: 'Overdue plants are planned for today and then every interval after. Check the soil first: water when the top few centimetres are dry. Update "last watered" each time you water.'
      };
    }
  };
  return { meta, spec };
});
